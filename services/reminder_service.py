"""
Reminder service for RUS ELITE SPA Telegram Bot.

Periodically checks for upcoming bookings and sends Telegram messages
and/or emails to remind users.  Also handles post-visit feedback
requests and admin broadcast messaging.
"""

from __future__ import annotations

import asyncio
from typing import Any, Dict, Optional

from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import bot_config
from database.db_setup import get_session
from database.models import (
    Booking,
    BookingStatus,
    Expert,
    ReminderChannel,
    ReminderStatus,
    ReminderType,
    Service,
    User,
)
from localization import get_templates
from services.booking_service import BookingService
from services.email_service import EmailService


class ReminderService:
    """Handles automated reminders, feedback requests, and broadcasts."""

    def __init__(self, bot: Any = None) -> None:
        self.bot = bot
        self._email_service = EmailService()

    def set_bot(self, bot: Any) -> None:
        """Set or replace the Telegram bot instance."""
        self.bot = bot

    # ------------------------------------------------------------------
    # Main reminder loop
    # ------------------------------------------------------------------

    async def check_and_send_reminders(self) -> None:
        """Check for due 24 h and 3 h reminders and send them.

        For each eligible booking:
        1. Send a Telegram reminder (if the user has reminders enabled).
        2. Send an email reminder (if the user has email notifications).
        3. Mark the appropriate flag to prevent duplicate sends.
        4. Log every reminder attempt in ``ReminderLog``.
        """
        if self.bot is None:
            logger.warning("ReminderService: no bot instance set – skipping")
            return

        # ── 24-hour reminders ───────────────────────────────────────
        if bot_config.REMINDER_24H_ENABLED:
            await self._process_reminders(hours_before=24)

        # ── 3-hour reminders ────────────────────────────────────────
        if bot_config.REMINDER_3H_ENABLED:
            await self._process_reminders(hours_before=3)

    async def _process_reminders(self, hours_before: int) -> None:
        """Fetch eligible bookings and dispatch reminders."""
        reminder_type = (
            ReminderType.hours_24 if hours_before >= 12 else ReminderType.hours_3
        )

        async with get_session() as session:
            bookings = await BookingService.get_upcoming_reminders(
                session, hours_before=hours_before
            )

            if not bookings:
                return

            logger.info(
                "Found {} booking(s) due for {}h reminder",
                len(bookings),
                hours_before,
            )

            for booking in bookings:
                await self._send_reminders_for_booking(
                    session, booking, hours_before, reminder_type
                )

    async def _send_reminders_for_booking(
        self,
        session: AsyncSession,
        booking: Booking,
        hours_before: int,
        reminder_type: ReminderType,
    ) -> None:
        """Send all applicable reminder channels for a single booking."""
        # Eagerly load the user if not already loaded
        user = booking.user
        if user is None:
            result = await session.execute(
                select(User).where(User.id == booking.user_id)
            )
            user = result.scalar_one_or_none()
        if user is None:
            logger.warning(
                "Reminder: booking id={} has no user – skipped", booking.id
            )
            return

        # Eagerly load the service if not already loaded
        service = booking.service
        if service is None:
            result = await session.execute(
                select(Service).where(Service.id == booking.service_id)
            )
            service = result.scalar_one_or_none()
        if service is None:
            logger.warning(
                "Reminder: booking id={} has no service – skipped", booking.id
            )
            return

        expert_name = (
            booking.expert.name
            if booking.expert
            else ("Any available" if user.language == "en" else "أي متاح")
        )
        language = user.language or "en"

        # ── Telegram reminder ────────────────────────────────────────
        if user.notify_reminders:
            try:
                await self._send_telegram_reminder(
                    user, booking, service, expert_name, hours_before, language
                )
                await BookingService.log_reminder(
                    session,
                    booking.id,
                    reminder_type,
                    ReminderChannel.telegram,
                    ReminderStatus.sent,
                )
            except Exception as exc:
                logger.error(
                    "Telegram reminder failed for booking id={}: {}",
                    booking.id, exc,
                )
                await BookingService.log_reminder(
                    session,
                    booking.id,
                    reminder_type,
                    ReminderChannel.telegram,
                    ReminderStatus.failed,
                    error_message=str(exc),
                )

        # ── Email reminder ───────────────────────────────────────────
        if user.notify_email and user.email:
            try:
                await self._send_email_reminder(
                    user, booking, service, expert_name, hours_before, language
                )
                await BookingService.mark_email_reminder_sent(session, booking.id)
                await BookingService.log_reminder(
                    session,
                    booking.id,
                    reminder_type,
                    ReminderChannel.email,
                    ReminderStatus.sent,
                )
            except Exception as exc:
                logger.error(
                    "Email reminder failed for booking id={}: {}",
                    booking.id, exc,
                )
                await BookingService.log_reminder(
                    session,
                    booking.id,
                    reminder_type,
                    ReminderChannel.email,
                    ReminderStatus.failed,
                    error_message=str(exc),
                )

        # ── Mark the reminder flag ───────────────────────────────────
        await BookingService.mark_reminder_sent(session, booking.id, reminder_type)

    # ------------------------------------------------------------------
    # Telegram reminder
    # ------------------------------------------------------------------

    async def _send_telegram_reminder(
        self,
        user: User,
        booking: Booking,
        service: Any,
        expert_name: str,
        hours_before: int,
        language: str,
    ) -> None:
        """Send a reminder message via Telegram."""
        if self.bot is None:
            return

        t = get_templates(language)
        svc_name = (
            service.name_ar if language == "ar" and service.name_ar
            else service.name_en
        )
        date_str = booking.booking_date.strftime(
            "%d %b %Y" if language == "en" else "%Y/%m/%d"
        )
        time_str = booking.booking_time.strftime(
            "%I:%M %p" if language == "en" else "%H:%M"
        )

        if hours_before >= 12:
            text = t.REMINDER_24H.format(
                name=user.full_name or "Guest",
                service_name=svc_name,
                date=date_str,
                time=time_str,
                expert=expert_name,
            )
        else:
            text = t.REMINDER_3H.format(
                name=user.full_name or "Guest",
                service_name=svc_name,
                time=time_str,
                booking_id=booking.booking_ref,
            )

        try:
            await self.bot.send_message(
                chat_id=user.telegram_id,
                text=text,
                parse_mode="Markdown",
            )
        except Exception as exc:
            logger.warning(
                "Failed to send Telegram reminder to telegram_id={}: {}",
                user.telegram_id, exc,
            )
            raise

    # ------------------------------------------------------------------
    # Email reminder
    # ------------------------------------------------------------------

    async def _send_email_reminder(
        self,
        user: User,
        booking: Booking,
        service: Any,
        expert_name: str,
        hours_before: int,
        language: str,
    ) -> None:
        """Send a reminder email using :class:`EmailService`.

        Uses the dedicated ``send_reminder_24h`` / ``send_reminder_3h``
        methods which try DB templates first, then fall back gracefully.
        """
        if hours_before >= 12:
            await self._email_service.send_reminder_24h(
                user, booking, service, language
            )
        else:
            await self._email_service.send_reminder_3h(
                user, booking, service, language
            )

    # ------------------------------------------------------------------
    # Feedback requests
    # ------------------------------------------------------------------

    async def request_feedbacks(self) -> None:
        """Find completed/confirmed bookings from 3+ hours ago where
        feedback has not been given or requested, and send a feedback
        request with a star-rating inline keyboard.
        """
        if self.bot is None:
            return

        feedback_after_hours = bot_config.FEEDBACK_HOURS_AFTER
        cutoff = await self._now_minus_hours(feedback_after_hours)

        async with get_session() as session:
            result = await session.execute(
                select(Booking).where(
                    Booking.status.in_([
                        BookingStatus.completed,
                        BookingStatus.confirmed,
                    ]),
                    Booking.feedback_given.is_(False),
                    Booking.feedback_requested.is_(False),
                    # The booking datetime should be at least N hours ago
                    # We compare on date for simplicity; the 3h threshold
                    # prevents same-day spam.
                )
            )
            bookings = result.scalars().all()

            for booking in bookings:
                b_dt = await self._booking_datetime(session, booking)
                if b_dt is None or b_dt > cutoff:
                    continue

                user = booking.user
                if user is None:
                    continue

                language = user.language or "en"
                t = get_templates(language)

                try:
                    text = t.FEEDBACK_REQUEST.format(
                        name=user.full_name or "Guest",
                    )
                    from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

                    keyboard = InlineKeyboardMarkup(inline_keyboard=[
                        [
                            InlineKeyboardButton(
                                text=f"{'⭐' * i}",
                                callback_data=f"feedback:rate:{i}",
                            )
                            for i in range(1, 6)
                        ]
                    ])

                    await self.bot.send_message(
                        chat_id=user.telegram_id,
                        text=text,
                        parse_mode="Markdown",
                        reply_markup=keyboard,
                    )

                    booking.feedback_requested = True
                    await session.flush()
                    logger.info(
                        "Feedback request sent for booking id={} to telegram_id={}",
                        booking.id, user.telegram_id,
                    )
                except Exception as exc:
                    logger.error(
                        "Failed to send feedback request for booking id={}: {}",
                        booking.id, exc,
                    )

    # ------------------------------------------------------------------
    # Broadcast
    # ------------------------------------------------------------------

    async def broadcast_message(
        self,
        message_text: str,
        target_lang: Optional[str] = None,
        admin_id: Optional[int] = None,
    ) -> Dict[str, int]:
        """Send a broadcast message to all active users.

        Parameters
        ----------
        message_text:
            The message to send.
        target_lang:
            If set, only send to users with this language code.
        admin_id:
            The admin who initiated the broadcast (for audit logging).

        Returns
        -------
        dict
            ``{sent, failed, total}``.
        """
        if self.bot is None:
            logger.warning("Broadcast: no bot instance – skipped")
            return {"sent": 0, "failed": 0, "total": 0}

        sent = 0
        failed = 0

        async with get_session() as session:
            stmt = select(User).where(
                User.is_active.is_(True),
                User.notify_promos.is_(True),
            )
            if target_lang is not None:
                stmt = stmt.where(User.language == target_lang)
            stmt = stmt.order_by(User.id)

            result = await session.execute(stmt)
            users = result.scalars().all()
            total = len(users)

            for user in users:
                try:
                    await self.bot.send_message(
                        chat_id=user.telegram_id,
                        text=message_text,
                        parse_mode="Markdown",
                    )
                    sent += 1
                except Exception as exc:
                    failed += 1
                    logger.warning(
                        "Broadcast failed for telegram_id={}: {}",
                        user.telegram_id, exc,
                    )

                # Small delay to avoid Telegram rate limits
                await asyncio.sleep(0.05)

        logger.info(
            "Broadcast complete: sent={} failed={} total={}",
            sent, failed, total,
        )
        return {"sent": sent, "failed": failed, "total": total}

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    async def _now_minus_hours(hours: int):
        """Return a datetime that is *hours* ago."""
        from datetime import datetime, timedelta
        return datetime.utcnow() - timedelta(hours=hours)

    @staticmethod
    async def _booking_datetime(
        session: AsyncSession, booking: Booking
    ):
        """Combine a booking's date and time into a single datetime."""
        from datetime import datetime
        try:
            return datetime.combine(booking.booking_date, booking.booking_time)
        except Exception:
            return None