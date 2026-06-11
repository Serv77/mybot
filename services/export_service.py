"""
Export service for RUS ELITE SPA Telegram Bot.

Generates CSV files for users, appointments, and analytics reports.
Files are saved to ``/tmp/`` with timestamped filenames.
"""

from __future__ import annotations

import csv
import os
from datetime import date, datetime
from pathlib import Path
from typing import Optional

from loguru import logger
from sqlalchemy import func, select

from database.db_setup import get_session
from database.models import Booking, BookingStatus, Service, User


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _timestamped_filename(prefix: str) -> str:
    """Return a path like ``/tmp/{prefix}_20250615_143022.csv``."""
    ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    return f"/tmp/{prefix}_{ts}.csv"


# ---------------------------------------------------------------------------
# ExportService
# ---------------------------------------------------------------------------

class ExportService:
    """Generates CSV exports for admin download."""

    @staticmethod
    async def export_users_csv(
        filepath: Optional[str] = None,
    ) -> str:
        """Export all users to a CSV file.

        Columns: ID, Telegram ID, Name, Phone, Email, Language,
        Visits, Spent, Member Since, Active.

        Returns the file path of the created CSV.
        """
        out = filepath or _timestamped_filename("users")

        async with get_session() as session:
            result = await session.execute(
                select(User).order_by(User.id)
            )
            users = result.scalars().all()

            with open(out, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f)
                writer.writerow([
                    "ID",
                    "Telegram ID",
                    "Name",
                    "Phone",
                    "Email",
                    "Language",
                    "Visits",
                    "Spent (AED)",
                    "Member Since",
                    "Active",
                ])
                for u in users:
                    writer.writerow([
                        u.id,
                        u.telegram_id,
                        u.full_name or "",
                        u.phone or "",
                        u.email or "",
                        u.language,
                        u.total_visits,
                        f"{u.total_spent:.2f}",
                        u.member_since.strftime("%Y-%m-%d %H:%M") if u.member_since else "",
                        "Yes" if u.is_active else "No",
                    ])

        logger.info("Users CSV exported to {} ({} rows)", out, len(users))
        return out

    @staticmethod
    async def export_appointments_csv(
        filepath: Optional[str] = None,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
    ) -> str:
        """Export bookings to a CSV file.

        Columns: Ref, User, Service, Expert, Date, Time, Duration,
        Price, Status, Created.

        Returns the file path of the created CSV.
        """
        out = filepath or _timestamped_filename("appointments")

        async with get_session() as session:
            stmt = (
                select(Booking, User, Service)
                .join(User, Booking.user_id == User.id)
                .join(Service, Booking.service_id == Service.id)
                .order_by(Booking.booking_date.desc(), Booking.booking_time.desc())
            )
            if date_from is not None:
                stmt = stmt.where(Booking.booking_date >= date_from)
            if date_to is not None:
                stmt = stmt.where(Booking.booking_date <= date_to)

            result = await session.execute(stmt)
            rows = result.all()

            with open(out, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f)
                writer.writerow([
                    "Ref",
                    "User",
                    "Service",
                    "Expert",
                    "Date",
                    "Time",
                    "Duration (min)",
                    "Price (AED)",
                    "Status",
                    "Created",
                ])
                for booking, user, service in rows:
                    expert_name = ""
                    if booking.expert:
                        expert_name = booking.expert.name

                    writer.writerow([
                        booking.booking_ref,
                        user.full_name or "",
                        service.name_en or "",
                        expert_name,
                        booking.booking_date.isoformat() if booking.booking_date else "",
                        booking.booking_time.strftime("%H:%M") if booking.booking_time else "",
                        booking.duration,
                        f"{booking.price:.2f}",
                        booking.status.value if booking.status else "",
                        booking.created_at.strftime("%Y-%m-%d %H:%M") if booking.created_at else "",
                    ])

            count = len(rows)
            logger.info("Appointments CSV exported to {} ({} rows)", out, count)
        return out

    @staticmethod
    async def export_report_csv(
        filepath: Optional[str] = None,
    ) -> str:
        """Export an analytics report to a CSV file.

        Columns: Metric, Value.

        Returns the file path of the created CSV.
        """
        out = filepath or _timestamped_filename("report")

        async with get_session() as session:
            today = date.today()
            month_start = today.replace(day=1)

            # ── Compute all metrics ────────────────────────────────────

            # Total users
            r = await session.execute(select(func.count(User.id)))
            total_users = r.scalar_one()

            # Active users
            r = await session.execute(
                select(func.count(User.id)).where(User.is_active.is_(True))
            )
            active_users = r.scalar_one()

            # New users this month
            r = await session.execute(
                select(func.count(User.id)).where(User.member_since >= month_start)
            )
            new_users_month = r.scalar_one()

            # Total bookings
            r = await session.execute(select(func.count(Booking.id)))
            total_bookings = r.scalar_one()

            # Today's bookings
            r = await session.execute(
                select(func.count(Booking.id)).where(Booking.booking_date == today)
            )
            today_bookings = r.scalar_one()

            # Completed bookings
            r = await session.execute(
                select(func.count(Booking.id)).where(
                    Booking.status == BookingStatus.completed
                )
            )
            completed_bookings = r.scalar_one()

            # Cancelled bookings
            r = await session.execute(
                select(func.count(Booking.id)).where(
                    Booking.status == BookingStatus.cancelled
                )
            )
            cancelled_bookings = r.scalar_one()

            # Upcoming bookings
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

            # Month revenue
            r = await session.execute(
                select(func.coalesce(func.sum(Booking.price), 0)).where(
                    Booking.booking_date >= month_start,
                    Booking.status != BookingStatus.cancelled,
                )
            )
            month_revenue = float(r.scalar_one())

            # Total revenue
            r = await session.execute(
                select(func.coalesce(func.sum(Booking.price), 0)).where(
                    Booking.status != BookingStatus.cancelled,
                )
            )
            total_revenue = float(r.scalar_one())

            # Average rating
            r = await session.execute(
                select(func.coalesce(func.avg(Booking.feedback_rating), 0)).where(
                    Booking.feedback_rating.isnot(None),
                )
            )
            avg_rating = round(float(r.scalar_one()), 2)

            # Active Referrals (placeholder)
            active_referrals = 0

            # Couple bookings
            r = await session.execute(
                select(func.count(Booking.id)).where(Booking.is_couple.is_(True))
            )
            couple_bookings = r.scalar_one()

            # ── Write CSV ──────────────────────────────────────────────

            metrics = [
                ("Total Users", total_users),
                ("Active Users", active_users),
                ("New Users This Month", new_users_month),
                ("Total Bookings", total_bookings),
                ("Today's Bookings", today_bookings),
                ("Completed Bookings", completed_bookings),
                ("Cancelled Bookings", cancelled_bookings),
                ("Upcoming Bookings", upcoming_bookings),
                ("Couple Bookings", couple_bookings),
                ("Total Revenue (AED)", f"{total_revenue:,.2f}"),
                ("Month Revenue (AED)", f"{month_revenue:,.2f}"),
                ("Average Rating", avg_rating),
                ("Active Referrals", active_referrals),
                ("Cancellation Rate (%)", _pct(cancelled_bookings, total_bookings)),
                ("Completion Rate (%)", _pct(completed_bookings, total_bookings)),
                ("Report Generated", datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")),
            ]

            with open(out, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f)
                writer.writerow(["Metric", "Value"])
                for metric, value in metrics:
                    writer.writerow([metric, value])

            logger.info("Report CSV exported to {}", out)

        return out


# ---------------------------------------------------------------------------
# Module-level helper
# ---------------------------------------------------------------------------

def _pct(numerator: int, denominator: int) -> str:
    """Calculate a percentage, returning ``"0.0"`` if denominator is zero."""
    if denominator == 0:
        return "0.0"
    return f"{(numerator / denominator) * 100:.1f}"