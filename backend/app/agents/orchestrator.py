"""LangGraph workflow that turns goals into a validated weekly plan.

    START ─┬─ goal_agent ────┐
           ├─ calendar_agent ─┴─ balance_agent ─┐
           ├─ energy_agent ──────────────────────┤
           └─ memory_agent ──────────────────────┴─ planner_agent ── validator ─┐
                                                        ▲                       │
                                                        └──── retry (issues) ───┘

Nodes publish live progress events with LangGraph's stream writer, so the API can
forward them to the browser while the graph is still running.
"""

from dataclasses import dataclass, field
from typing import AsyncIterator, List, Literal, Optional, TypedDict

from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph
from loguru import logger

from app.agents.balance_agent import BalanceAgentOutput, run_balance_agent
from app.agents.calendar_agent import CalendarAgentOutput, run_calendar_agent
from app.agents.energy_agent import EnergyAgentOutput, run_energy_agent
from app.agents.goal_agent import GoalAgentOutput, run_goal_agent
from app.agents.planner_agent import PlannerAgentOutput, run_planner_agent
from app.core.config import get_settings
from app.core.validation import validate_schedule
from app.rag.memory import Memory, format_memories_for_prompt, search_memories


class PlannerState(TypedDict, total=False):
    # Inputs
    user_id: Optional[str]
    user_goals: str
    user_commitments: str
    user_preferences: str

    # Agent outputs
    goals: GoalAgentOutput
    calendar: CalendarAgentOutput
    energy: EnergyAgentOutput
    balance: BalanceAgentOutput
    plan: PlannerAgentOutput

    # RAG memory
    memories: List[Memory]
    memory_context: str

    # Validation loop
    issues: List[str]
    attempts: int
    best_plan: PlannerAgentOutput
    best_issues: List[str]


@dataclass
class PlanningResult:
    plan: PlannerAgentOutput
    issues: List[str] = field(default_factory=list)
    attempts: int = 1
    memories_used: int = 0


def _emit(agent: str, status: str, message: str, data: Optional[dict] = None) -> None:
    """Send a live progress event to whoever streams the graph. Does nothing otherwise."""
    get_stream_writer()(
        {"agent": agent, "status": status, "message": message, "data": data}
    )


# ── Nodes: each one returns only the keys it changes ────────────────
async def goal_node(state: PlannerState) -> dict:
    _emit("Goal Agent", "thinking", "Reading your goals and breaking them down...")
    result = await run_goal_agent(state["user_goals"])
    _emit(
        "Goal Agent",
        "done",
        f"Found {len(result.goals)} goals: {result.summary}",
        result.model_dump(),
    )
    return {"goals": result}


async def calendar_node(state: PlannerState) -> dict:
    _emit("Calendar Agent", "thinking", "Checking your schedule and finding free slots...")
    result = await run_calendar_agent(state["user_commitments"])
    _emit("Calendar Agent", "done", result.summary, result.model_dump())
    return {"calendar": result}


async def energy_node(state: PlannerState) -> dict:
    _emit("Energy Agent", "thinking", "Analyzing your energy patterns...")
    result = await run_energy_agent(state["user_preferences"])
    _emit("Energy Agent", "done", result.summary, result.model_dump())
    return {"energy": result}


async def memory_node(state: PlannerState) -> dict:
    """Retrieve what we remember about this user. Never fails the plan."""
    user_id = state.get("user_id")
    if not user_id:
        return {"memories": [], "memory_context": "None"}

    _emit("Memory Agent", "thinking", "Recalling what I know about you from past weeks...")

    query = f"{state['user_goals']}\n{state['user_preferences']}"
    memories = await search_memories(user_id, query)

    if memories:
        message = f"Recalled {len(memories)} relevant memories from your past plans and feedback."
    else:
        message = "No relevant memories yet. This plan will help me learn about you."

    _emit(
        "Memory Agent",
        "done",
        message,
        {
            "memories": [
                {"kind": m.kind, "content": m.content, "similarity": m.similarity}
                for m in memories
            ]
        },
    )
    return {
        "memories": memories,
        "memory_context": format_memories_for_prompt(memories),
    }


async def balance_node(state: PlannerState) -> dict:
    _emit("Balance Agent", "thinking", "Making sure your week is balanced...")
    result = await run_balance_agent(
        state["goals"].model_dump_json(),
        state["calendar"].model_dump_json(),
    )
    _emit("Balance Agent", "done", result.summary, result.model_dump())
    return {"balance": result}


async def planner_node(state: PlannerState) -> dict:
    issues = state.get("issues") or []
    attempt = state.get("attempts", 0) + 1

    if issues:
        _emit(
            "Planner Agent",
            "thinking",
            f"Validator found {len(issues)} problem(s). Revising the schedule "
            f"(attempt {attempt} of {get_settings().plan_max_attempts})...",
        )
    else:
        _emit("Planner Agent", "thinking", "Creating your final weekly schedule...")

    plan = await run_planner_agent(
        state["goals"].model_dump_json(),
        state["calendar"].model_dump_json(),
        state["energy"].model_dump_json(),
        state["balance"].model_dump_json(),
        feedback="\n".join(f"- {issue}" for issue in issues),
        memory_context=state.get("memory_context") or "None",
    )
    return {"plan": plan, "attempts": attempt}


def validator_node(state: PlannerState) -> dict:
    plan = state["plan"]
    result = validate_schedule(
        events=plan.events,
        free_slots=state["calendar"].free_slots,
        goals=state["goals"].goals,
    )
    logger.info(
        "Validator: attempt {} found {} issue(s)",
        state.get("attempts", 0),
        len(result.issues),
    )

    update: dict = {"issues": result.issues}

    # Remember the best attempt, in case every attempt has problems
    best_issues = state.get("best_issues")
    if best_issues is None or len(result.issues) <= len(best_issues):
        update["best_plan"] = plan
        update["best_issues"] = result.issues
    return update


def should_retry(state: PlannerState) -> Literal["retry", "done"]:
    if not state.get("issues"):
        return "done"
    if state.get("attempts", 0) >= get_settings().plan_max_attempts:
        logger.warning("Max attempts reached, returning the best plan found")
        return "done"
    return "retry"


# ── Build the graph ─────────────────────────────────────────────────
def build_planner_graph():
    graph = StateGraph(PlannerState)

    graph.add_node("goal_agent", goal_node)
    graph.add_node("calendar_agent", calendar_node)
    graph.add_node("energy_agent", energy_node)
    graph.add_node("memory_agent", memory_node)
    graph.add_node("balance_agent", balance_node)
    graph.add_node("planner_agent", planner_node)
    graph.add_node("validator", validator_node)

    # These four do not depend on each other, so they run in parallel
    graph.add_edge(START, "goal_agent")
    graph.add_edge(START, "calendar_agent")
    graph.add_edge(START, "energy_agent")
    graph.add_edge(START, "memory_agent")

    # A node with a list of sources waits until all of them are done
    graph.add_edge(["goal_agent", "calendar_agent"], "balance_agent")
    graph.add_edge(["balance_agent", "energy_agent", "memory_agent"], "planner_agent")

    graph.add_edge("planner_agent", "validator")
    graph.add_conditional_edges(
        "validator",
        should_retry,
        {"retry": "planner_agent", "done": END},
    )

    return graph.compile()


planner_graph = build_planner_graph()


# ── Entry points for the API routes ─────────────────────────────────
def _initial_state(
    goals: str, commitments: str, preferences: str, user_id: Optional[str]
) -> dict:
    return {
        "user_id": user_id,
        "user_goals": goals,
        "user_commitments": commitments,
        "user_preferences": preferences,
        "attempts": 0,
    }


def _result_from_state(final: PlannerState) -> PlanningResult:
    return PlanningResult(
        plan=final["best_plan"],
        issues=final["best_issues"],
        attempts=final["attempts"],
        memories_used=len(final.get("memories") or []),
    )


async def run_planning_graph(
    goals: str,
    commitments: str,
    preferences: str,
    user_id: Optional[str] = None,
) -> PlanningResult:
    """Run the whole graph and return only the final result."""
    final = await planner_graph.ainvoke(
        _initial_state(goals, commitments, preferences, user_id)
    )
    return _result_from_state(final)


async def stream_planning_graph(
    goals: str,
    commitments: str,
    preferences: str,
    user_id: Optional[str] = None,
) -> AsyncIterator[dict]:
    """Run the graph and yield live progress events, then the final result events."""
    final_state: Optional[PlannerState] = None

    async for mode, chunk in planner_graph.astream(
        _initial_state(goals, commitments, preferences, user_id),
        stream_mode=["custom", "values"],
    ):
        if mode == "custom":
            yield chunk  # progress event from a node
        else:
            final_state = chunk  # full state, the last one is the final state

    if final_state is None:
        raise RuntimeError("Planning graph finished without a result")

    result = _result_from_state(final_state)
    plan = result.plan

    done_message = f"Done! Scheduled {len(plan.events)} events for your week."
    if result.issues:
        done_message += f" {len(result.issues)} issue(s) could not be fully resolved."

    yield {
        "agent": "Planner Agent",
        "status": "done",
        "message": done_message,
        "data": plan.model_dump(),
    }
    yield {
        "agent": "system",
        "status": "complete",
        "message": "Your weekly plan is ready!",
        "data": {
            "events": plan.model_dump()["events"],
            "week_summary": plan.week_summary,
            "total_hours": plan.total_scheduled_hours,
            "validation_issues": result.issues,
            "attempts": result.attempts,
            "memories_used": result.memories_used,
        },
    }