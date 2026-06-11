"""
Database setup module for RUS ELITE SPA Telegram Bot.

Uses SQLAlchemy 2.0 async engine with aiosqlite.
Exports a singleton ``DatabaseManager`` and convenience functions
``init_db()`` / ``close_db()`` / ``get_session()``.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from config import bot_config

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Declarative base shared by all models
# ---------------------------------------------------------------------------

class Base(DeclarativeBase):
    """SQLAlchemy 2.0 declarative base for all ORM models."""

    pass


# ---------------------------------------------------------------------------
# Database URL conversion helper
# ---------------------------------------------------------------------------

def _to_async_url(sync_url: str) -> str:
    """
    Convert a standard ``sqlite:///path`` URL to the async variant
    ``sqlite+aiosqlite:///path`` used by SQLAlchemy async engine.
    """
    if sync_url.startswith("sqlite:///"):
        return sync_url.replace("sqlite:///", "sqlite+aiosqlite:///", 1)
    # For other dialects (PostgreSQL, MySQL, etc.) assume the URL is
    # already async-compatible or pass through as-is.
    return sync_url


# ---------------------------------------------------------------------------
# Singleton database manager
# ---------------------------------------------------------------------------

class DatabaseManager:
    """
    Manages the async SQLAlchemy engine and session factory.

    Usage::

        from database.db_setup import get_session, init_db, close_db
    """

    _instance: "DatabaseManager | None" = None

    def __new__(cls) -> "DatabaseManager":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self) -> None:
        if self._initialized:
            return

        async_url = _to_async_url(bot_config.DATABASE_URL)

        self.engine = create_async_engine(
            async_url,
            echo=False,
            pool_pre_ping=True,
        )
        self.session_factory = async_sessionmaker(
            bind=self.engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )
        self._initialized = True

        logger.info("DatabaseManager initialised (url=%s)", async_url)

    # -- lifecycle --------------------------------------------------------

    async def create_tables(self) -> None:
        """Create all tables defined in imported model modules."""
        # Import models so they register with Base.metadata
        import database.models  # noqa: F401

        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("Database tables created/verified")

    async def dispose(self) -> None:
        """Dispose of the engine connection pool."""
        await self.engine.dispose()
        logger.info("Database engine disposed")


# ---------------------------------------------------------------------------
# Module-level convenience API
# ---------------------------------------------------------------------------

def _get_manager() -> DatabaseManager:
    return DatabaseManager()


async def init_db() -> None:
    """Create all tables. Call once at bot startup."""
    manager = _get_manager()
    await manager.create_tables()


async def close_db() -> None:
    """Dispose the engine. Call once at bot shutdown."""
    manager = _get_manager()
    await manager.dispose()


@asynccontextmanager
async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Async context manager that yields a new :class:`AsyncSession`.

    The session is automatically closed when the context block exits.

    Example::

        async with get_session() as session:
            result = await session.execute(select(User))
            users = result.scalars().all()
    """
    manager = _get_manager()
    async with manager.session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise