"""Semantic search over pgvector."""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models import Chunk, Document, DocumentStatus


@dataclass(frozen=True)
class RetrievedChunk:
    chunk_id: object
    document_id: object
    document_title: str
    filename: str
    page_number: int
    content: str
    score: float


async def semantic_search(
    session: AsyncSession,
    query_vector: list[float],
    top_k: int | None = None,
    min_similarity: float | None = None,
) -> list[RetrievedChunk]:
    """Return the most similar ready-document chunks with cosine similarity."""
    limit = top_k or settings.retrieval_top_k
    threshold = settings.retrieval_min_similarity if min_similarity is None else min_similarity

    distance = Chunk.embedding.cosine_distance(query_vector)
    stmt = (
        select(
            Chunk.id,
            Chunk.document_id,
            Chunk.page_number,
            Chunk.content,
            Document.title,
            Document.original_filename,
            (1 - distance).label("score"),
        )
        .join(Document, Chunk.document_id == Document.id)
        .where(Document.status == DocumentStatus.READY)
        .where(distance <= 1 - threshold)
        .order_by(distance)
        .limit(limit)
    )

    rows = (await session.execute(stmt)).all()
    return [
        RetrievedChunk(
            chunk_id=row.id,
            document_id=row.document_id,
            document_title=row.title,
            filename=row.original_filename,
            page_number=row.page_number,
            content=row.content,
            score=round(float(row.score), 3),
        )
        for row in rows
    ]
