"""Turn text into vectors for similarity search (Gemini or OpenAI, over plain HTTP)."""

import asyncio
from typing import Literal, Sequence

import httpx
from loguru import logger

from app.core.config import get_settings

Task = Literal["document", "query"]

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:batchEmbedContents"
OPENAI_URL = "https://api.openai.com/v1/embeddings"
DEFAULT_MODELS = {"gemini": "gemini-embedding-001", "openai": "text-embedding-3-small"}

REQUEST_TIMEOUT_SECONDS = 20.0
MAX_ATTEMPTS = 3
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
MAX_TEXT_CHARS = 8000


class EmbeddingError(RuntimeError):
    """Raised when text could not be turned into a vector."""


# ── Pure helpers (easy to test) ─────────────────────────────────────
def parse_gemini_response(data: dict) -> list[list[float]]:
    return [item["values"] for item in data["embeddings"]]


def parse_openai_response(data: dict) -> list[list[float]]:
    items = sorted(data["data"], key=lambda item: item["index"])
    return [item["embedding"] for item in items]


def validate_vectors(vectors: list[list[float]], expected_count: int, dimensions: int) -> None:
    if len(vectors) != expected_count:
        raise EmbeddingError(f"Expected {expected_count} vectors, got {len(vectors)}")
    for vector in vectors:
        if len(vector) != dimensions:
            raise EmbeddingError(
                f"Expected {dimensions} dimensions, got {len(vector)}. "
                "Check EMBEDDING_DIMENSIONS and the database column size."
            )


# ── HTTP ────────────────────────────────────────────────────────────
async def _post_json(url: str, headers: dict, body: dict) -> dict:
    last_error = "unknown error"

    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS) as client:
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                response = await client.post(url, headers=headers, json=body)
            except httpx.HTTPError as exc:
                last_error = f"network error: {exc.__class__.__name__}"
            else:
                if response.status_code == 200:
                    return response.json()
                last_error = f"HTTP {response.status_code}"
                logger.warning(
                    "Embedding API returned {}: {}", response.status_code, response.text[:300]
                )
                if response.status_code not in RETRYABLE_STATUS_CODES:
                    break

            if attempt < MAX_ATTEMPTS:
                await asyncio.sleep(2 ** (attempt - 1))

    raise EmbeddingError(f"Embedding request failed ({last_error})")


# ── Public API ──────────────────────────────────────────────────────
async def embed_texts(texts: Sequence[str], task: Task = "document") -> list[list[float]]:
    """Embed several texts in one request. Raises EmbeddingError on failure."""
    settings = get_settings()
    if not texts:
        return []
    if not settings.embedding_api_key:
        raise EmbeddingError("EMBEDDING_API_KEY is not set")

    provider = settings.embedding_provider.lower()
    if provider not in DEFAULT_MODELS:
        raise EmbeddingError(f"Unknown EMBEDDING_PROVIDER: {provider}")

    model = settings.embedding_model or DEFAULT_MODELS[provider]
    dimensions = settings.embedding_dimensions
    cleaned = [text[:MAX_TEXT_CHARS] for text in texts]

    if provider == "gemini":
        task_type = "RETRIEVAL_QUERY" if task == "query" else "RETRIEVAL_DOCUMENT"
        data = await _post_json(
            GEMINI_URL.format(model=model),
            {"x-goog-api-key": settings.embedding_api_key},
            {
                "requests": [
                    {
                        "model": f"models/{model}",
                        "content": {"parts": [{"text": text}]},
                        "taskType": task_type,
                        "outputDimensionality": dimensions,
                    }
                    for text in cleaned
                ]
            },
        )
        vectors = parse_gemini_response(data)
    else:
        data = await _post_json(
            OPENAI_URL,
            {"Authorization": f"Bearer {settings.embedding_api_key}"},
            {"model": model, "input": cleaned, "dimensions": dimensions},
        )
        vectors = parse_openai_response(data)

    validate_vectors(vectors, len(cleaned), dimensions)
    return vectors


async def embed_document(text: str) -> list[float]:
    """Embed a piece of text that will be stored and searched later."""
    return (await embed_texts([text], task="document"))[0]


async def embed_query(text: str) -> list[float]:
    """Embed a search question."""
    return (await embed_texts([text], task="query"))[0]