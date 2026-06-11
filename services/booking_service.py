"""
Booking service for RUS ELITE SPA Telegram Bot.

Provides all booking-related database operations including creation,
cancellation, rescheduling, availability checking, reminders, and
statistics.  All queries use SQLAlchemy 2.0 ``select()`` / ``update()``
style with async execution.
"""

from __future__ import annotations

import secrets
import string
from datetime import date, datetime, time, timedelta
from typing import Dict, List, Optional

from loguru import logger
from sqlalchemy import Select, and_, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from config import bot_config
from database.models import (
    Booking,
    BookingStatus,
    Expert,
    Feedback,
    ReminderChannel,
    ReminderLog,
    ReminderStatus,
    ReminderType,
    Service,
    User,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_ALPHANUM = string.ascii_uppercase + string.digits


def _generate_booking_ref() -> str:
    """Generate a unique 8-character alphanumeric booking reference."""
    return "".join(secrets.choice(_ALPHANUM) for _ in range(8))


def _time_to_minutes(t: time) -> int:
    """Convert a :class:`time` object to total minutes since midnight."""
    return t.hour * 60 + t.minute


def _parse_working_hours() -> tuple[int, int]:
    """Parse the global working hours from config into (start_minutes, end_minutes)."""
    start_parts = bot_config.WORKING_HOURS_START.split(":")
    end_parts = bot_config.WORKING_HOURS_END.split(":")
    start_min = int(start_parts[0]) * 60 + int(start_parts[1])
    end_min = int(end_parts[0]) * 60 + int(end_parts[1])
    return start_min, end_min


def is_working_day(target_date: date) -> bool:
    """Check if *target_date* falls on a working day according to config.

    Uses the ``WORKING_DAYS`` list from :data:`bot_config`.  The comparison
    is case-insensitive and supports both full English names (``"Monday"``)
    and three-letter abbreviations (``"Mon"``).
    """
    day_name = target_date.strftime("%A")  # e.g. "Monday"
    for wd in bot_config.WORKING_DAYS:
        if wd.lower().startswith(day_name[:3].lower()):
            return True
    return False


# ---------------------------------------------------------------------------
# BookingService
# ---------------------------------------------------------------------------

class BookingService:
    """Stateless service layer for :class:`Booking` operations."""

    # ------------------------------------------------------------------
    # Create
    # ------------------------------------------------------------------

    @staticmethod
    async def create_booking(
        session: AsyncSession,
        user_id: int,
        service_key: str,
        expert_id: Optional[int],
        booking_date: date,
        booking_time: time,
        duration: int,
        is_couple: bool,
        price: float,
        includes_tax: bool,
        notes: Optional[str] = None,
    ) -> Booking:
        """Create a confirmed booking.

        Looks up the :class:`Service` by *service_key*, generates a unique
        ``booking_ref``, creates the booking with status ``confirmed``,
        and updates the user's visit/spending counters.
        """
        # Resolve service
        svc_result = await session.execute(
            select(Service).where(Service.service_key == service_key)
        )
        service = svc_result.scalar_one_or_none()
        if service is None:
            raise ValueError(f"Service key='{service_key}' not found")

        # Generate a unique booking reference
        for _ in range(10):
            ref = _generate_booking_ref()
            existing = await session.execute(
                select(Booking).where(Booking.booking_ref == ref)
            )
            if existing.scalar_one_or_none() is None:
                break
        else:
            raise RuntimeError("Could not generate a unique booking reference")

        booking = Booking(
            booking_ref=ref,
            user_id=user_id,
            service_id=service.id,
            expert_id=expert_id,
            booking_date=booking_date,
            booking_time=booking_time,
            duration=duration,
            is_couple=is_couple,
            price=price,
            includes_tax=includes_tax,
            status=BookingStatus.confirmed,
            notes=notes,
        )
        session.add(booking)
        await session.flush()

        # Update user counters
        await session.execute(
            update(User)
            .where(User.id == user_id)
            .values(
                total_spent=User.total_spent + price,
                total_visits=User.total_visits + 1,
            )
        )

        logger.info(
            "Booking created ref={} user_id={} service={} date={} time={}",
            ref, user_id, service_key, booking_date, booking_time,
        )
        return booking

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------

    @staticmethod
    async def get_by_ref(
        session: AsyncSession, booking_ref: str
    ) -> Optional[Booking]:
        """Return a booking by its reference string."""
        result = await session.execute(
            select(Booking).where(Booking.booking_ref == booking_ref)
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def get_user_bookings(
        session: AsyncSession,
        user_id: int,
        include_completed: bool = False,
        limit: int = 20,
    ) -> List[Booking]:
        """Return a user's bookings, most-recent first.

        By default only *active* bookings are returned.  Set
        *include_completed* to include completed, cancelled and no-show
        bookings as well.
        """
        stmt = select(Booking).where(Booking.user_id == user_id)
        if not include_completed:
            stmt = stmt.where(
                Booking.status.in_([
                    BookingStatus.pending,
                    BookingStatus.confirmed,
                    BookingStatus.in_progress,
                ])
            )
        stmt = stmt.order_by(Booking.booking_date.desc(), Booking.booking_time.desc()).limit(limit)
        result = await session.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def get_all_bookings(
        session: AsyncSession,
        status: Optional[BookingStatus] = None,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[Booking]:
        """Return a paginated, filterable list of bookings."""
        stmt = select(Booking).order_by(Booking.booking_date.desc(), Booking.booking_time.desc())
        if status is not None:
            stmt = stmt.where(Booking.status == status)
        if date_from is not None:
            stmt = stmt.where(Booking.booking_date >= date_from)
        if date_to is not None:
            stmt = stmt.where(Booking.booking_date <= date_to)
        stmt = stmt.offset(offset).limit(limit)
        result = await session.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def get_bookings_by_date(
        session: AsyncSession,
        booking_date: date,
        status: Optional[BookingStatus] = None,
    ) -> List[Booking]:
        """Return all bookings for a given date, optionally filtered by status."""
        stmt = select(Booking).where(Booking.booking_date == booking_date)
        if status is not None:
            stmt = stmt.where(Booking.status == status)
        stmt = stmt.order_by(Booking.booking_time)
        result = await session.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def get_today_bookings(session: AsyncSession) -> List[Booking]:
        """Return today's bookings (active statuses only)."""
        today = date.today()
        stmt = (
            select(Booking)
            .where(
                Booking.booking_date == today,
                Booking.status.in_([
                    BookingStatus.pending,
                    BookingStatus.confirmed,
                    BookingStatus.in_progress,
                ]),
            )
            .order_by(Booking.booking_time)
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())

    # ------------------------------------------------------------------
    # Status mutations
    # ------------------------------------------------------------------

    @staticmethod
    async def cancel_booking(
        session: AsyncSession, booking_id: int
    ) -> bool:
        """Set a booking's status to ``cancelled``.  Returns *True* on success."""
        result = await session.execute(
            select(Booking).where(Booking.id == booking_id)
        )
        booking = result.scalar_one_or_none()
        if booking is None:
            return False
        booking.status = BookingStatus.cancelled
        await session.flush()
        logger.info("Booking id={} ref={} cancelled", booking_id, booking.booking_ref)
        return True

    @staticmethod
    async def reschedule_booking(
        session: AsyncSession,
        booking_id: int,
        new_date: date,
        new_time: time,
    ) -> Booking:
        """Reschedule a booking to a new date/time.  Returns the updated booking."""
        result = await session.execute(
            select(Booking).where(Booking.id == booking_id)
        )
        booking = result.scalar_one_or_none()
        if booking is None:
            raise ValueError(f"Booking id={booking_id} not found")
        booking.booking_date = new_date
        booking.booking_time = new_time
        # Reset reminder flags so they fire again for the new schedule
        booking.reminder_24h_sent = False
        booking.reminder_3h_sent = False
        booking.email_reminder_sent = False
        await session.flush()
        logger.info(
            "Booking id={} rescheduled to {} {}",
            booking_id, new_date, new_time,
        )
        return booking

    @staticmethod
    async def update_status(
        session: AsyncSession, booking_id: int, status: BookingStatus
    ) -> Booking:
        """Update a booking's status.  Returns the refreshed booking."""
        result = await session.execute(
            select(Booking).where(Booking.id == booking_id)
        )
        booking = result.scalar_one_or_none()
        if booking is None:
            raise ValueError(f"Booking id={booking_id} not found")
        booking.status = status
        await session.flush()
        logger.info("Booking id={} status -> {}", booking_id, status.value)
        return booking

    @staticmethod
    async def update_admin_notes(
        session: AsyncSession, booking_id: int, notes: str
    ) -> None:
        """Set the admin notes on a booking."""
        await session.execute(
            update(Booking)
            .where(Booking.id == booking_id)
            .values(admin_notes=notes)
        )
        await session.flush()

    # ------------------------------------------------------------------
    # Feedback
    # ------------------------------------------------------------------

    @staticmethod
    async def add_feedback(
        session: AsyncSession,
        booking_id: int,
        rating: int,
        comment: Optional[str] = None,
    ) -> None:
        """Record feedback on a booking and create a :class:`Feedback` row."""
        result = await session.execute(
            select(Booking).where(Booking.id == booking_id)
        )
        booking = result.scalar_one_or_none()
        if booking is None:
            raise ValueError(f"Booking id={booking_id} not found")

        booking.feedback_rating = rating
        booking.feedback_comment = comment
        booking.feedback_given = True

        # Persist as a Feedback row
        feedback = Feedback(
            user_id=booking.user_id,
            booking_id=booking_id,
            rating=rating,
            comment=comment,
        )
        session.add(feedback)
        await session.flush()
        logger.info("Feedback booking_id={} rating={}", booking_id, rating)

    # ------------------------------------------------------------------
    # Availability helpers
    # ------------------------------------------------------------------

    @staticmethod
    async def check_double_booking(
        session: AsyncSession,
        booking_date: date,
        booking_time: time,
        duration: int,
        expert_id: Optional[int] = None,
        exclude_booking_id: Optional[int] = None,
    ) -> bool:
        """Return *True* if the proposed slot overlaps an existing booking.

        The check considers all active bookings on *booking_date* and
        determines whether the time window
        ``[booking_time, booking_time + duration minutes)`` conflicts.
        """
        proposed_start = _time_to_minutes(booking_time)
        proposed_end = proposed_start + duration

        # Build the base query for active bookings on that date
        conditions = [
            Booking.booking_date == booking_date,
            Booking.status.in_([
                BookingStatus.pending,
                BookingStatus.confirmed,
                BookingStatus.in_progress,
            ]),
            # Overlap condition: existing start < proposed end
            # AND existing end > proposed start
            # We express this using raw-minute math via a sub-condition.
        ]

        if expert_id is not None:
            conditions.append(Booking.expert_id == expert_id)

        if exclude_booking_id is not None:
            conditions.append(Booking.id != exclude_booking_id)

        stmt = select(Booking).where(*conditions)
        result = await session.execute(stmt)
        existing_bookings = result.scalars().all()

        for eb in existing_bookings:
            eb_start = _time_to_minutes(eb.booking_time)
            eb_end = eb_start + eb.duration
            # Two ranges overlap iff: start_a < end_b AND start_b < end_a
            if proposed_start < eb_end and eb_start < proposed_end:
                return True

        return False

    @staticmethod
    async def get_available_slots(
        session: AsyncSession,
        booking_date: date,
        duration: int,
        expert_id: Optional[int] = None,
    ) -> List[time]:
        """Return a list of available :class:`time` objects for a given date.

        Slots are generated at ``BOOKING_SLOT_DURATION_MINUTES`` intervals
        (default 30 minutes) within the expert's (or global) working hours.
        Slots that would conflict with existing bookings are excluded.

        Returns an empty list if the date is not a working day.
        """
        # Check if the target date is a working day
        if not is_working_day(booking_date):
            return []

        start_min, end_min = _parse_working_hours()

        # If an expert is specified, try to use their schedule
        if expert_id is not None:
            expert_result = await session.execute(
                select(Expert).where(Expert.id == expert_id)
            )
            expert = expert_result.scalar_one_or_none()
            if expert is not None:
                schedule = expert.schedule or {}
                # Determine the weekday key (e.g. "mon", "tue", ...)
                weekday_keys = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
                try:
                    wday_idx = booking_date.weekday()  # 0=Mon
                    day_key = weekday_keys[wday_idx]
                except (IndexError, AttributeError):
                    day_key = None

                if day_key and day_key in schedule:
                    day_schedule = schedule[day_key]
                    if not day_schedule.get("is_available", True):
                        return []
                    day_start = day_schedule.get("start", f"{start_min // 60:02d}:{start_min % 60:02d}")
                    day_end = day_schedule.get("end", f"{end_min // 60:02d}:{end_min % 60:02d}")
                    sp = day_start.split(":")
                    ep = day_end.split(":")
                    start_min = int(sp[0]) * 60 + int(sp[1])
                    end_min = int(ep[0]) * 60 + int(ep[1])

        slot_duration = bot_config.BOOKING_SLOT_DURATION_MINUTES
        # Ensure a booking that starts at the last possible slot can still fit
        last_slot_start = end_min - duration
        if last_slot_start < start_min:
            return []

        # Fetch all active bookings for the date (and expert if specified)
        conditions = [
            Booking.booking_date == booking_date,
            Booking.status.in_([
                BookingStatus.pending,
                BookingStatus.confirmed,
                BookingStatus.in_progress,
            ]),
        ]
        if expert_id is not None:
            conditions.append(Booking.expert_id == expert_id)

        stmt = select(Booking).where(*conditions)
        result = await session.execute(stmt)
        existing_bookings = result.scalars().all()

        # Build a list of occupied intervals
        occupied: list[tuple[int, int]] = []
        for eb in existing_bookings:
            eb_start = _time_to_minutes(eb.booking_time)
            eb_end = eb_start + eb.duration
            occupied.append((eb_start, eb_end))

        available: List[time] = []
        slot = start_min
        while slot <= last_slot_start:
            slot_end = slot + duration
            # Check overlap with any occupied interval
            conflict = False
            for obs_start, obs_end in occupied:
                if slot < obs_end and obs_start < slot_end:
                    conflict = True
                    break
            if not conflict:
                available.append(time(hour=slot // 60, minute=slot % 60))
            slot += slot_duration

        return available

    @staticmethod
    async def get_expert_schedule(
        session: AsyncSession, expert_id: int, target_date: date
    ) -> Optional[dict]:
        """Return the expert's schedule dict for the given day, or *None*.

        The returned dict has the shape::

            {
                "start": "10:00",
                "end": "18:00",
                "is_available": True,
                "expert_name": "...",
            }
        """
        result = await session.execute(
            select(Expert).where(Expert.id == expert_id)
        )
        expert = result.scalar_one_or_none()
        if expert is None or not expert.is_active:
            return None

        schedule = expert.schedule or {}
        weekday_keys = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
        try:
            wday_idx = target_date.weekday()
            day_key = weekday_keys[wday_idx]
        except (IndexError, AttributeError):
            day_key = None

        if day_key and day_key in schedule:
            day_info = dict(schedule[day_key])
        else:
            # Fallback to global hours
            day_info = {
                "start": bot_config.WORKING_HOURS_START,
                "end": bot_config.WORKING_HOURS_END,
                "is_available": True,
            }

        day_info["expert_name"] = expert.name
        day_info["expert_name_ar"] = expert.name_ar or expert.name
        return day_info

    # ------------------------------------------------------------------
    # Reminders
    # ------------------------------------------------------------------

    @staticmethod
    async def get_upcoming_reminders(
        session: AsyncSession, hours_before: int
    ) -> List[Booking]:
        """Return bookings that are approximately *hours_before* hours away.

        Used for both 24-hour and 3-hour reminder batches.  Only confirmed
        bookings in the future are considered.  Already-sent reminders are
        excluded based on the appropriate flag.
        """
        now = datetime.utcnow()
        target_dt = now + timedelta(hours=hours_before)

        # We look for bookings whose datetime falls within a ±30 min window
        # of the target to catch edge cases from periodic polling.
        window_start = target_dt - timedelta(minutes=30)
        window_end = target_dt + timedelta(minutes=30)

        target_date_start = window_start.date()
        target_date_end = window_end.date()

        # Build the conditions
        conditions = [
            Booking.status == BookingStatus.confirmed,
            Booking.booking_date >= target_date_start,
            Booking.booking_date <= target_date_end,
        ]

        # Exclude already-sent based on hours_before value
        if hours_before >= 12:
            conditions.append(Booking.reminder_24h_sent.is_(False))
        else:
            conditions.append(Booking.reminder_3h_sent.is_(False))

        stmt = select(Booking).where(*conditions)
        result = await session.execute(stmt)
        all_candidates = result.scalars().all()

        # Filter by exact datetime window in Python (more precise)
        matched: List[Booking] = []
        for b in all_candidates:
            b_dt = datetime.combine(b.booking_date, b.booking_time)
            if window_start <= b_dt <= window_end:
                matched.append(b)

        return matched

    @staticmethod
    async def mark_reminder_sent(
        session: AsyncSession, booking_id: int, reminder_type: ReminderType
    ) -> None:
        """Set the appropriate reminder flag on a booking."""
        values: dict = {}
        if reminder_type == ReminderType.hours_24:
            values["reminder_24h_sent"] = True
        elif reminder_type == ReminderType.hours_3:
            values["reminder_3h_sent"] = True

        if values:
            await session.execute(
                update(Booking)
                .where(Booking.id == booking_id)
                .values(**values)
            )
            await session.flush()

    @staticmethod
    async def mark_email_reminder_sent(
        session: AsyncSession, booking_id: int
    ) -> None:
        """Set the ``email_reminder_sent`` flag on a booking."""
        await session.execute(
            update(Booking)
            .where(Booking.id == booking_id)
            .values(email_reminder_sent=True)
        )
        await session.flush()

    @staticmethod
    async def log_reminder(
        session: AsyncSession,
        booking_id: int,
        reminder_type: ReminderType,
        channel: ReminderChannel,
        status: ReminderStatus,
        error_message: Optional[str] = None,
    ) -> None:
        """Create a :class:`ReminderLog` entry."""
        log = ReminderLog(
            booking_id=booking_id,
            reminder_type=reminder_type,
            channel=channel,
            status=status,
            error_message=error_message,
        )
        session.add(log)
        await session.flush()

    # ------------------------------------------------------------------
    # Statistics
    # ------------------------------------------------------------------

    @staticmethod
    async def get_statistics(session: AsyncSession) -> dict:
        """Return aggregate booking/statistics for the admin dashboard.

        Keys: ``total_bookings``, ``today_bookings``, ``month_revenue``,
        ``avg_rating``, ``total_cancellations``, ``upcoming_bookings``,
        ``popular_services``.
        """
        today = date.today()
        month_start = today.replace(day=1)

        # Total bookings
        r = await session.execute(select(func.count(Booking.id)))
        total_bookings = r.scalar_one()

        # Today's bookings
        r = await session.execute(
            select(func.count(Booking.id)).where(Booking.booking_date == today)
        )
        today_bookings = r.scalar_one()

        # Month revenue (sum of price for non-cancelled bookings this month)
        r = await session.execute(
            select(func.coalesce(func.sum(Booking.price), 0)).where(
                Booking.booking_date >= month_start,
                Booking.status != BookingStatus.cancelled,
            )
        )
        month_revenue = float(r.scalar_one())

        # Average rating
        r = await session.execute(
            select(func.coalesce(func.avg(Booking.feedback_rating), 0)).where(
                Booking.feedback_rating.isnot(None),
            )
        )
        avg_rating = round(float(r.scalar_one()), 1)

        # Total cancellations
        r = await session.execute(
            select(func.count(Booking.id)).where(
                Booking.status == BookingStatus.cancelled,
            )
        )
        total_cancellations = r.scalar_one()

        # Upcoming bookings (future confirmed/pending)
        r = await session.execute(
            select(func.count(Booking.id)).where(
                Booking.booking_date >= today,
                Booking.status.in_([
                    BookingStatus.pending,
                    BookingStatus.confirmed,
                ]),
            )
        )
        upcoming_bookings = r.scalar_one()

        # Popular services (top 5 by booking count)
        r = await session.execute(
            select(
                Booking.service_id,
                func.count(Booking.id).label("cnt"),
            )
            .where(
                Booking.status != BookingStatus.cancelled,
            )
            .group_by(Booking.service_id)
            .order_by(func.count(Booking.id).desc())
            .limit(5)
        )
        service_counts = r.all()

        # Resolve service names
        popular_services: List[Dict] = []
        for svc_id, cnt in service_counts:
            svc_r = await session.execute(
                select(Service).where(Service.id == svc_id)
            )
            svc = svc_r.scalar_one_or_none()
            if svc:
                popular_services.append({
                    "name": svc.name_en,
                    "name_ar": svc.name_ar or svc.name_en,
                    "count": cnt,
                })

        return {
            "total_bookings": total_bookings,
            "today_bookings": today_bookings,
            "month_revenue": month_revenue,
            "avg_rating": avg_rating,
            "total_cancellations": total_cancellations,
            "upcoming_bookings": upcoming_bookings,
            "popular_services": popular_services,
        }

    @staticmethod
    async def get_detailed_statistics(session: AsyncSession, period: str = "all") -> dict:
        """Get detailed booking statistics for analytics.

        Args:
            session: Async database session.
            period: "week", "month", or "all" — controls the date filter.

        Returns:
            dict with keys:
                total_bookings, daily_bookings, weekly_bookings, monthly_bookings,
                new_customers, cancellation_rate, most_booked_services (list),
                total_revenue, avg_rating, couple_bookings_count,
                daily_breakdown (list of {date, count})
        """
        today = date.today()

        # Determine date boundaries based on period
        if period == "week":
            date_from = today - timedelta(days=7)
        elif period == "month":
            date_from = today - timedelta(days=30)
        else:
            date_from = None  # all time

        # --- Total bookings ---
        total_stmt = select(func.count(Booking.id))
        if date_from:
            total_stmt = total_stmt.where(Booking.booking_date >= date_from)
        r = await session.execute(total_stmt)
        total_bookings = r.scalar_one()

        # --- Daily bookings (last 7 days regardless of period) ---
        week_ago = today - timedelta(days=6)
        r = await session.execute(
            select(func.count(Booking.id)).where(
                Booking.booking_date >= week_ago,
            )
        )
        daily_bookings = r.scalar_one()

        # --- Weekly bookings (last 4 weeks) ---
        four_weeks_ago = today - timedelta(days=27)
        r = await session.execute(
            select(func.count(Booking.id)).where(
                Booking.booking_date >= four_weeks_ago,
            )
        )
        weekly_bookings = r.scalar_one()

        # --- Monthly bookings (current calendar month) ---
        month_start = today.replace(day=1)
        r = await session.execute(
            select(func.count(Booking.id)).where(
                Booking.booking_date >= month_start,
            )
        )
        monthly_bookings = r.scalar_one()

        # --- New customers ---
        new_cust_stmt = (
            select(func.count(func.distinct(Booking.user_id)))
            .select_from(Booking)
        )
        if date_from:
            new_cust_stmt = new_cust_stmt.where(Booking.booking_date >= date_from)
        r = await session.execute(new_cust_stmt)
        new_customers = r.scalar_one()

        # --- Cancellation rate ---
        total_period = total_bookings or 1  # avoid division by zero
        cancel_stmt = select(func.count(Booking.id)).where(
            Booking.status == BookingStatus.cancelled,
        )
        if date_from:
            cancel_stmt = cancel_stmt.where(Booking.booking_date >= date_from)
        r = await session.execute(cancel_stmt)
        cancellations = r.scalar_one()
        cancellation_rate = round(cancellations / total_period * 100, 1)

        # --- Most booked services (top 10) ---
        svc_stmt = (
            select(
                Booking.service_id,
                func.count(Booking.id).label("cnt"),
            )
            .where(Booking.status != BookingStatus.cancelled)
        )
        if date_from:
            svc_stmt = svc_stmt.where(Booking.booking_date >= date_from)
        svc_stmt = svc_stmt.group_by(Booking.service_id).order_by(
            func.count(Booking.id).desc()
        ).limit(10)
        r = await session.execute(svc_stmt)
        svc_counts = r.all()

        most_booked_services: List[Dict] = []
        for svc_id, cnt in svc_counts:
            svc_r = await session.execute(
                select(Service).where(Service.id == svc_id)
            )
            svc = svc_r.scalar_one_or_none()
            if svc:
                most_booked_services.append({
                    "service_id": svc_id,
                    "name_en": svc.name_en,
                    "name_ar": svc.name_ar or svc.name_en,
                    "count": cnt,
                })

        # --- Total revenue ---
        rev_stmt = select(func.coalesce(func.sum(Booking.price), 0)).where(
            Booking.status != BookingStatus.cancelled,
        )
        if date_from:
            rev_stmt = rev_stmt.where(Booking.booking_date >= date_from)
        r = await session.execute(rev_stmt)
        total_revenue = float(r.scalar_one())

        # --- Average rating ---
        r = await session.execute(
            select(func.coalesce(func.avg(Booking.feedback_rating), 0)).where(
                Booking.feedback_rating.isnot(None),
            )
        )
        avg_rating = round(float(r.scalar_one()), 1)

        # --- Couple bookings count ---
        couple_stmt = select(func.count(Booking.id)).where(
            Booking.is_couple.is_(True),
            Booking.status != BookingStatus.cancelled,
        )
        if date_from:
            couple_stmt = couple_stmt.where(Booking.booking_date >= date_from)
        r = await session.execute(couple_stmt)
        couple_bookings_count = r.scalar_one()

        # --- Daily breakdown (last 14 days) ---
        breakdown_from = today - timedelta(days=13)
        r = await session.execute(
            select(
                Booking.booking_date,
                func.count(Booking.id).label("cnt"),
            )
            .where(Booking.booking_date >= breakdown_from)
            .group_by(Booking.booking_date)
            .order_by(Booking.booking_date)
        )
        rows = r.all()
        daily_breakdown: List[Dict] = []
        for row_date, cnt in rows:
            daily_breakdown.append({
                "date": row_date.isoformat(),
                "count": cnt,
            })

        return {
            "total_bookings": total_bookings,
            "daily_bookings": daily_bookings,
            "weekly_bookings": weekly_bookings,
            "monthly_bookings": monthly_bookings,
            "new_customers": new_customers,
            "cancellation_rate": cancellation_rate,
            "most_booked_services": most_booked_services,
            "total_revenue": total_revenue,
            "avg_rating": avg_rating,
            "couple_bookings_count": couple_bookings_count,
            "daily_breakdown": daily_breakdown,
        }