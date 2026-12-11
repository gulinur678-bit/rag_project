import asyncio
import logging
from datetime import UTC, datetime

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import SessionLocal
from app.models import Chunk, Document, DocumentStatus
from app.services.chunking import chunk_pages
from app.services.embeddings import embed_texts
from app.services.pdf import extract_pages

logger = logging.getLogger(__name__)


async def _set_failed(document_id, message: str) -> None:
    async with SessionLocal() as session:
        document = await session.get(Document, document_id)
        if document is None:
            return
        document.status = DocumentStatus.FAILED
        document.error_message = message[:1000]
        document.progress = 0
        await session.commit()


async def process_document(document_id) -> None:
    """Extract, chunk and embed one PDF. Designed to run as a background task."""
    async with SessionLocal() as session:
        document = await session.get(Document, document_id)
        if document is None:
            logger.warning("Document %s disappeared before processing", document_id)
            return
        if document.status == DocumentStatus.PROCESSING:
            return

        document.status = DocumentStatus.PROCESSING
        document.progress = 5
        document.error_message = None
        await session.commit()

        try:
            path = settings.upload_dir / document.stored_filename
            pages = await asyncio.to_thread(extract_pages, path)
            if not pages:
                raise ValueError(
                    "PDFdan matn ajratib olinmadi. Fayl skanerlangan rasm bo'lishi mumkin — "
                    "OCR qo'llab-quvvatlanmaydi."
                )

            document.page_count = pages[-1].page_number
            document.progress = 10
            await session.commit()

            chunks = chunk_pages(pages, settings.chunk_size, settings.chunk_overlap)
            if not chunks:
                raise ValueError("Hujjatdan chunk yaratib bo'lmadi.")

            total = len(chunks)
            vectors: list[list[float]] = []
            batch_size = max(1, settings.embedding_batch_size)
            for offset in range(0, total, batch_size):
                batch = chunks[offset : offset + batch_size]
                vectors.extend(await embed_texts([item.content for item in batch]))
                done = min(offset + batch_size, total)
                document.progress = 10 + int(80 * done / total)
                await session.commit()

            await session.execute(delete(Chunk).where(Chunk.document_id == document.id))
            session.add_all(
                [
                    Chunk(
                        document_id=document.id,
                        page_number=chunk.page_number,
                        chunk_index=chunk.chunk_index,
                        content=chunk.content,
                        embedding=vector,
                    )
                    for chunk, vector in zip(chunks, vectors, strict=True)
                ]
            )
            document.status = DocumentStatus.READY
            document.progress = 100
            document.processed_at = datetime.now(UTC)
            document.error_message = None
            await session.commit()
            logger.info("Processed document %s (%s chunks)", document.id, len(chunks))
        except Exception as exc:  # noqa: BLE001 - status must always be recorded
            logger.exception("Document processing failed: %s", document_id)
            await session.rollback()
            await _set_failed(document_id, str(exc))


async def mark_pending(session: AsyncSession, document: Document) -> None:
    document.status = DocumentStatus.PENDING
    document.progress = 0
    document.error_message = None
    await session.commit()
