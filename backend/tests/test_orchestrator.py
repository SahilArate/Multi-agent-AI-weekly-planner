import asyncio

from app.agents import orchestrator
from app.agents.balance_agent import BalanceAgentOutput
from app.agents.calendar_agent import CalendarAgentOutput, TimeSlot
from app.agents.energy_agent import EnergyAgentOutput
from app.agents.goal_agent import GoalAgentOutput, ParsedGoal
from app.agents.planner_agent import PlannerAgentOutput, ScheduledEvent


def make_plan(start: str, end: str) -> PlannerAgentOutput:
    event = ScheduledEvent(
        title="Gym",
        day="Monday",
        start_time=start,
        end_time=end,
        category="health",
        priority="high",
        color="#10B981",
    )
    return PlannerAgentOutput(events=[event], week_summary="test", total_scheduled_hours=2.0)


GOOD_PLAN = make_plan("06:00", "08:00")  # inside the free slot
BAD_PLAN = make_plan("13:00", "15:00")   # outside the free slot


def install_fake_agents(monkeypatch, plans):
    """Replace the LLM agents with fakes. The planner returns `plans` in order."""
    feedbacks: list[str] = []

    async def fake_goal(_text):
        goal = ParsedGoal(
            title="Gym", hours_per_week=2.0, priority="high",
            preferred_time="any", category="health",
        )
        return GoalAgentOutput(goals=[goal], summary="s")

    async def fake_calendar(_text):
        slot = TimeSlot(day="Monday", start_time="06:00", end_time="12:00", is_free=True)
        return CalendarAgentOutput(free_slots=[slot], busy_slots=[], total_free_hours=6.0, summary="s")

    async def fake_energy(_text):
        return EnergyAgentOutput(energy_profile=[], peak_hours="6am-12pm", low_hours="2pm-4pm", summary="s")

    async def fake_balance(_goals, _slots):
        return BalanceAgentOutput(daily_balance=[], warnings=[], recommendations=[], summary="s")

    async def fake_planner(_goals, _slots, _energy, _balance, feedback="", memory_context=""):
        feedbacks.append(feedback)
        return plans[min(len(feedbacks) - 1, len(plans) - 1)]

    monkeypatch.setattr(orchestrator, "run_goal_agent", fake_goal)
    monkeypatch.setattr(orchestrator, "run_calendar_agent", fake_calendar)
    monkeypatch.setattr(orchestrator, "run_energy_agent", fake_energy)
    monkeypatch.setattr(orchestrator, "run_balance_agent", fake_balance)
    monkeypatch.setattr(orchestrator, "run_planner_agent", fake_planner)
    return feedbacks


def run_graph():
    return asyncio.run(orchestrator.run_planning_graph("goals", "commitments", "preferences"))


def test_good_plan_needs_one_attempt(monkeypatch):
    install_fake_agents(monkeypatch, [GOOD_PLAN])
    result = run_graph()
    assert result.attempts == 1
    assert result.issues == []


def test_bad_plan_is_retried_with_feedback(monkeypatch):
    feedbacks = install_fake_agents(monkeypatch, [BAD_PLAN, GOOD_PLAN])
    result = run_graph()
    assert result.attempts == 2
    assert result.issues == []
    assert feedbacks[0] == ""                      # first attempt: no feedback
    assert "not inside a free slot" in feedbacks[1]  # retry: told what was wrong


def test_stops_after_max_attempts_and_returns_best_plan(monkeypatch):
    install_fake_agents(monkeypatch, [BAD_PLAN])
    result = run_graph()
    assert result.attempts == 3
    assert result.issues != []
    assert result.plan.events[0].start_time == "13:00"