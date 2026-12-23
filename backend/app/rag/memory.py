"""Save and search a user's memories (RAG). Memory is a bonus: failures never break the caller."""

from dataclasses import dataclass, field
from typing import Literal, Optional, Sequence

from fastapi.concurrency import run_in_threadpool
from loguru import logger

from app.core.config import get_settings
from app.db.supabase_client import supabase
from app.rag.embeddings import embed_document, embed_query

MemoryKind = Literal["plan_summary", "goal", "feedback", "preference", "completion"]

MAX_CONTENT_CHARS = 2000
MAX_QUERY_CHARS = 2000


@dataclass(frozen=True)
class Memory:
    id: str
    kind: str
    content: str
    similarity: float
    created_at: str
    metadata: dict = field(default_factory=dict)
    score: float = 0.0


def _store(row: dict) -> None:
    """Blocking database write. Runs in a thread."""
    if row.get("source_id"):
        # Saving the same source twice replaces the old memory instead of duplicating it
        (
            supabase.table("user_memories")
            .delete()
            .eq("user_id", row["user_id"])
            .eq("kind", row["kind"])
            .eq("source_id", row["source_id"])
            .execute()
        )
    supabase.table("user_memories").insert(row).execute()


async def save_memory(
    user_id: str,
    kind: MemoryKind,
    content: str,
    metadata: Optional[dict] = None,
    source_id: Optional[str] = None,
) -> bool:
    """Embed `content` and store it. Returns True if saved, False otherwise."""
    text = content.strip()[:MAX_CONTENT_CHARS]
    if not text or supabase is None:
        return False

    try:
        embedding = await embed_document(text)
        row = {
            "user_id": user_id,
            "kind": kind,
            "content": text,
            "metadata": metadata or {},
            "source_id": source_id,
            "embedding": embedding,
        }
        await run_in_threadpool(_store, row)
        logger.info("Memory saved: kind={} user={}", kind, user_id)
        return True
    except Exception as exc:  # memory must never break the main feature
        logger.warning("Could not save memory ({}): {}", kind, exc)
        return False


async def search_memories(
    user_id: str,
    query: str,
    kinds: Optional[Sequence[str]] = None,
    limit: Optional[int] = None,
    min_similarity: Optional[float] = None,
) -> list[Memory]:
    """Hybrid search: meaning (embeddings) plus exact words (keywords).

    If the embedding service is down, keyword search still works.
    Returns [] on any failure.
    """
    text = query.strip()[:MAX_QUERY_CHARS]
    if not text or supabase is None:
        return []

    settings = get_settings()

    embedding: Optional[list[float]] = None
    try:
        embedding = await embed_query(text)
    except Exception as exc:
        logger.warning("Embedding failed, using keyword search only: {}", exc)

    params: dict = {
        "p_user_id": user_id,
        "p_query_text": text,
        "p_match_count": limit or settings.memory_top_k,
        "p_min_similarity": (
            settings.memory_min_similarity if min_similarity is None else min_similarity
        ),
    }
    if embedding is not None:
        params["p_query_embedding"] = embedding
    if kinds:
        params["p_kinds"] = list(kinds)

    try:
        response = await run_in_threadpool(
            lambda: supabase.rpc("hybrid_search_user_memories", params).execute()
        )
    except Exception as exc:  # memory must never break the main feature
        logger.warning("Memory search failed: {}", exc)
        return []

    return [
        Memory(
            id=str(row["id"]),
            kind=row["kind"],
            content=row["content"],
            similarity=round(float(row["similarity"]), 3),
            created_at=str(row["created_at"]),
            metadata=row.get("metadata") or {},
            score=round(float(row.get("score") or 0), 4),
        )
        for row in (response.data or [])
    ]


def format_memories_for_prompt(memories: Sequence[Memory]) -> str:
    """Turn memories into a short bullet list for an agent prompt."""
    if not memories:
        return "None"
    return "\n".join(f"- [{memory.kind}] {memory.content}" for memory in memories)