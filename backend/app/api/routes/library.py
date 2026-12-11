from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.core.deps import get_current_user
from app.models import Document, DocumentStatus, User
from app.schemas.document import LibraryDocumentOut

router = APIRouter(tags=["library"])


@router.get("/documents", response_model=list[LibraryDocumentOut])
async def list_available_documents(
    _: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """The knowledge base visible to employees (metadata only)."""
    rows = await session.scalars(
        select(Document)
        .where(Document.status == DocumentStatus.READY)
        .order_by(Document.created_at.desc())
    )
    return list(rows)
