"""Integration tests for pgvector search and the ingestion pipeline."""

import hashlib

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.models import Chunk, Document, DocumentStatus

pytestmark = pytest.mark.integration

DIM = settings.embedding_dim


def unit_vector(position: int, value: float = 1.0) -> list[float]:
    vector = [0.0] * DIM
    vector[position] = value
    return vector


@pytest.mark.asyncio
async def test_semantic_search_orders_by_similarity_and_filters_status(session_factory):
    from app.services.retrieval import semantic_search

    async with session_factory() as session:
        ready = Document(
            title="Tayyor hujjat",
            original_filename="ready.pdf",
            stored_filename="ready.pdf",
            sha256="a" * 64,
            size_bytes=10,
            status=DocumentStatus.READY,
            page_count=1,
        )
        failed = Document(
            title="Xato hujjat",
            original_filename="failed.pdf",
            stored_filename="failed.pdf",
            sha256="b" * 64,
            size_bytes=10,
            status=DocumentStatus.FAILED,
            page_count=1,
        )
        session.add_all([ready, failed])
        await session.flush()

        matching = [0.0] * DIM
        matching[0] = 1.0
        unrelated = [0.0] * DIM
        unrelated[1] = 1.0

        session.add_all(
            [
                Chunk(
                    document_id=ready.id,
                    page_number=1,
                    chunk_index=0,
                    content="Ish vaqti 09:00 dan 18:00 gacha.",
                    embedding=matching,
                ),
                Chunk(
                    document_id=ready.id,
                    page_number=2,
                    chunk_index=1,
                    content="Tushlik 13:00 dan 14:00 gacha.",
                    embedding=unrelated,
                ),
                Chunk(
                    document_id=failed.id,
                    page_number=1,
                    chunk_index=0,
                    content="Bu hujjat indekslanmagan.",
                    embedding=matching,
                ),
            ]
        )
        await session.commit()

        results = await semantic_search(
            session, matching, top_k=5, min_similarity=0.5
        )

    assert len(results) == 1
    assert results[0].document_title == "Tayyor hujjat"
    assert results[0].page_number == 1
    assert results[0].score == pytest.approx(1.0, abs=1e-3)


@pytest.mark.asyncio
async def test_ingestion_pipeline_extracts_chunks_and_marks_ready(
    session_factory, monkeypatch, tmp_path
):
    from reportlab.pdfgen import canvas

    from app.services import ingestion

    monkeypatch.setattr(ingestion, "SessionLocal", session_factory)
    monkeypatch.setattr(ingestion.settings, "upload_dir", tmp_path)

    pdf_path = tmp_path / "policy.pdf"
    pdf = canvas.Canvas(str(pdf_path))
    pdf.drawString(72, 750, "Ish vaqti 09:00 dan 18:00 gacha.")
    pdf.drawString(72, 730, "Tushlik tanaffusi 13:00 dan 14:00 gacha.")
    pdf.showPage()
    pdf.drawString(72, 750, "Masofadan ishlash haftada 2 kungacha mumkin.")
    pdf.save()
    content = pdf_path.read_bytes()

    async def fake_embed(texts: list[str]) -> list[list[float]]:
        return [[0.5] * DIM for _ in texts]

    monkeypatch.setattr(ingestion, "embed_texts", fake_embed)

    async with session_factory() as session:
        document = Document(
            title="Ichki tartib",
            original_filename="policy.pdf",
            stored_filename=pdf_path.name,
            sha256=hashlib.sha256(content).hexdigest(),
            size_bytes=len(content),
            status=DocumentStatus.PENDING,
        )
        session.add(document)
        await session.commit()
        document_id = document.id

    await ingestion.process_document(document_id)

    async with session_factory() as session:
        processed = await session.get(Document, document_id)
        chunks = (
            await session.scalars(
                select(Chunk)
                .where(Chunk.document_id == document_id)
                .order_by(Chunk.chunk_index)
            )
        ).all()

    assert processed is not None
    assert processed.status == DocumentStatus.READY
    assert processed.progress == 100
    assert processed.page_count == 2
    assert len(chunks) >= 2
    assert {chunk.page_number for chunk in chunks} == {1, 2}
    assert all(chunk.content for chunk in chunks)
    assert all(len(chunk.embedding) == DIM for chunk in chunks)
