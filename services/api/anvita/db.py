"""Database engine, sessions and tenant scoping.

Every tenant table carries `workspace_id` and is protected twice: application queries filter on it, and
Postgres row-level security (see the initial migration) only exposes rows whose workspace matches the
`app.workspace_id` setting of the current transaction.
"""

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from sqlalchemy import DateTime, MetaData, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from .config import get_settings

NAMING = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


def utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


_engine: AsyncEngine | None = None
_sessionmaker: async_sessionmaker[AsyncSession] | None = None


def engine() -> AsyncEngine:
    global _engine, _sessionmaker
    if _engine is None:
        _engine = create_async_engine(get_settings().database_url, pool_pre_ping=True, pool_size=10, max_overflow=20)
        _sessionmaker = async_sessionmaker(_engine, expire_on_commit=False)
    return _engine


def sessionmaker() -> async_sessionmaker[AsyncSession]:
    engine()
    assert _sessionmaker is not None
    return _sessionmaker


async def dispose() -> None:
    global _engine, _sessionmaker
    if _engine is not None:
        await _engine.dispose()
    _engine, _sessionmaker = None, None


async def set_tenant(session: AsyncSession, workspace_id: uuid.UUID | None, *, bypass: bool = False) -> None:
    """Scope the current transaction for row-level security."""
    await session.execute(text("select set_config('app.workspace_id', :w, true)"), {"w": str(workspace_id or "")})
    await session.execute(text("select set_config('app.bypass_rls', :b, true)"), {"b": "on" if bypass else "off"})


@asynccontextmanager
async def system_session() -> AsyncIterator[AsyncSession]:
    """A session that bypasses RLS — only for auth lookups, the job worker and migrations."""
    async with sessionmaker()() as session:
        async with session.begin():
            await set_tenant(session, None, bypass=True)
            yield session


@asynccontextmanager
async def tenant_session(workspace_id: uuid.UUID) -> AsyncIterator[AsyncSession]:
    async with sessionmaker()() as session:
        async with session.begin():
            await set_tenant(session, workspace_id)
            yield session
