"""
User service for RUS ELITE SPA Telegram Bot.

Provides all user-related database operations using SQLAlchemy 2.0
async ``select()`` / ``update()`` style queries.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import List, Optional

from loguru import logger
from sqlalchemy import Select, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import User


class UserService:
    """Stateless service layer for :class:`User` CRUD operations."""

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------

    @staticmethod
    async def get_by_telegram_id(
        session: AsyncSession, telegram_id: int
    ) -> Optional[User]:
        """Return a user by their Telegram ID, or *None* if not found."""
        result = await session.execute(
            select(User).where(User.telegram_id == telegram_id)
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def get_by_id(
        session: AsyncSession, user_id: int
    ) -> Optional[User]:
        """Return a user by their primary key, or *None* if not found."""
        result = await session.execute(
            select(User).where(User.id == user_id)
        )
        return result.scalar_one_or_none()

    # ------------------------------------------------------------------
    # Create
    # ------------------------------------------------------------------

    @staticmethod
    async def create_user(
        session: AsyncSession,
        telegram_id: int,
        username: Optional[str],
        full_name: Optional[str],
        phone: Optional[str],
        email: Optional[str],
        language: str,
        is_admin: bool = False,
    ) -> User:
        """Create a new user with ``onboarded=False``."""
        user = User(
            telegram_id=telegram_id,
            username=username,
            full_name=full_name,
            phone=phone,
            email=email,
            language=language,
            is_admin=is_admin,
            onboarded=False,
        )
        session.add(user)
        await session.flush()
        logger.info("Created user id={} telegram_id={}", user.id, telegram_id)
        return user

    # ------------------------------------------------------------------
    # Onboarding
    # ------------------------------------------------------------------

    @staticmethod
    async def complete_onboarding(
        session: AsyncSession,
        user_id: int,
        full_name: str,
        phone: Optional[str],
        email: Optional[str],
    ) -> User:
        """Mark a user as onboarded and update their profile fields."""
        result = await session.execute(
            select(User).where(User.id == user_id)
        )
        user = result.scalar_one_or_none()
        if user is None:
            raise ValueError(f"User id={user_id} not found")

        user.full_name = full_name
        user.phone = phone
        user.email = email
        user.onboarded = True
        await session.flush()
        logger.info("User id={} onboarding completed", user_id)
        return user

    # ------------------------------------------------------------------
    # Profile updates
    # ------------------------------------------------------------------

    @staticmethod
    async def update_language(
        session: AsyncSession, telegram_id: int, language: str
    ) -> None:
        await session.execute(
            update(User)
            .where(User.telegram_id == telegram_id)
            .values(language=language, last_active=datetime.utcnow())
        )
        await session.flush()
        logger.debug("User telegram_id={} language set to {}", telegram_id, language)

    @staticmethod
    async def update_name(
        session: AsyncSession, user_id: int, name: str
    ) -> None:
        await session.execute(
            update(User)
            .where(User.id == user_id)
            .values(full_name=name, last_active=datetime.utcnow())
        )
        await session.flush()

    @staticmethod
    async def update_phone(
        session: AsyncSession, user_id: int, phone: str
    ) -> None:
        await session.execute(
            update(User)
            .where(User.id == user_id)
            .values(phone=phone, last_active=datetime.utcnow())
        )
        await session.flush()

    @staticmethod
    async def update_email(
        session: AsyncSession, user_id: int, email: str
    ) -> None:
        await session.execute(
            update(User)
            .where(User.id == user_id)
            .values(email=email, last_active=datetime.utcnow())
        )
        await session.flush()

    @staticmethod
    async def update_last_active(
        session: AsyncSession, user_id: int
    ) -> None:
        await session.execute(
            update(User)
            .where(User.id == user_id)
            .values(last_active=datetime.utcnow())
        )
        await session.flush()

    # ------------------------------------------------------------------
    # Notification toggles
    # ------------------------------------------------------------------

    @staticmethod
    async def toggle_reminders(
        session: AsyncSession, user_id: int
    ) -> bool:
        """Toggle ``notify_reminders`` and return the new value."""
        result = await session.execute(
            select(User).where(User.id == user_id)
        )
        user = result.scalar_one_or_none()
        if user is None:
            raise ValueError(f"User id={user_id} not found")
        user.notify_reminders = not user.notify_reminders
        await session.flush()
        return user.notify_reminders

    @staticmethod
    async def toggle_promos(
        session: AsyncSession, user_id: int
    ) -> bool:
        """Toggle ``notify_promos`` and return the new value."""
        result = await session.execute(
            select(User).where(User.id == user_id)
        )
        user = result.scalar_one_or_none()
        if user is None:
            raise ValueError(f"User id={user_id} not found")
        user.notify_promos = not user.notify_promos
        await session.flush()
        return user.notify_promos

    @staticmethod
    async def toggle_email_notifications(
        session: AsyncSession, user_id: int
    ) -> bool:
        """Toggle ``notify_email`` and return the new value."""
        result = await session.execute(
            select(User).where(User.id == user_id)
        )
        user = result.scalar_one_or_none()
        if user is None:
            raise ValueError(f"User id={user_id} not found")
        user.notify_email = not user.notify_email
        await session.flush()
        return user.notify_email

    # ------------------------------------------------------------------
    # Listing / Search
    # ------------------------------------------------------------------

    @staticmethod
    async def get_all_users(
        session: AsyncSession,
        active_only: bool = True,
        limit: int = 100,
        offset: int = 0,
    ) -> List[User]:
        """Return a paginated list of users."""
        stmt = select(User).order_by(User.id.desc())
        if active_only:
            stmt = stmt.where(User.is_active.is_(True))
        stmt = stmt.offset(offset).limit(limit)
        result = await session.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def search_users(
        session: AsyncSession,
        query: str,
        limit: int = 20,
    ) -> List[User]:
        """Search users by name, phone, email, or Telegram ID."""
        pattern = f"%{query}%"
        stmt = (
            select(User)
            .where(
                or_(
                    User.full_name.ilike(pattern),
                    User.phone.ilike(pattern),
                    User.email.ilike(pattern),
                    User.username.ilike(pattern),
                )
                if not query.isdigit()
                else or_(
                    User.telegram_id == int(query),
                    User.phone.ilike(pattern),
                    User.full_name.ilike(pattern),
                )
            )
            .order_by(User.id.desc())
            .limit(limit)
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())

    # ------------------------------------------------------------------
    # Soft delete
    # ------------------------------------------------------------------

    @staticmethod
    async def delete_user(
        session: AsyncSession, user_id: int
    ) -> bool:
        """Soft-delete a user by setting ``is_active=False``. Returns *True* on success."""
        result = await session.execute(
            select(User).where(User.id == user_id)
        )
        user = result.scalar_one_or_none()
        if user is None:
            return False
        user.is_active = False
        await session.flush()
        logger.info("Soft-deleted user id={}", user_id)
        return True

    # ------------------------------------------------------------------
    # Stats
    # ------------------------------------------------------------------

    @staticmethod
    async def get_active_users_count(
        session: AsyncSession, days: int = 7
    ) -> int:
        """Count users active in the last *days* days."""
        cutoff = datetime.utcnow() - timedelta(days=days)
        result = await session.execute(
            select(func.count(User.id)).where(
                User.is_active.is_(True),
                User.last_active >= cutoff,
            )
        )
        return result.scalar_one()

    @staticmethod
    async def get_user_stats(session: AsyncSession) -> dict:
        """Return aggregate user statistics.

        Returns a dict with keys:
        ``total``, ``active_this_week``, ``new_this_month``.
        """
        # Total users
        total_result = await session.execute(
            select(func.count(User.id))
        )
        total = total_result.scalar_one()

        # Active this week (7 days)
        week_ago = datetime.utcnow() - timedelta(days=7)
        active_result = await session.execute(
            select(func.count(User.id)).where(
                User.is_active.is_(True),
                User.last_active >= week_ago,
            )
        )
        active_this_week = active_result.scalar_one()

        # New this month
        month_start = datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        new_result = await session.execute(
            select(func.count(User.id)).where(
                User.member_since >= month_start,
            )
        )
        new_this_month = new_result.scalar_one()

        return {
            "total": total,
            "active_this_week": active_this_week,
            "new_this_month": new_this_month,
        }