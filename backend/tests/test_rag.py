import asyncio
from types import SimpleNamespace as NS

import pytest

from app.rag import memory
from app.rag.embeddings import (
    EmbeddingError,
    parse_gemini_response,
    parse_openai_response,
    validate_vectors,
)


# ── Embedding helpers ───────────────────────────────────────────────
def test_parse_gemini_response():
    data = {"embeddings": [{"values": [0.1, 0.2]}, {"values": [0.3, 0.4]}]}
    assert parse_gemini_response(data) == [[0.1, 0.2], [0.3, 0.4]]


def test_parse_openai_response_keeps_input_order():
    data = {
        "data": [
            {"index": 1, "embedding": [0.3, 0.4]},
            {"index": 0, "embedding": [0.1, 0.2]},
        ]
    }
    assert parse_openai_response(data) == [[0.1, 0.2], [0.3, 0.4]]


def test_validate_accepts_correct_vectors():
    validate_vectors([[0.1, 0.2]], expected_count=1, dimensions=2)


def test_validate_rejects_wrong_dimensions():
    with pytest.raises(EmbeddingError):
        validate_vectors([[0.1, 0.2, 0.3]], expected_count=1, dimensions=2)


def test_validate_rejects_wrong_count():
    with pytest.raises(EmbeddingError):
        validate_vectors([[0.1, 0.2]], expected_count=2, dimensions=2)


# ── Prompt formatting ───────────────────────────────────────────────
def make_memory(kind="feedback", content="Skips gym on Fridays"):
    return memory.Memory(id="1", kind=kind, content=content, similarity=0.9, created_at="now")


def test_format_with_no_memories():
    assert memory.format_memories_for_prompt([]) == "None"


def test_format_lists_each_memory():
    text = memory.format_memories_for_prompt([make_memory(), make_memory("goal", "Learn DSA")])
    assert "- [feedback] Skips gym on Fridays" in text
    assert "- [goal] Learn DSA" in text


# ── Search and save, with a fake database and fake embeddings ───────
class FakeTable:
    def __init__(self, log):
        self.log = log

    def delete(self):
        self.log.append("delete")
        return self

    def eq(self, *_args):
        return self

    def insert(self, _row):
        self.log.append("insert")
        return self

    def execute(self):
        return NS(data=[])


class FakeSupabase:
    def __init__(self, rows=None):
        self.log = []
        self.rows = rows or []

    def table(self, _name):
        return FakeTable(self.log)

    def rpc(self, name, params):
        self.log.append(("rpc", name, params))
        return NS(execute=lambda: NS(data=self.rows))


async def fake_embedding(_text):
    return [0.0] * 768


async def failing_embedding(_text):
    raise EmbeddingError("service down")


def test_search_maps_rows_to_memories(monkeypatch):
    row = {
        "id": "abc",
        "kind": "feedback",
        "content": "Skips gym on Fridays",
        "metadata": {},
        "created_at": "2026-12-01",
        "similarity": 0.83456,
    }
    monkeypatch.setattr(memory, "supabase", FakeSupabase([row]))
    monkeypatch.setattr(memory, "embed_query", fake_embedding)

    results = asyncio.run(memory.search_memories("user-1", "when should I do gym?"))

    assert len(results) == 1
    assert results[0].content == "Skips gym on Fridays"
    assert results[0].similarity == 0.835


def test_search_returns_empty_list_when_embedding_fails(monkeypatch):
    monkeypatch.setattr(memory, "supabase", FakeSupabase())
    monkeypatch.setattr(memory, "embed_query", failing_embedding)

    assert asyncio.run(memory.search_memories("user-1", "anything")) == []


def test_search_passes_kinds_filter(monkeypatch):
    fake = FakeSupabase()
    monkeypatch.setattr(memory, "supabase", fake)
    monkeypatch.setattr(memory, "embed_query", fake_embedding)

    asyncio.run(memory.search_memories("user-1", "gym", kinds=["feedback"]))

    params = fake.log[0][2]
    assert params["p_kinds"] == ["feedback"]
    assert params["p_user_id"] == "user-1"


def test_save_replaces_existing_memory_with_same_source(monkeypatch):
    fake = FakeSupabase()
    monkeypatch.setattr(memory, "supabase", fake)
    monkeypatch.setattr(memory, "embed_document", fake_embedding)

    saved = asyncio.run(memory.save_memory("user-1", "plan_summary", "A plan", source_id="plan-1"))

    assert saved is True
    assert fake.log == ["delete", "insert"]


def test_save_without_source_only_inserts(monkeypatch):
    fake = FakeSupabase()
    monkeypatch.setattr(memory, "supabase", fake)
    monkeypatch.setattr(memory, "embed_document", fake_embedding)

    assert asyncio.run(memory.save_memory("user-1", "feedback", "Too busy")) is True
    assert fake.log == ["insert"]


def test_save_returns_false_when_embedding_fails(monkeypatch):
    fake = FakeSupabase()
    monkeypatch.setattr(memory, "supabase", fake)
    monkeypatch.setattr(memory, "embed_document", failing_embedding)

    assert asyncio.run(memory.save_memory("user-1", "feedback", "Too busy")) is False
    assert fake.log == []

def test_search_uses_hybrid_function_with_query_text(monkeypatch):
    fake = FakeSupabase()
    monkeypatch.setattr(memory, "supabase", fake)
    monkeypatch.setattr(memory, "embed_query", fake_embedding)

    asyncio.run(memory.search_memories("user-1", "gym on friday"))

    _, name, params = fake.log[0]
    assert name == "hybrid_search_user_memories"
    assert params["p_query_text"] == "gym on friday"
    assert len(params["p_query_embedding"]) == 768

def test_search_falls_back_to_keywords_when_embedding_fails(monkeypatch):
    row = {
        "id": "abc",
        "kind": "feedback",
        "content": "Practices LeetCode in the morning",
        "metadata": {},
        "created_at": "2026-12-01",
        "similarity": 0,
        "score": 0.0164,
    }
    fake = FakeSupabase([row])
    monkeypatch.setattr(memory, "supabase", fake)
    monkeypatch.setattr(memory, "embed_query", failing_embedding)

    results = asyncio.run(memory.search_memories("user-1", "LeetCode"))

    assert "p_query_embedding" not in fake.log[0][2]
    assert len(results) == 1
    assert results[0].content == "Practices LeetCode in the morning"