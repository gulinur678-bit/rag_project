import logging
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models import User, UserRole

logger = logging.getLogger(__name__)


async def _ensure_user(
    session: AsyncSession, email: str, password: str, full_name: str, role: UserRole
) -> None:
    email = email.lower().strip()
    existing = await session.scalar(select(User).where(User.email == email))
    if existing:
        return
    session.add(
        User(
            email=email,
            full_name=full_name,
            hashed_password=hash_password(password),
            role=role,
            is_active=True,
        )
    )
    logger.info("Seeded %s account: %s", role, email)


async def seed_demo_users() -> None:
    if not settings.seed_demo_users:
        return
    async with SessionLocal() as session:
        await _ensure_user(
            session,
            settings.seed_admin_email,
            settings.seed_admin_password,
            "Tizim administratori",
            UserRole.ADMIN,
        )
        await _ensure_user(
            session,
            settings.seed_user_email,
            settings.seed_user_password,
            "Demo xodim",
            UserRole.USER,
        )
        await session.commit()


def touch_login(user: User) -> None:
    user.last_login_at = datetime.now(UTC)
