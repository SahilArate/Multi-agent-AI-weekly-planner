from types import SimpleNamespace as NS

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import memory as memory_api
from app.core.security import get_current_user_id

USER_ID = "user-1"
MEMORY_ID = "11111111-1111-1111-1111-111111111111"


class FakeQuery:
    """Records every chained call (select, eq, delete...) and returns fixed rows."""

    def __init__(self, rows, log):
        self.rows = rows
        self.log = log

    def __getattr__(self, name):
        def method(*args, **_kwargs):
            self.log.append((name, args))
            return self

        return method

    def execute(self):
        return NS(data=self.rows)


class FakeSupabase:
    def __init__(self, rows=None):
        self.rows = rows or []
        self.log = []

    def table(self, _name):
        return FakeQuery(self.rows, self.log)


def make_app() -> FastAPI:
    app = FastAPI()
    app.include_router(memory_api.router)
    return app


@pytest.fixture
def client():
    app = make_app()
    app.dependency_overrides[get_current_user_id] = lambda: USER_ID
    return TestClient(app)


def test_feedback_is_saved_as_a_memory(client, monkeypatch):
    saved = []

    async def fake_save(user_id, kind, content, metadata=None, source_id=None):
        saved.append((user_id, kind, content, metadata))
        return True

    monkeypatch.setattr(memory_api, "save_memory", fake_save)

    response = client.post(
        "/api/feedback", json={"message": "  Skipped gym on Friday  ", "plan_id": "p1"}
    )

    assert response.status_code == 200
    assert saved == [(USER_ID, "feedback", "Skipped gym on Friday", {"plan_id": "p1"})]


def test_too_short_feedback_is_rejected(client):
    response = client.post("/api/feedback", json={"message": "  a "})
    assert response.status_code == 422


def test_feedback_reports_failure_when_memory_cannot_be_saved(client, monkeypatch):
    async def failing_save(*_args, **_kwargs):
        return False

    monkeypatch.setattr(memory_api, "save_memory", failing_save)

    response = client.post("/api/feedback", json={"message": "Too busy this week"})
    assert response.status_code == 503


def test_list_only_asks_for_the_users_memories(client, monkeypatch):
    row = {"id": MEMORY_ID, "kind": "feedback", "content": "x", "metadata": {}, "created_at": "now"}
    fake = FakeSupabase([row])
    monkeypatch.setattr(memory_api, "supabase", fake)

    response = client.get("/api/memories")

    assert response.status_code == 200
    assert len(response.json()["memories"]) == 1
    assert ("eq", ("user_id", USER_ID)) in fake.log


def test_delete_one_is_scoped_to_the_user(client, monkeypatch):
    fake = FakeSupabase([{"id": MEMORY_ID}])
    monkeypatch.setattr(memory_api, "supabase", fake)

    response = client.delete(f"/api/memories/{MEMORY_ID}")

    assert response.status_code == 200
    assert ("eq", ("user_id", USER_ID)) in fake.log
    assert ("eq", ("id", MEMORY_ID)) in fake.log


def test_invalid_memory_id_is_rejected(client):
    assert client.delete("/api/memories/not-a-uuid").status_code == 422


def test_delete_all_returns_how_many_were_deleted(client, monkeypatch):
    fake = FakeSupabase([{"id": "a"}, {"id": "b"}])
    monkeypatch.setattr(memory_api, "supabase", fake)

    response = client.delete("/api/memories")

    assert response.status_code == 200
    assert response.json()["count"] == 2
    assert ("eq", ("user_id", USER_ID)) in fake.log


def test_endpoints_require_login():
    client = TestClient(make_app())
    assert client.get("/api/memories").status_code == 401
    assert client.post("/api/feedback", json={"message": "hello there"}).status_code == 401
    assert client.delete("/api/memories").status_code == 401