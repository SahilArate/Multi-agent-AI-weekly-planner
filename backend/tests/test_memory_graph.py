import asyncio

from app.agents import orchestrator
from app.rag.memory import Memory
from tests.test_orchestrator import GOOD_PLAN, install_fake_agents


def make_memory() -> Memory:
    return Memory(
        id="1",
        kind="feedback",
        content="Skips gym on Friday evenings",
        similarity=0.8,
        created_at="now",
    )


def run_stream(user_id):
    async def run():
        return [
            e
            async for e in orchestrator.stream_planning_graph("g", "c", "p", user_id=user_id)
        ]

    return asyncio.run(run())


def test_memories_reach_the_planner(monkeypatch):
    install_fake_agents(monkeypatch, [GOOD_PLAN])
    received: list[str] = []

    async def fake_search(_user_id, _query, **_kwargs):
        return [make_memory()]

    async def spy_planner(_g, _s, _e, _b, feedback="", memory_context=""):
        received.append(memory_context)
        return GOOD_PLAN

    monkeypatch.setattr(orchestrator, "search_memories", fake_search)
    monkeypatch.setattr(orchestrator, "run_planner_agent", spy_planner)

    events = run_stream("user-1")

    assert "Skips gym on Friday evenings" in received[0]
    assert events[-1]["data"]["memories_used"] == 1
    memory_done = [
        e for e in events if e["agent"] == "Memory Agent" and e["status"] == "done"
    ]
    assert len(memory_done) == 1


def test_no_memory_lookup_without_a_user(monkeypatch):
    install_fake_agents(monkeypatch, [GOOD_PLAN])
    calls: list = []

    async def fake_search(*args, **kwargs):
        calls.append(args)
        return []

    monkeypatch.setattr(orchestrator, "search_memories", fake_search)

    events = run_stream(None)

    assert calls == []
    assert not any(e["agent"] == "Memory Agent" for e in events)
    assert events[-1]["data"]["memories_used"] == 0


def test_plan_still_works_when_there_are_no_memories(monkeypatch):
    install_fake_agents(monkeypatch, [GOOD_PLAN])

    async def empty_search(*_args, **_kwargs):
        return []

    monkeypatch.setattr(orchestrator, "search_memories", empty_search)

    events = run_stream("user-1")

    assert events[-1]["status"] == "complete"
    assert events[-1]["data"]["memories_used"] == 0