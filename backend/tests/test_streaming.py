import asyncio

from app.agents import orchestrator
from tests.test_orchestrator import BAD_PLAN, GOOD_PLAN, install_fake_agents


def collect_events() -> list[dict]:
    async def run():
        return [e async for e in orchestrator.stream_planning_graph("g", "c", "p")]

    return asyncio.run(run())


def test_stream_ends_with_complete_event(monkeypatch):
    install_fake_agents(monkeypatch, [GOOD_PLAN])
    events = collect_events()

    last = events[-1]
    assert last["agent"] == "system"
    assert last["status"] == "complete"
    assert last["data"]["validation_issues"] == []
    assert last["data"]["attempts"] == 1
    assert len(last["data"]["events"]) == 1


def test_every_agent_reports_done(monkeypatch):
    install_fake_agents(monkeypatch, [GOOD_PLAN])
    events = collect_events()

    done = {e["agent"] for e in events if e["status"] == "done"}
    assert done == {
        "Goal Agent",
        "Calendar Agent",
        "Energy Agent",
        "Balance Agent",
        "Planner Agent",
    }


def test_retry_is_announced_to_the_user(monkeypatch):
    install_fake_agents(monkeypatch, [BAD_PLAN, GOOD_PLAN])
    events = collect_events()

    planner_thinking = [
        e["message"]
        for e in events
        if e["agent"] == "Planner Agent" and e["status"] == "thinking"
    ]
    planner_done = [
        e for e in events if e["agent"] == "Planner Agent" and e["status"] == "done"
    ]

    assert len(planner_thinking) == 2
    assert "problem" in planner_thinking[1]
    assert len(planner_done) == 1  # "done" is sent once, after validation