import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.core.deps import require_admin
from app.core.security import hash_password
from app.models import (
    Chunk,
    Conversation,
    Document,
    DocumentStatus,
    Message,
    User,
    UserRole,
)
from app.schemas.auth import UserOut
from app.schemas.document import AdminStats
from app.schemas.user import UserCreate, UserUpdate

router = APIRouter(prefix="/admin", tags=["admin"])


async def _active_admin_count(session: AsyncSession) -> int:
    return (
        await session.scalar(
            select(func.count())
            .select_from(User)
            .where(User.role == UserRole.ADMIN, User.is_active.is_(True))
        )
    ) or 0


async def _get_user(session: AsyncSession, user_id: uuid.UUID) -> User:
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Foydalanuvchi topilmadi.")
    return user


@router.get("/stats", response_model=AdminStats)
async def stats(
    _: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    async def count(model) -> int:
        return (await session.scalar(select(func.count()).select_from(model))) or 0

    documents_total = await count(Document)
    chunks_total = await count(Chunk)
    conversations_total = await count(Conversation)
    messages_total = await count(Message)

    status_rows = await session.execute(
        select(Document.status, func.count()).group_by(Document.status)
    )
    by_status = {row[0]: row[1] for row in status_rows.all()}

    storage_bytes = (
        await session.scalar(select(func.coalesce(func.sum(Document.size_bytes), 0)))
    ) or 0
    users_active = (
        await session.scalar(
            select(func.count()).select_from(User).where(User.is_active.is_(True))
        )
    ) or 0

    return AdminStats(
        users_total=await count(User),
        users_active=users_active,
        documents_total=documents_total,
        documents_ready=by_status.get(DocumentStatus.READY, 0),
        documents_processing=by_status.get(DocumentStatus.PROCESSING, 0)
        + by_status.get(DocumentStatus.PENDING, 0),
        documents_failed=by_status.get(DocumentStatus.FAILED, 0),
        chunks_total=chunks_total,
        conversations_total=conversations_total,
        messages_total=messages_total,
        storage_bytes=storage_bytes,
    )


@router.get("/users", response_model=list[UserOut])
async def list_users(
    q: str | None = Query(default=None, max_length=200),
    role: UserRole | None = Query(default=None),
    _: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    stmt = select(User).order_by(User.created_at.desc())
    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(User.full_name.ilike(pattern) | User.email.ilike(pattern))
    if role is not None:
        stmt = stmt.where(User.role == role)
    rows = await session.scalars(stmt.limit(500))
    return list(rows)


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def create_user(
    payload: UserCreate,
    _: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    email = payload.email.lower().strip()
    existing = await session.scalar(select(User).where(User.email == email))
    if existing is not None:
        raise HTTPException(status_code=409, detail="Bu email allaqachon ro'yxatda bor.")

    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role=payload.role,
        is_active=True,
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user


@router.patch("/users/{user_id}", response_model=UserOut)
async def update_user(
    user_id: uuid.UUID,
    payload: UserUpdate,
    admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    user = await _get_user(session, user_id)

    demoting_last_admin = (
        user.role == UserRole.ADMIN
        and (
            (payload.role is not None and payload.role != UserRole.ADMIN)
            or payload.is_active is False
        )
        and await _active_admin_count(session) <= 1
    )
    if demoting_last_admin:
        raise HTTPException(
            status_code=400,
            detail="Oxirgi faol administratorni o'chirib yoki bloklab bo'lmaydi.",
        )

    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
    if payload.role is not None:
        user.role = payload.role
    if payload.is_active is not None:
        if user.id == admin.id and payload.is_active is False:
            raise HTTPException(status_code=400, detail="O'zingizni bloklay olmaysiz.")
        user.is_active = payload.is_active
    if payload.password is not None:
        user.hashed_password = hash_password(payload.password)

    await session.commit()
    await session.refresh(user)
    return user


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: uuid.UUID,
    admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    user = await _get_user(session, user_id)
    if user.id == admin.id:
        raise HTTPException(status_code=400, detail="O'zingizni o'chira olmaysiz.")
    if user.role == UserRole.ADMIN and await _active_admin_count(session) <= 1:
        raise HTTPException(
            status_code=400, detail="Oxirgi administratorni o'chirib bo'lmaydi."
        )

    await session.delete(user)
    await session.commit()
