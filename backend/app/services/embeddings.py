"""OpenAI embedding client with batching and strict dimension validation."""

import logging

from openai import AsyncOpenAI

from app.core.config import settings

logger = logging.getLogger(__name__)

_client: AsyncOpenAI | None = None


class EmbeddingError(RuntimeError):
    pass


def get_openai_client() -> AsyncOpenAI:
    global _client
    if not settings.openai_api_key:
        raise EmbeddingError(
            "AI kaliti sozlanmagan. .env faylidagi OPENAI_API_KEY ni to'ldiring."
        )
    if _client is None:
        _client = AsyncOpenAI(
            api_key=settings.openai_api_key,
            base_url=settings.ai_base_url,
            timeout=60.0,
            max_retries=2,
        )
    return _client


async def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed documents in batches. Input order is preserved."""
    if not texts:
        return []

    client = get_openai_client()
    vectors: list[list[float]] = []
    batch_size = max(1, settings.embedding_batch_size)

    for offset in range(0, len(texts), batch_size):
        batch = texts[offset : offset + batch_size]
        kwargs: dict = {
            "model": settings.openai_embedding_model,
            "input": batch,
        }
        if settings.embedding_send_dimensions:
            kwargs["dimensions"] = settings.embedding_dim
        response = await client.embeddings.create(**kwargs)
        ordered = list(response.data)
        # Some OpenAI-compatible providers omit `index`; only sort when present.
        if len(ordered) > 1 and all(item.index is not None for item in ordered):
            ordered.sort(key=lambda item: item.index)
        for item in ordered:
            vector = list(item.embedding)
            if len(vector) != settings.embedding_dim:
                raise EmbeddingError(
                    f"Embedding o'lchami mos emas: kutilgan {settings.embedding_dim}, "
                    f"olingan {len(vector)}. EMBEDDING_DIM va modelni tekshiring."
                )
            vectors.append(vector)
        logger.debug("Embedded %s/%s chunks", min(offset + batch_size, len(texts)), len(texts))

    return vectors


async def embed_query(text: str) -> list[float]:
    vectors = await embed_texts([text])
    return vectors[0]
