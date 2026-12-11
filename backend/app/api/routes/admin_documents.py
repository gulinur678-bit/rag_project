import hashlib
import logging
import uuid
from pathlib import Path

import aiofiles
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_session
from app.core.deps import require_admin
from app.models import Document, DocumentStatus, User
from app.schemas.document import DocumentOut
from app.services.ingestion import mark_pending, process_document

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/admin/documents", tags=["admin:documents"])

_ALLOWED_CONTENT_TYPES = {"application/pdf", "application/x-pdf", "application/octet-stream"}


def _clean_title(filename: str) -> str:
    stem = Path(filename).stem.replace("_", " ").replace("-", " ").strip()
    return (stem or "Hujjat")[:300]


async def _store_upload(upload: UploadFile) -> tuple[str, int, str]:
    """Stream the upload to disk, enforcing size limits and hashing content."""
    filename = upload.filename or ""
    if Path(filename).suffix.lower() != ".pdf":
        raise HTTPException(status_code=400, detail="Faqat PDF fayllar qabul qilinadi.")
    if upload.content_type and upload.content_type not in _ALLOWED_CONTENT_TYPES:
        raise HTTPException(status_code=400, detail="Fayl turi PDF bo'lishi kerak.")

    settings.ensure_directories()
    stored_name = f"{uuid.uuid4().hex}.pdf"
    path = settings.upload_dir / stored_name
    max_bytes = settings.max_upload_mb * 1024 * 1024
    digest = hashlib.sha256()
    size = 0

    try:
        async with aiofiles.open(path, "wb") as handle:
            while data := await upload.read(1024 * 1024):
                size += len(data)
                if size > max_bytes:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"Fayl hajmi {settings.max_upload_mb} MB dan oshmasligi kerak.",
                    )
                digest.update(data)
                await handle.write(data)
    except Exception:
        path.unlink(missing_ok=True)
        raise

    if size == 0:
        path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="Bo'sh fayl yuklab bo'lmaydi.")

    return stored_name, size, digest.hexdigest()


@router.post("", response_model=DocumentOut, status_code=status.HTTP_202_ACCEPTED)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    stored_name, size, sha256 = await _store_upload(file)
    path = settings.upload_dir / stored_name

    duplicate = await session.scalar(select(Document).where(Document.sha256 == sha256))
    if duplicate is not None:
        path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Bu hujjat allaqachon yuklangan: {duplicate.original_filename}",
        )

    original_filename = Path(file.filename or "hujjat.pdf").name[:300]
    document = Document(
        title=_clean_title(original_filename),
        original_filename=original_filename,
        stored_filename=stored_name,
        sha256=sha256,
        size_bytes=size,
        status=DocumentStatus.PENDING,
        uploaded_by=admin.id,
    )
    session.add(document)
    await session.commit()
    await session.refresh(document)

    background_tasks.add_task(process_document, document.id)
    return document


@router.get("", response_model=list[DocumentOut])
async def list_documents(
    status_filter: DocumentStatus | None = Query(default=None, alias="status"),
    q: str | None = Query(default=None, max_length=200),
    _: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    stmt = select(Document).order_by(Document.created_at.desc())
    if status_filter is not None:
        stmt = stmt.where(Document.status == status_filter)
    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            Document.title.ilike(pattern) | Document.original_filename.ilike(pattern)
        )
    rows = await session.scalars(stmt.limit(500))
    return list(rows)


@router.get("/{document_id}", response_model=DocumentOut)
async def get_document(
    document_id: uuid.UUID,
    _: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    document = await session.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Hujjat topilmadi.")
    return document


@router.get("/{document_id}/file")
async def download_document(
    document_id: uuid.UUID,
    _: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    document = await session.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Hujjat topilmadi.")
    path = settings.upload_dir / document.stored_filename
    if not path.exists():
        raise HTTPException(status_code=404, detail="Fayl diskda topilmadi.")
    return FileResponse(
        path,
        media_type="application/pdf",
        filename=document.original_filename,
    )


@router.post(
    "/{document_id}/reprocess",
    response_model=DocumentOut,
    status_code=status.HTTP_202_ACCEPTED,
)
async def reprocess_document(
    document_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    _: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    document = await session.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Hujjat topilmadi.")
    if document.status == DocumentStatus.PROCESSING:
        raise HTTPException(status_code=409, detail="Hujjat hozir qayta ishlanmoqda.")
    if not (settings.upload_dir / document.stored_filename).exists():
        raise HTTPException(status_code=404, detail="Fayl diskda topilmadi.")

    await mark_pending(session, document)
    await session.refresh(document)
    background_tasks.add_task(process_document, document.id)
    return document


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: uuid.UUID,
    _: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    document = await session.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Hujjat topilmadi.")

    stored_name = document.stored_filename
    await session.delete(document)
    await session.commit()
    (settings.upload_dir / stored_name).unlink(missing_ok=True)
