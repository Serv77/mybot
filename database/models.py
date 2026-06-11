"""
SQLAlchemy 2.0 ORM models for RUS ELITE SPA Telegram Bot.

All models use the modern ``Mapped`` annotation style introduced in
SQLAlchemy 2.0.  The declarative base is imported from
:mod:`database.db_setup` so that a single ``Base.metadata`` is shared.
"""

from __future__ import annotations

import enum
from datetime import datetime, date, time
from typing import Any, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Time,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.db_setup import Base


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class BookingStatus(str, enum.Enum):
    pending = "pending"
    confirmed = "confirmed"
    in_progress = "in_progress"
    completed = "completed"
    cancelled = "cancelled"
    no_show = "no_show"


class ReminderType(str, enum.Enum):
    hours_24 = "24h"
    hours_3 = "3h"


class ReminderChannel(str, enum.Enum):
    telegram = "telegram"
    email = "email"


class ReminderStatus(str, enum.Enum):
    sent = "sent"
    failed = "failed"


class BroadcastStatus(str, enum.Enum):
    pending = "pending"
    sending = "sending"
    completed = "completed"
    failed = "failed"


# ---------------------------------------------------------------------------
# Helper — default datetime factory
# ---------------------------------------------------------------------------

def _utcnow() -> datetime:
    return datetime.utcnow()


# ===================================================================
# 1. User
# ===================================================================

class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_id: Mapped[int] = mapped_column(
        Integer, unique=True, index=True, nullable=False
    )
    username: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    full_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    language: Mapped[str] = mapped_column(String(5), default="en", nullable=False)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    onboarded: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Notification preferences
    notify_reminders: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_promos: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_email: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Referral
    referral_code: Mapped[Optional[str]] = mapped_column(String(16), unique=True, nullable=True, index=True)
    referred_by_code: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    total_visits: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_spent: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    # Timestamps
    member_since: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, nullable=False
    )
    last_active: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, onupdate=_utcnow, nullable=False
    )

    # -- Relationships ---------------------------------------------------
    bookings: Mapped[list[Booking]] = relationship(
        "Booking", back_populates="user", lazy="selectin", order_by="Booking.booking_date.desc()"
    )
    feedbacks: Mapped[list[Feedback]] = relationship(
        "Feedback", back_populates="user", lazy="selectin"
    )
    referrals_made: Mapped[list["Referral"]] = relationship(
        "Referral", foreign_keys="Referral.referrer_id", back_populates="referrer"
    )
    referred_by: Mapped[Optional["Referral"]] = relationship(
        "Referral", foreign_keys="Referral.referred_id", back_populates="referred"
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<User id={self.id} telegram_id={self.telegram_id} name={self.full_name!r}>"


# ===================================================================
# 2. Service
# ===================================================================

class Service(Base):
    __tablename__ = "services"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    service_key: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=False, index=True
    )
    category: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    name_en: Mapped[str] = mapped_column(String(255), nullable=False)
    name_ar: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    description_en: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    description_ar: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # JSON fields
    prices: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    couple_prices: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    duration_options: Mapped[list[str]] = mapped_column(
        JSON, default=list, nullable=False
    )

    includes_tax: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_popular: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, onupdate=_utcnow, nullable=False
    )

    # -- Relationships ---------------------------------------------------
    bookings: Mapped[list[Booking]] = relationship(
        "Booking", back_populates="service", lazy="selectin"
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Service id={self.id} key={self.service_key!r} name={self.name_en!r}>"


# ===================================================================
# 3. Expert (therapist)
# ===================================================================

class Expert(Base):
    __tablename__ = "experts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    name_ar: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    country: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    specialty: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    photo_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    rating: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_reviews: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Weekly schedule stored as JSON:
    # {"mon": {"start": "10:00", "end": "18:00", "is_available": true}, ...}
    schedule: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    # -- Relationships ---------------------------------------------------
    bookings: Mapped[list[Booking]] = relationship(
        "Booking", back_populates="expert", lazy="selectin"
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Expert id={self.id} name={self.name!r}>"


# ===================================================================
# 4. Booking
# ===================================================================

class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (
        Index("ix_bookings_date_status", "booking_date", "status"),
        Index("ix_bookings_user_date", "user_id", "booking_date"),
        Index("ix_bookings_date_time", "booking_date", "booking_time"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    booking_ref: Mapped[str] = mapped_column(
        String(8), unique=True, nullable=False, index=True
    )

    # Foreign keys
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    service_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("services.id", ondelete="RESTRICT"), nullable=False
    )
    expert_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("experts.id", ondelete="SET NULL"), nullable=True
    )

    # Scheduling
    booking_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    booking_time: Mapped[time] = mapped_column(Time, nullable=False)
    duration: Mapped[int] = mapped_column(Integer, nullable=False)  # minutes

    # Couple
    is_couple: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Pricing
    price: Mapped[float] = mapped_column(Float, nullable=False)
    includes_tax: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Status
    status: Mapped[BookingStatus] = mapped_column(
        Enum(BookingStatus, name="booking_status_enum"),
        default=BookingStatus.pending,
        nullable=False,
    )

    # Notes
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    admin_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Feedback (denormalised for convenience)
    feedback_rating: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    feedback_comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    feedback_given: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Reminder tracking
    reminder_24h_sent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reminder_3h_sent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    email_reminder_sent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    feedback_requested: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, onupdate=_utcnow, nullable=False
    )

    # -- Relationships ---------------------------------------------------
    user: Mapped[User] = relationship("User", back_populates="bookings")
    service: Mapped[Service] = relationship("Service", back_populates="bookings")
    expert: Mapped[Optional[Expert]] = relationship("Expert", back_populates="bookings")

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<Booking id={self.id} ref={self.booking_ref!r} "
            f"date={self.booking_date} time={self.booking_time} status={self.status.value}>"
        )


# ===================================================================
# 5. Feedback
# ===================================================================

class Feedback(Base):
    __tablename__ = "feedbacks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    booking_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("bookings.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )

    rating: Mapped[int] = mapped_column(Integer, nullable=False)  # 1–5
    comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, nullable=False
    )

    # -- Relationships ---------------------------------------------------
    user: Mapped[User] = relationship("User", back_populates="feedbacks")

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Feedback id={self.id} user_id={self.user_id} rating={self.rating}>"


# ===================================================================
# 6. Referral
# ===================================================================

class Referral(Base):
    __tablename__ = "referrals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    referrer_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    referred_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    referral_code: Mapped[str] = mapped_column(
        String(16), unique=True, nullable=False, index=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    discount_used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    discount_percent: Mapped[int] = mapped_column(Integer, default=15, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)
    used_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Relationships
    referrer: Mapped[User] = relationship("User", foreign_keys=[referrer_id], back_populates="referrals_made")
    referred: Mapped[User] = relationship("User", foreign_keys=[referred_id], back_populates="referred_by")

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<Referral id={self.id} referrer_id={self.referrer_id} "
            f"referred_id={self.referred_id} code={self.referral_code!r}>"
        )


# ===================================================================
# 7. FAQ
# ===================================================================

class FAQ(Base):
    __tablename__ = "faqs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    question_en: Mapped[str] = mapped_column(Text, nullable=False)
    question_ar: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    answer_en: Mapped[str] = mapped_column(Text, nullable=False)
    answer_ar: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, nullable=False
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<FAQ id={self.id} q={self.question_en[:50]!r}...>"


# ===================================================================
# 8. CenterInfo
# ===================================================================

class CenterInfo(Base):
    __tablename__ = "center_info"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    key: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=False, index=True
    )
    value_en: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    value_ar: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, onupdate=_utcnow, nullable=False
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<CenterInfo key={self.key!r}>"


# ===================================================================
# 9. AdminSettings
# ===================================================================

class AdminSettings(Base):
    __tablename__ = "admin_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    key: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=False, index=True
    )
    value: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)

    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, onupdate=_utcnow, nullable=False
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<AdminSettings key={self.key!r}>"


# ===================================================================
# 10. ReminderLog
# ===================================================================

class ReminderLog(Base):
    __tablename__ = "reminder_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    booking_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("bookings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    reminder_type: Mapped[ReminderType] = mapped_column(
        Enum(ReminderType, name="reminder_type_enum"), nullable=False
    )
    channel: Mapped[ReminderChannel] = mapped_column(
        Enum(ReminderChannel, name="reminder_channel_enum"), nullable=False
    )
    status: Mapped[ReminderStatus] = mapped_column(
        Enum(ReminderStatus, name="reminder_status_enum"),
        default=ReminderStatus.sent,
        nullable=False,
    )
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    sent_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, nullable=False
    )

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<ReminderLog id={self.id} booking_id={self.booking_id} "
            f"type={self.reminder_type.value} ch={self.channel.value} "
            f"status={self.status.value}>"
        )


# ===================================================================
# 11. BroadcastMessage
# ===================================================================

class BroadcastMessage(Base):
    __tablename__ = "broadcast_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    admin_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    message_text: Mapped[str] = mapped_column(Text, nullable=False)
    target_lang: Mapped[Optional[str]] = mapped_column(String(5), nullable=True)

    total_sent: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_failed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    status: Mapped[BroadcastStatus] = mapped_column(
        Enum(BroadcastStatus, name="broadcast_status_enum"),
        default=BroadcastStatus.pending,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, nullable=False
    )
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<BroadcastMessage id={self.id} status={self.status.value} "
            f"sent={self.total_sent} failed={self.total_failed}>"
        )


# ===================================================================
# 12. AuditLog
# ===================================================================

class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    admin_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    target_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    target_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    details: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, nullable=False
    )

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<AuditLog id={self.id} admin_id={self.admin_id} "
            f"action={self.action!r} target={self.target_type}:{self.target_id}>"
        )


# ===================================================================
# 13. EmailTemplate
# ===================================================================

class EmailTemplate(Base):
    __tablename__ = "email_templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    template_key: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    subject_en: Mapped[str] = mapped_column(String(255), nullable=False)
    subject_ar: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    body_html: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(String(5), default="en", nullable=False)
    category: Mapped[str] = mapped_column(String(50), default="general", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, onupdate=_utcnow, nullable=False)

    def __repr__(self):
        return f"<EmailTemplate key={self.template_key!r} lang={self.language!r}>"


# ===================================================================
# 14. WorkingHours
# ===================================================================

class WorkingHours(Base):
    __tablename__ = "working_hours"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False)  # 0=Monday, 6=Sunday
    is_working: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    start_time: Mapped[str] = mapped_column(String(5), default="10:00", nullable=False)
    end_time: Mapped[str] = mapped_column(String(5), default="00:00", nullable=False)
    is_exception: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    exception_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    exception_reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, onupdate=_utcnow, nullable=False)

    __table_args__ = (
        Index("ix_working_hours_day", "day_of_week", "is_exception"),
    )

    def __repr__(self):
        return f"<WorkingHours day={self.day_of_week} start={self.start_time} end={self.end_time}>"