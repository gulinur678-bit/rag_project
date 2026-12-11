"""Shared fixtures.

Tests that need a real database are skipped automatically when PostgreSQL with
pgvector is not reachable. Start it with `docker compose up -d db`.
"""

import os

import asyncpg
import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app import models  # noqa: F401 - register metadata
from app.core.database import Base

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL", "postgresql+asyncpg://rag:rag@localhost:5434/rag_test"
)


async def _ensure_database() -> None:
    parsed = make_url(TEST_DATABASE_URL)
    connection = await asyncpg.connect(
        host=parsed.host,
        port=parsed.port or 5432,
        user=parsed.username,
        password=parsed.password,
        database="postgres",
        timeout=3,
    )
    try:
        exists = await connection.fetchval(
            "SELECT 1 FROM pg_database WHERE datname = $1", parsed.database
        )
        if not exists:
            await connection.execute(f'CREATE DATABASE "{parsed.database}"')
    finally:
        await connection.close()


@pytest_asyncio.fixture
async def session_factory():
    engine = None
    try:
        await _ensure_database()
        engine = create_async_engine(TEST_DATABASE_URL, pool_pre_ping=True)
        async with engine.begin() as connection:
            await connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            await connection.run_sync(Base.metadata.drop_all)
            await connection.run_sync(Base.metadata.create_all)
    except Exception as exc:  # noqa: BLE001
        if engine is not None:
            await engine.dispose()
        pytest.skip(f"PostgreSQL test database unavailable: {exc}")

    maker = async_sessionmaker(engine, expire_on_commit=False)
    yield maker
    await engine.dispose()


@pytest.fixture
def make_client(session_factory):
    from httpx import ASGITransport, AsyncClient

    from app.core.database import get_session
    from app.main import app

    def factory():
        async def override_get_session():
            async with session_factory() as session:
                yield session

        app.dependency_overrides[get_session] = override_get_session
        return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")

    yield factory
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def admin_user(session_factory):
    from app.core.security import hash_password
    from app.models import User, UserRole

    async with session_factory() as session:
        user = User(
            email="admin@test.uz",
            full_name="Test Admin",
            hashed_password=hash_password("Admin123!"),
            role=UserRole.ADMIN,
        )
        session.add(user)
        await session.commit()
    return user


async def login(client, email: str, password: str) -> dict[str, str]:
    response = await client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}
