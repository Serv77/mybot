"""
Admin handlers for RUS ELITE SPA Telegram Bot.

Complete rewrite covering ALL callback patterns produced by
:mod:`keyboards.admin_kb`.  Uses aiogram 3.x Router pattern with
callback-data prefix routing and FSM states for multi-step flows.

The admin panel always displays in English by default, with an
optional language-switch to Arabic.

Handler registration order matters:  more-specific ``startswith``
patterns (e.g. ``admin:bk_status:``) MUST be registered BEFORE the
broader ``admin:bk:`` pattern so that aiogram matches them first.
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime, time as dt_time, timedelta

from aiogram import Router, F
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    Message,
    CallbackQuery,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from loguru import logger
from sqlalchemy import select, update, delete, func, or_

from config import bot_config
from localization import get_templates
from localization.constants import States, CallbackPatterns, Weekdays, BookingStatus as BKConst
from database.db_setup import get_session
from database.models import (
    User,
    Booking,
    Service,
    Expert,
    FAQ,
    CenterInfo,
    AdminSettings,
    AuditLog,
    EmailTemplate,
    WorkingHours,
    BookingStatus,
)
from services.user_service import UserService
from services.booking_service import BookingService
from services.export_service import ExportService
from keyboards.admin_kb import AdminKeyboards
from utils.helpers import format_price, format_date, format_time
from security.validators import validate_pin

# ===================================================================
# Router & keyboard builder
# ===================================================================

router = Router()
admin_kb = AdminKeyboards("en")

# ===================================================================
# Helpers
# ===================================================================


def is_admin(telegram_id: int) -> bool:
    """Return *True* if *telegram_id* is in the configured admin list."""
    return telegram_id in bot_config.ADMIN_IDS


async def get_admin_pin() -> str:
    """Fetch the current admin PIN from DB, falling back to config."""
    async with get_session() as session:
        result = await session.execute(
            select(AdminSettings).where(AdminSettings.key == "admin_pin")
        )
        setting = result.scalar_one_or_none()
        if setting and setting.value is not None:
            return str(setting.value)
        return bot_config.DEFAULT_ADMIN_PIN


async def set_admin_pin(new_pin: str) -> None:
    """Persist a new admin PIN to the database."""
    async with get_session() as session:
        result = await session.execute(
            select(AdminSettings).where(AdminSettings.key == "admin_pin")
        )
        setting = result.scalar_one_or_none()
        if setting:
            setting.value = new_pin
        else:
            session.add(AdminSettings(key="admin_pin", value=new_pin))
        await session.commit()


async def log_admin_action(
    admin_id: int,
    action: str,
    target_type: str | None = None,
    target_id: str | None = None,
    details: str | None = None,
) -> None:
    """Write an entry to the audit log."""
    try:
        async with get_session() as session:
            session.add(
                AuditLog(
                    admin_id=admin_id,
                    action=action,
                    target_type=target_type,
                    target_id=target_id,
                    details=details,
                )
            )
            await session.commit()
    except Exception as exc:
        logger.error("Failed to log admin action: {}", exc)


def _status_icon(status: str) -> str:
    icons = {
        "pending": "⏳", "confirmed": "✅", "in_progress": "🔄",
        "completed": "✔️", "cancelled": "❌", "no_show": "👻",
    }
    return icons.get(status, "❓")


def _status_label(status: str) -> str:
    icon = _status_icon(status)
    label = status.replace("_", " ").title()
    return f"{icon} {label}"


def _back_to_panel() -> InlineKeyboardMarkup:
    """Single Back-to-Panel button."""
    return admin_kb.back_to_panel()


def _user_detail_text(user: User) -> str:
    """Build the user-detail message body."""
    joined = user.member_since.strftime("%Y-%m-%d %H:%M") if user.member_since else "N/A"
    active = "&#10003; Active" if user.is_active else "&#128683; Inactive"
    lang = "English" if user.language == "en" else "Arabic"
    return (
        "&#128100; User Details\n\n"
        f"&#11045; Name: {user.full_name or 'N/A'}\n"
        f"&#11045; Telegram ID: <code>{user.telegram_id}</code>\n"
        f"&#11045; Username: @{user.username or 'N/A'}\n"
        f"&#11045; Phone: {user.phone or 'N/A'}\n"
        f"&#11045; Email: {user.email or 'N/A'}\n"
        f"&#11045; Language: {lang}\n"
        f"&#11045; Visits: {user.total_visits}\n"
        f"&#11045; Referral Code: {user.referral_code or 'N/A'}\n"
        f"&#11045; Total Spent: {format_price(user.total_spent)}\n"
        f"&#11045; Member Since: {joined}\n"
        f"&#11045; Status: {active}"
    )


# ===================================================================
# 1. /admin command  →  PIN entry
# ===================================================================


@router.message(Command("admin"))
async def cmd_admin(message: Message, state: FSMContext) -> None:
    """Initiate admin access by asking for the PIN."""
    if not is_admin(message.from_user.id):
        return
    await state.set_state(States.ADMIN_PIN)
    await message.answer(
        "&#128274; Admin Access\n\n"
        "Please enter your 4-digit admin PIN:",
        parse_mode="HTML",
    )


@router.message(StateFilter(States.ADMIN_PIN), F.text)
async def process_admin_pin(message: Message, state: FSMContext) -> None:
    """Verify PIN and show the admin panel on success."""
    if not is_admin(message.from_user.id):
        return

    entered = message.text.strip()

    if not validate_pin(entered):
        await message.answer(
            "&#10060; Invalid PIN\n\n"
            "PIN must be exactly 4 digits. Please try again.",
            parse_mode="HTML",
        )
        return

    stored = await get_admin_pin()
    if entered != stored:
        await message.answer(
            "&#10060; Incorrect PIN\n\n"
            "The PIN you entered is incorrect. Please try again.",
            parse_mode="HTML",
        )
        return

    await state.clear()
    await log_admin_action(admin_id=message.from_user.id, action="admin_login")
    await message.answer(
        f"&#128295; <b>{bot_config.BOT_NAME} — Admin Panel</b>\n\n"
        "Welcome to the administration panel.\n"
        "Select an option below to manage the bot.",
        parse_mode="HTML",
        reply_markup=admin_kb.admin_panel(),
    )


# ===================================================================
# 2. Navigation — admin:panel
# ===================================================================


@router.callback_query(F.data == "admin:panel")
async def admin_panel(callback: CallbackQuery) -> None:
    """Show (or refresh) the top-level admin panel."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()
    await callback.message.edit_text(
        f"&#128295; <b>{bot_config.BOT_NAME} — Admin Panel</b>\n\n"
        "Select an option below to manage the bot.",
        parse_mode="HTML",
        reply_markup=admin_kb.admin_panel(),
    )


# ===================================================================
# 3. Statistics — admin:stats / admin:stats:week / month / all
# ===================================================================


@router.callback_query(F.data == "admin:stats")
async def admin_stats(callback: CallbackQuery) -> None:
    """Display quick-glance statistics."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()

    today = date.today()
    month_start = today.replace(day=1)

    async with get_session() as session:
        stats = await BookingService.get_statistics(session)
        user_stats = await UserService.get_user_stats(session)

        # Additional quick metrics
        r = await session.execute(
            select(func.count(Booking.id)).where(Booking.status == BookingStatus.cancelled)
        )
        cancelled = r.scalar_one()

        r = await session.execute(
            select(func.count(Booking.id)).where(Booking.status == BookingStatus.completed)
        )
        completed = r.scalar_one()

        total_bk = stats.get("total_bookings", 0)
        cancel_rate = (cancelled / total_bk * 100) if total_bk else 0

    popular = stats.get("popular_services", [])

    text = (
        "&#128202; <b>Bot Statistics</b>\n\n"
        f"&#128101; Total Users: {user_stats['total']}\n"
        f"&#128200; Active This Week: {user_stats['active_this_week']}\n"
        f"&#128197; New This Month: {user_stats['new_this_month']}\n"
        f"&#128203; Total Bookings: {total_bk}\n"
        f"&#128197; Today's Bookings: {stats['today_bookings']}\n"
        f"&#128640; Upcoming Bookings: {stats['upcoming_bookings']}\n"
        f"&#128176; Month Revenue: {format_price(stats['month_revenue'])}\n"
        f"&#11088; Avg Rating: {stats['avg_rating']}\n"
        f"&#10060; Cancellations: {cancelled} ({cancel_rate:.1f}%)\n"
        f"&#9989; Completed: {completed}"
    )

    if popular:
        text += "\n\n&#128293; Popular Services:"
        for idx, svc in enumerate(popular, 1):
            text += f"\n  {idx}. {svc['name']} — {svc['count']} bookings"

    text += "\n\nSelect a time range for detailed analytics:"
    await callback.message.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=admin_kb.analytics_menu(),
    )


async def _build_analytics_text(label: str, date_from: date | None, date_to: date | None) -> str:
    """Build a detailed analytics message for the given date range."""
    today = date.today()

    async with get_session() as session:
        # --- Base query ---
        base = select(Booking)
        if date_from is not None:
            base = base.where(Booking.booking_date >= date_from)
        if date_to is not None:
            base = base.where(Booking.booking_date <= date_to)

        # Total bookings in range
        r = await session.execute(
            select(func.count()).select_from(base.subquery())
        )
        total_bk = r.scalar_one()

        # By status
        statuses = {}
        for st in BookingStatus:
            r = await session.execute(
                select(func.count(Booking.id)).where(
                    Booking.status == st,
                    *([] if date_from is None else [Booking.booking_date >= date_from]),
                    *([] if date_to is None else [Booking.booking_date <= date_to]),
                )
            )
            statuses[st.value] = r.scalar_one()

        # Revenue
        revenue_q = select(func.coalesce(func.sum(Booking.price), 0)).where(
            Booking.status != BookingStatus.cancelled,
            *([] if date_from is None else [Booking.booking_date >= date_from]),
            *([] if date_to is None else [Booking.booking_date <= date_to]),
        )
        r = await session.execute(revenue_q)
        revenue = float(r.scalar_one())

        # New customers
        new_cust_q = select(func.count(User.id)).where(
            User.member_since >= (date_from or date.min),
            *([] if date_to is None else [User.member_since <= date_to]),
        )
        r = await session.execute(new_cust_q)
        new_customers = r.scalar_one()

        # Most booked services
        svc_q = (
            select(Service.name_en, func.count(Booking.id).label("cnt"))
            .join(Booking, Booking.service_id == Service.id)
            .where(
                *([] if date_from is None else [Booking.booking_date >= date_from]),
                *([] if date_to is None else [Booking.booking_date <= date_to]),
            )
            .group_by(Service.id)
            .order_by(func.count(Booking.id).desc())
            .limit(5)
        )
        r = await session.execute(svc_q)
        top_services = r.all()

        # Daily breakdown (last 7 days in range)
        daily = {}
        start = date_from or today
        for i in range(7):
            d = start + timedelta(days=i)
            if d > (date_to or today):
                break
            r = await session.execute(
                select(func.count(Booking.id)).where(Booking.booking_date == d)
            )
            daily[d.isoformat()] = r.scalar_one()

        # Couple bookings
        couple_q = select(func.count(Booking.id)).where(
            Booking.is_couple.is_(True),
            *([] if date_from is None else [Booking.booking_date >= date_from]),
            *([] if date_to is None else [Booking.booking_date <= date_to]),
        )
        r = await session.execute(couple_q)
        couple_count = r.scalar_one()

        # Average rating
        avg_r = await session.execute(
            select(func.coalesce(func.avg(Booking.feedback_rating), 0)).where(
                Booking.feedback_rating.isnot(None),
                *([] if date_from is None else [Booking.booking_date >= date_from]),
                *([] if date_to is None else [Booking.booking_date <= date_to]),
            )
        )
        avg_rating = round(float(avg_r.scalar_one()), 2)

    cancel_count = statuses.get("cancelled", 0)
    cancel_rate = (cancel_count / total_bk * 100) if total_bk else 0

    lines = [
        f"&#128202; <b>{label}</b>\n",
        f"&#128203; Total Bookings: {total_bk}",
        f"&#128176; Revenue: {format_price(revenue)}",
        f"&#128101; New Customers: {new_customers}",
        f"&#128293; Couple Bookings: {couple_count}",
        f"&#11088; Avg Rating: {avg_rating}",
        "",
        "<b>By Status:</b>",
    ]
    for s, c in statuses.items():
        lines.append(f"  {_status_label(s)}: {c}")
    lines.append(f"  &#128200; Cancellation Rate: {cancel_rate:.1f}%")

    if top_services:
        lines.append("")
        lines.append("<b>Top Services:</b>")
        for idx, (name, cnt) in enumerate(top_services, 1):
            lines.append(f"  {idx}. {name} — {cnt} bookings")

    if daily:
        lines.append("")
        lines.append("<b>Daily Breakdown:</b>")
        for d, c in daily.items():
            lines.append(f"  {d}: {c} bookings")

    return "\n".join(lines)


@router.callback_query(F.data == "admin:stats:week")
async def admin_stats_week(callback: CallbackQuery) -> None:
    """Weekly analytics."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer("Loading weekly analytics...")
    today = date.today()
    week_start = today - timedelta(days=today.weekday())
    text = await _build_analytics_text("&#128197; Weekly Analytics", week_start, today)
    text += "\n\nSelect another range or go back:"
    await callback.message.edit_text(
        text, parse_mode="HTML", reply_markup=admin_kb.analytics_menu()
    )


@router.callback_query(F.data == "admin:stats:month")
async def admin_stats_month(callback: CallbackQuery) -> None:
    """Monthly analytics."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer("Loading monthly analytics...")
    today = date.today()
    month_start = today.replace(day=1)
    text = await _build_analytics_text("&#128197; Monthly Analytics", month_start, today)
    text += "\n\nSelect another range or go back:"
    await callback.message.edit_text(
        text, parse_mode="HTML", reply_markup=admin_kb.analytics_menu()
    )


@router.callback_query(F.data == "admin:stats:all")
async def admin_stats_all(callback: CallbackQuery) -> None:
    """All-time analytics."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer("Loading all-time analytics...")
    text = await _build_analytics_text("&#128200; All-Time Analytics", None, None)
    text += "\n\nSelect another range or go back:"
    await callback.message.edit_text(
        text, parse_mode="HTML", reply_markup=admin_kb.analytics_menu()
    )


# ===================================================================
# 4. User Management
# ===================================================================

# NOTE: More-specific patterns MUST be registered before the
# generic ``admin:user:`` handler so aiogram matches them first.


# --- admin:users (list first 10) -----------------------------------


@router.callback_query(F.data == "admin:users")
async def admin_users(callback: CallbackQuery) -> None:
    """Show the first page of users with inline buttons."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()

    async with get_session() as session:
        users = await UserService.get_all_users(session, active_only=False, limit=10)

    if not users:
        await callback.message.edit_text(
            "&#128101; Users\n\nNo users found in the database.",
            parse_mode="HTML",
            reply_markup=_back_to_panel(),
        )
        return

    rows: list[list[InlineKeyboardButton]] = []
    for user in users:
        name = user.full_name or "No Name"
        label = f"&#128100; {name} (ID: {user.telegram_id})"
        if not user.is_active:
            label = f"&#128683; {label}"
        rows.append([
            InlineKeyboardButton(
                text=label,
                callback_data=f"admin:user:{user.telegram_id}",
            )
        ])

    # Search + pagination row
    rows.append([InlineKeyboardButton(
        text="&#128269; Search Users",
        callback_data="admin:users_search",
    )])
    if len(users) >= 10:
        rows.append([InlineKeyboardButton(
            text="&#10145;&#65039; Next Page",
            callback_data="admin:users_next_page",
        )])
    rows.append([InlineKeyboardButton(text="&#8617;&#65039; Back to Panel", callback_data="admin:panel")])

    text = f"&#128101; <b>Users</b> ({len(users)} shown, most recent first)\n\nSelect a user to view details:"
    await callback.message.edit_text(
        text, parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )


# --- admin:users_search (FSM) --------------------------------------


@router.callback_query(F.data == "admin:users_search")
async def admin_users_search_start(callback: CallbackQuery, state: FSMContext) -> None:
    """Ask admin for a search query."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()
    await state.set_state("admin:users_search")
    await callback.message.edit_text(
        "&#128269; <b>Search Users</b>\n\n"
        "Enter a name, phone number, or Telegram ID to search for:",
        parse_mode="HTML",
        reply_markup=_back_to_panel(),
    )


@router.message(StateFilter("admin:users_search"), F.text)
async def admin_users_search_results(message: Message, state: FSMContext) -> None:
    """Execute the search and display matching users."""
    if not is_admin(message.from_user.id):
        return

    query = message.text.strip()
    await state.clear()

    if len(query) < 2:
        await message.answer("&#9888;&#65039; Search query is too short (min 2 chars). Try again.")
        return

    async with get_session() as session:
        stmt = select(User).where(
            or_(
                User.full_name.ilike(f"%{query}%"),
                User.phone.ilike(f"%{query}%"),
                User.username.ilike(f"%{query}%"),
                User.email.ilike(f"%{query}%"),
            )
        ).limit(20)
        result = await session.execute(stmt)
        users = result.scalars().all()

    if not users:
        await message.answer(
            f"&#128269; No users found matching <b>{query}</b>.",
            parse_mode="HTML",
            reply_markup=_back_to_panel(),
        )
        return

    rows: list[list[InlineKeyboardButton]] = []
    for user in users:
        name = user.full_name or "No Name"
        rows.append([
            InlineKeyboardButton(
                text=f"&#128100; {name} (ID: {user.telegram_id})",
                callback_data=f"admin:user:{user.telegram_id}",
            )
        ])
    rows.append([InlineKeyboardButton(text="&#8617;&#65039; Back to Panel", callback_data="admin:panel")])

    await message.answer(
        f"&#128269; <b>Search Results</b> for \"{query}\" ({len(users)} found):\n\nSelect a user:",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )


# --- admin:users_next_page ------------------------------------------


@router.callback_query(F.data == "admin:users_next_page")
async def admin_users_next_page(callback: CallbackQuery) -> None:
    """Show next page of users (offset 10)."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()

    async with get_session() as session:
        users = await UserService.get_all_users(session, active_only=False, limit=10, offset=10)

    if not users:
        await callback.answer("No more users.", show_alert=True)
        return

    rows: list[list[InlineKeyboardButton]] = []
    for user in users:
        name = user.full_name or "No Name"
        label = f"&#128100; {name} (ID: {user.telegram_id})"
        if not user.is_active:
            label = f"&#128683; {label}"
        rows.append([
            InlineKeyboardButton(text=label, callback_data=f"admin:user:{user.telegram_id}")
        ])

    rows.append([InlineKeyboardButton(text="&#128269; Search Users", callback_data="admin:users_search")])
    rows.append([InlineKeyboardButton(text="&#11013;&#65039; First Page", callback_data="admin:users")])
    rows.append([InlineKeyboardButton(text="&#8617;&#65039; Back to Panel", callback_data="admin:panel")])

    text = f"&#128101; <b>Users</b> (page 2, {len(users)} shown)\n\nSelect a user to view details:"
    await callback.message.edit_text(
        text, parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )


# --- admin:user_edit_name:{telegram_id} (MUST be before admin:user:) --


@router.callback_query(F.data.startswith("admin:user_edit_name:"))
async def admin_user_edit_name_start(callback: CallbackQuery, state: FSMContext) -> None:
    """Prompt admin to enter a new name for the user."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()

    parts = callback.data.split(":")
    telegram_id = int(parts[3])

    await state.set_state("admin:edit_name")
    await state.update_data(target_telegram_id=telegram_id)

    await callback.message.edit_text(
        "&#9999;&#65039; <b>Edit User Name</b>\n\n"
        "Please enter the new name for this user:",
        parse_mode="HTML",
        reply_markup=_back_to_panel(),
    )


@router.message(StateFilter("admin:edit_name"), F.text)
async def admin_user_edit_name_save(message: Message, state: FSMContext) -> None:
    """Save the new name and return to user detail."""
    if not is_admin(message.from_user.id):
        return

    data = await state.get_data()
    telegram_id: int = data["target_telegram_id"]
    new_name = message.text.strip()

    if len(new_name) < 2:
        await message.answer("&#9888;&#65039; Name must be at least 2 characters. Please try again:")
        return

    async with get_session() as session:
        user = await UserService.get_by_telegram_id(session, telegram_id)
        if user is None:
            await state.clear()
            await message.answer("&#9888;&#65039; User not found.", reply_markup=_back_to_panel())
            return
        old_name = user.full_name
        await UserService.update_name(session, user.id, new_name)
        await session.commit()

    await log_admin_action(
        admin_id=message.from_user.id,
        action="edit_user_name",
        target_type="user",
        target_id=str(telegram_id),
        details=f"'{old_name}' → '{new_name}'",
    )
    await state.clear()

    async with get_session() as session:
        user = await UserService.get_by_telegram_id(session, telegram_id)

    if user:
        await message.answer(
            f"&#9989; Name updated to <b>{new_name}</b>",
            parse_mode="HTML",
        )
        await message.answer(
            _user_detail_text(user),
            parse_mode="HTML",
            reply_markup=admin_kb.user_actions(user_id=user.id, telegram_id=user.telegram_id),
        )
    else:
        await message.answer("&#9989; Name updated.", reply_markup=_back_to_panel())


# --- admin:user_edit_phone:{telegram_id} (MUST be before admin:user:) --


@router.callback_query(F.data.startswith("admin:user_edit_phone:"))
async def admin_user_edit_phone_start(callback: CallbackQuery, state: FSMContext) -> None:
    """Prompt admin to enter a new phone number."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()

    parts = callback.data.split(":")
    telegram_id = int(parts[3])

    await state.set_state("admin:edit_phone")
    await state.update_data(target_telegram_id=telegram_id)

    await callback.message.edit_text(
        "&#128241; <b>Edit User Phone</b>\n\n"
        "Please enter the new phone number for this user:",
        parse_mode="HTML",
        reply_markup=_back_to_panel(),
    )


@router.message(StateFilter("admin:edit_phone"), F.text)
async def admin_user_edit_phone_save(message: Message, state: FSMContext) -> None:
    """Save the new phone and return to user detail."""
    if not is_admin(message.from_user.id):
        return

    data = await state.get_data()
    telegram_id: int = data["target_telegram_id"]
    new_phone = message.text.strip()

    if len(new_phone) < 7:
        await message.answer("&#9888;&#65039; Phone number is too short. Please try again:")
        return

    async with get_session() as session:
        user = await UserService.get_by_telegram_id(session, telegram_id)
        if user is None:
            await state.clear()
            await message.answer("&#9888;&#65039; User not found.", reply_markup=_back_to_panel())
            return
        old_phone = user.phone
        await UserService.update_phone(session, user.id, new_phone)
        await session.commit()

    await log_admin_action(
        admin_id=message.from_user.id,
        action="edit_user_phone",
        target_type="user",
        target_id=str(telegram_id),
        details=f"'{old_phone}' → '{new_phone}'",
    )
    await state.clear()

    async with get_session() as session:
        user = await UserService.get_by_telegram_id(session, telegram_id)

    if user:
        await message.answer(
            f"&#9989; Phone updated to <b>{new_phone}</b>",
            parse_mode="HTML",
        )
        await message.answer(
            _user_detail_text(user),
            parse_mode="HTML",
            reply_markup=admin_kb.user_actions(user_id=user.id, telegram_id=user.telegram_id),
        )
    else:
        await message.answer("&#9989; Phone updated.", reply_markup=_back_to_panel())


# --- admin:user_toggle:{telegram_id} (MUST be before admin:user:) ----


@router.callback_query(F.data.startswith("admin:user_toggle:"))
async def admin_user_toggle(callback: CallbackQuery) -> None:
    """Toggle a user's active/inactive status."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()

    parts = callback.data.split(":")
    telegram_id = int(parts[3])

    async with get_session() as session:
        user = await UserService.get_by_telegram_id(session, telegram_id)
        if user is None:
            await callback.message.edit_text(
                "&#9888;&#65039; User not found.",
                parse_mode="HTML",
                reply_markup=_back_to_panel(),
            )
            return
        user.is_active = not user.is_active
        new_status = "active" if user.is_active else "inactive"
        await session.commit()

    await log_admin_action(
        admin_id=callback.from_user.id,
        action="toggle_user_status",
        target_type="user",
        target_id=str(telegram_id),
        details=f"User is now {new_status}",
    )

    emoji = "&#9989;" if user.is_active else "&#128683;"
    await callback.message.edit_text(
        f"{emoji} User <b>{user.full_name or telegram_id}</b> is now <b>{new_status}</b>.",
        parse_mode="HTML",
        reply_markup=_back_to_panel(),
    )


# --- admin:user_delete:{telegram_id} (confirmation) -----------------


@router.callback_query(F.data.startswith("admin:user_delete:"))
async def admin_user_delete_confirm(callback: CallbackQuery) -> None:
    """Ask for confirmation before soft-deleting a user."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()

    parts = callback.data.split(":")
    telegram_id = int(parts[3])

    await callback.message.edit_text(
        "&#9888;&#65039; <b>Delete User?</b>\n\n"
        "This will deactivate the user. They will no longer be able to use the bot.\n\n"
        "Are you sure?",
        parse_mode="HTML",
        reply_markup=admin_kb.confirm_action(
            yes_data=f"admin:user_delete_confirm:{telegram_id}",
            no_data=f"admin:user:{telegram_id}",
        ),
    )


# --- admin:user_delete_confirm:{telegram_id} (execute) --------------


@router.callback_query(F.data.startswith("admin:user_delete_confirm:"))
async def admin_user_delete_execute(callback: CallbackQuery) -> None:
    """Execute the soft-delete of a user."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()

    parts = callback.data.split(":")
    telegram_id = int(parts[3])

    async with get_session() as session:
        user = await UserService.get_by_telegram_id(session, telegram_id)
        if user is None:
            await callback.message.edit_text(
                "&#9888;&#65039; User not found.",
                parse_mode="HTML",
                reply_markup=_back_to_panel(),
            )
            return
        user_name = user.full_name or str(telegram_id)
        await UserService.delete_user(session, user.id)
        await session.commit()

    await log_admin_action(
        admin_id=callback.from_user.id,
        action="delete_user",
        target_type="user",
        target_id=str(telegram_id),
        details=f"Soft-deleted user '{user_name}'",
    )

    await callback.message.edit_text(
        f"&#128465;&#65039; User <b>{user_name}</b> has been deactivated.",
        parse_mode="HTML",
        reply_markup=_back_to_panel(),
    )


# --- admin:user_bookings:{telegram_id} (MUST be before admin:user:) ---


@router.callback_query(F.data.startswith("admin:user_bookings:"))
async def admin_user_bookings(callback: CallbackQuery) -> None:
    """Show a specific user's bookings."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()

    parts = callback.data.split(":")
    telegram_id = int(parts[3])

    async with get_session() as session:
        user = await UserService.get_by_telegram_id(session, telegram_id)
        if user is None:
            await callback.message.edit_text(
                "&#9888;&#65039; User not found.",
                parse_mode="HTML",
                reply_markup=_back_to_panel(),
            )
            return
        bookings = await BookingService.get_user_bookings(
            session, user.id, include_completed=True, limit=15
        )

    if not bookings:
        await callback.message.edit_text(
            f"&#128203; Bookings for <b>{user.full_name or telegram_id}</b>\n\nNo bookings found.",
            parse_mode="HTML",
            reply_markup=_back_to_panel(),
        )
        return

    lines = [f"&#128203; <b>Bookings for {user.full_name or telegram_id}</b>\n"]
    rows: list[list[InlineKeyboardButton]] = []

    for b in bookings:
        svc_name = b.service.name_en if b.service else "Unknown"
        date_str = b.booking_date.isoformat() if b.booking_date else "N/A"
        time_str = b.booking_time.strftime("%H:%M") if b.booking_time else "N/A"
        lines.append(
            f"&#128204; {b.booking_ref} — {svc_name}\n"
            f"   &#128197; {date_str} &#9200; {time_str} — {_status_label(b.status.value)}"
        )
        rows.append([
            InlineKeyboardButton(
                text=f"&#128203; {b.booking_ref} ({date_str})",
                callback_data=f"admin:bk:{b.booking_ref}",
            )
        ])

    rows.append([InlineKeyboardButton(text="&#8617;&#65039; Back to User", callback_data=f"admin:user:{telegram_id}")])
    rows.append([InlineKeyboardButton(text="&#8617;&#65039; Back to Panel", callback_data="admin:panel")])

    await callback.message.edit_text(
        "\n".join(lines),
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )


# --- admin:user:{telegram_id} (generic — MUST be last among user:*) --


@router.callback_query(F.data.startswith("admin:user:"))
async def admin_user_detail(callback: CallbackQuery) -> None:
    """Show full details for a specific user.

    This handler is registered AFTER all more-specific
    ``admin:user_*:`` handlers so that aiogram matches those first.
    """
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()

    parts = callback.data.split(":")
    # Expect exactly: ["admin", "user", "{telegram_id}"]
    if len(parts) != 3:
        return
    try:
        telegram_id = int(parts[2])
    except ValueError:
        return

    async with get_session() as session:
        user = await UserService.get_by_telegram_id(session, telegram_id)

    if user is None:
        await callback.message.edit_text(
            "&#9888;&#65039; User not found.",
            parse_mode="HTML",
            reply_markup=_back_to_panel(),
        )
        return

    kb = admin_kb.user_actions(user_id=user.id, telegram_id=user.telegram_id)
    await callback.message.edit_text(
        _user_detail_text(user),
        parse_mode="HTML",
        reply_markup=kb,
    )


# ===================================================================
# 5. Booking Management
# ===================================================================

# NOTE: admin:bk_status: and admin:bk_reschedule: MUST be registered
# BEFORE the generic admin:bk: handler.


# --- admin:appointments ---------------------------------------------


@router.callback_query(F.data == "admin:appointments")
async def admin_appointments(callback: CallbackQuery) -> None:
    """Show the latest bookings with action buttons."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()

    async with get_session() as session:
        bookings = await BookingService.get_all_bookings(session, limit=10)

    if not bookings:
        await callback.message.edit_text(
            "&#128203; <b>Appointments</b>\n\nNo bookings found.",
            parse_mode="HTML",
            reply_markup=_back_to_panel(),
        )
        return

    lines = ["&#128203; <b>Recent Appointments</b>\n"]
    rows: list[list[InlineKeyboardButton]] = []

    for b in bookings:
        user_name = b.user.full_name or str(b.user.telegram_id) if b.user else "Unknown"
        svc_name = b.service.name_en if b.service else "Unknown"
        date_str = b.booking_date.isoformat() if b.booking_date else "N/A"
        time_str = b.booking_time.strftime("%H:%M") if b.booking_time else "N/A"
        lines.append(
            f"&#128204; <b>{b.booking_ref}</b> — {svc_name}\n"
            f"   &#128100; {user_name} | &#128197; {date_str} &#9200; {time_str}\n"
            f"   Status: {_status_label(b.status.value)}"
        )
        rows.append([
            InlineKeyboardButton(
                text=f"&#128065;&#65039; {b.booking_ref} — {date_str} {_status_label(b.status.value)}",
                callback_data=f"admin:bk:{b.booking_ref}",
            )
        ])

    rows.append([InlineKeyboardButton(text="&#8617;&#65039; Back to Panel", callback_data="admin:panel")])

    await callback.message.edit_text(
        "\n".join(lines),
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )


# --- admin:bk_status:{ref}:{status} (MUST be before admin:bk:) ------


@router.callback_query(F.data.startswith("admin:bk_status:"))
async def admin_bk_status(callback: CallbackQuery) -> None:
    """Change a booking's status."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()

    parts = callback.data.split(":")
    # Expect: admin:bk_status:{ref}:{status}
    if len(parts) < 4:
        return
    ref = parts[2]
    new_status_str = parts[3]

    # Validate status
    valid = {s.value for s in BookingStatus}
    if new_status_str not in valid:
        await callback.answer("Invalid status.", show_alert=True)
        return

    try:
        new_status = BookingStatus(new_status_str)
    except ValueError:
        await callback.answer("Invalid status.", show_alert=True)
        return

    async with get_session() as session:
        result = await session.execute(
            select(Booking).where(Booking.booking_ref == ref)
        )
        booking = result.scalar_one_or_none()

        if booking is None:
            await callback.message.edit_text(
                "&#9888;&#65039; Booking not found.",
                parse_mode="HTML",
                reply_markup=_back_to_panel(),
            )
            return

        old_status = booking.status.value
        booking.status = new_status
        await session.commit()

    await log_admin_action(
        admin_id=callback.from_user.id,
        action="change_booking_status",
        target_type="booking",
        target_id=ref,
        details=f"{old_status} → {new_status_str}",
    )

    await callback.message.edit_text(
        f"&#9989; Booking <b>{ref}</b> status changed to {_status_label(new_status_str)}.\n\n"
        f"Previous status: {_status_label(old_status)}",
        parse_mode="HTML",
        reply_markup=_back_to_panel(),
    )


# --- admin:bk_reschedule:{ref} (MUST be before admin:bk:)  ----------


@router.callback_query(F.data.startswith("admin:bk_reschedule:"))
async def admin_bk_reschedule_start(callback: CallbackQuery, state: FSMContext) -> None:
    """Start the reschedule flow — ask for new date."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()

    parts = callback.data.split(":")
    ref = parts[2]

    await state.set_state("admin:reschedule_date")
    await state.update_data(booking_ref=ref)

    await callback.message.edit_text(
        f"&#128197; <b>Reschedule Booking {ref}</b>\n\n"
        "Please enter the new date (YYYY-MM-DD):",
        parse_mode="HTML",
        reply_markup=_back_to_panel(),
    )


@router.message(StateFilter("admin:reschedule_date"), F.text)
async def admin_bk_reschedule_date(message: Message, state: FSMContext) -> None:
    """Parse the new date and ask for the new time."""
    if not is_admin(message.from_user.id):
        return

    text = message.text.strip()
    try:
        new_date = date.fromisoformat(text)
    except ValueError:
        await message.answer(
            "&#9888;&#65039; Invalid date format. Use YYYY-MM-DD (e.g. 2025-01-15):"
        )
        return

    if new_date < date.today():
        await message.answer("&#9888;&#65039; Date cannot be in the past. Please try again:")
        return

    await state.update_data(new_date=new_date.isoformat())
    await state.set_state("admin:reschedule_time")

    await message.answer(
        f"&#128197; Date set to <b>{new_date.isoformat()}</b>\n\n"
        "Now enter the new time (HH:MM):",
        parse_mode="HTML",
        reply_markup=_back_to_panel(),
    )


@router.message(StateFilter("admin:reschedule_time"), F.text)
async def admin_bk_reschedule_time(message: Message, state: FSMContext) -> None:
    """Parse the new time and save the rescheduled booking."""
    if not is_admin(message.from_user.id):
        return

    text = message.text.strip()
    try:
        parts = text.split(":")
        new_time = dt_time(int(parts[0]), int(parts[1]))
    except (ValueError, IndexError):
        await message.answer("&#9888;&#65039; Invalid time format. Use HH:MM (e.g. 14:30):")
        return

    data = await state.get_data()
    ref = data["booking_ref"]
    new_date_str = data["new_date"]
    new_date = date.fromisoformat(new_date_str)

    async with get_session() as session:
        result = await session.execute(
            select(Booking).where(Booking.booking_ref == ref)
        )
        booking = result.scalar_one_or_none()
        if booking is None:
            await state.clear()
            await message.answer("&#9888;&#65039; Booking not found.", reply_markup=_back_to_panel())
            return

        old_date_str = booking.booking_date.isoformat() if booking.booking_date else "N/A"
        old_time_str = booking.booking_time.strftime("%H:%M") if booking.booking_time else "N/A"

        booking.booking_date = new_date
        booking.booking_time = new_time
        await session.commit()

    await log_admin_action(
        admin_id=message.from_user.id,
        action="reschedule_booking",
        target_type="booking",
        target_id=ref,
        details=f"{old_date_str} {old_time_str} → {new_date_str} {new_time.strftime('%H:%M')}",
    )
    await state.clear()

    await message.answer(
        f"&#9989; Booking <b>{ref}</b> rescheduled!\n\n"
        f"New date: <b>{new_date_str}</b>\n"
        f"New time: <b>{new_time.strftime('%H:%M')}</b>",
        parse_mode="HTML",
        reply_markup=_back_to_panel(),
    )


# --- admin:bk:{ref} (generic — MUST be last among admin:bk_*) ------


@router.callback_query(F.data.startswith("admin:bk:"))
async def admin_bk_detail(callback: CallbackQuery) -> None:
    """Show full details for a specific booking.

    Registered AFTER ``admin:bk_status:`` and ``admin:bk_reschedule:``
    so those more-specific patterns are matched first.
    """
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()

    parts = callback.data.split(":")
    # Expect exactly: ["admin", "bk", "{ref}"]
    if len(parts) != 3:
        return
    ref = parts[2]

    async with get_session() as session:
        result = await session.execute(
            select(Booking).where(Booking.booking_ref == ref)
        )
        booking = result.scalar_one_or_none()

    if booking is None:
        await callback.message.edit_text(
            "&#9888;&#65039; Booking not found.",
            parse_mode="HTML",
            reply_markup=_back_to_panel(),
        )
        return

    user_name = booking.user.full_name or str(booking.user.telegram_id) if booking.user else "Unknown"
    svc_name = booking.service.name_en if booking.service else "Unknown"
    expert_name = booking.expert.name if booking.expert else "Any available"
    date_str = booking.booking_date.isoformat() if booking.booking_date else "N/A"
    time_str = booking.booking_time.strftime("%H:%M") if booking.booking_time else "N/A"
    created_str = booking.created_at.strftime("%Y-%m-%d %H:%M") if booking.created_at else "N/A"

    text = (
        f"&#128203; <b>Booking Detail: {ref}</b>\n\n"
        f"&#128100; Client: {user_name}\n"
        f"&#128142; Service: {svc_name}\n"
        f"&#129489;&#8205;&#9794;&#65039; Expert: {expert_name}\n"
        f"&#128197; Date: {date_str}\n"
        f"&#9200; Time: {time_str}\n"
        f"&#9201; Duration: {booking.duration} min\n"
        f"&#128176; Price: {format_price(booking.price)}\n"
        f"{'&#128145; Couple: Yes' if booking.is_couple else ''}\n"
        f"&#128203; Status: {_status_label(booking.status.value)}\n"
        f"&#128197; Created: {created_str}"
    )

    if booking.notes:
        text += f"\n&#128221; Notes: {booking.notes}"
    if booking.admin_notes:
        text += f"\n&#128221; Admin Notes: {booking.admin_notes}"
    if booking.feedback_given and booking.feedback_rating:
        text += f"\n&#11088; Feedback: {booking.feedback_rating}/5"
        if booking.feedback_comment:
            text += f" — {booking.feedback_comment}"

    kb = admin_kb.booking_actions_admin(
        booking_ref=ref,
        status=booking.status.value,
    )
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=kb)


# ===================================================================
# 6. Content Management
# ===================================================================


# --- admin:content --------------------------------------------------


@router.callback_query(F.data == "admin:content")
async def admin_content(callback: CallbackQuery) -> None:
    """Show content management sub-menu."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()
    await callback.message.edit_text(
        "&#128221; <b>Content Management</b>\n\n"
        "Select what you'd like to manage:",
        parse_mode="HTML",
        reply_markup=admin_kb.content_menu(),
    )


# ===================================================================
# 7. Service Management
# ===================================================================


# --- admin:content_services -----------------------------------------


@router.callback_query(F.data == "admin:content_services")
async def admin_content_services(callback: CallbackQuery) -> None:
    """List all services with edit/toggle buttons."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()

    async with get_session() as session:
        result = await session.execute(
            select(Service).order_by(Service.sort_order, Service.id)
        )
        services = result.scalars().all()

    if not services:
        await callback.message.edit_text(
            "&#128142; <b>Services</b>\n\nNo services found.",
            parse_mode="HTML",
            reply_markup=_back_to_panel(),
        )
        return

    services_list = [
        {
            "key": s.service_key,
            "name": s.name_en,
            "is_active": s.is_active,
        }
        for s in services
    ]

    text = f"&#128142; <b>Services</b> ({len(services)} total)\n\n"
    for s in services_list:
        status = "&#128994;" if s["is_active"] else "&#128308;"
        text += f"{status} {s['name']} (<code>{s['key']}</code>)\n"

    await callback.message.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=admin_kb.services_management(services_list),
    )


# --- admin:svc_toggle:{service_key} ---------------------------------


@router.callback_query(F.data.startswith("admin:svc_toggle:"))
async def admin_svc_toggle(callback: CallbackQuery) -> None:
    """Toggle a service's active/inactive status."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()

    parts = callback.data.split(":")
    service_key = parts[2]

    async with get_session() as session:
        result = await session.execute(
            select(Service).where(Service.service_key == service_key)
        )
        service = result.scalar_one_or_none()
        if service is None:
            await callback.message.edit_text(
                "&#9888;&#65039; Service not found.",
                parse_mode="HTML",
                reply_markup=_back_to_panel(),
            )
            return

        service.is_active = not service.is_active
        new_status = "active" if service.is_active else "inactive"
        await session.commit()

    await log_admin_action(
        admin_id=callback.from_user.id,
        action="toggle_service",
        target_type="service",
        target_id=service_key,
        details=f"Service is now {new_status}",
    )

    emoji = "&#128994;" if service.is_active else "&#128308;"
    await callback.answer(
        f"{emoji} {service.name_en} is now {new_status}.",
        show_alert=True,
    )


# --- admin:svc_edit:{service_key} -----------------------------------


@router.callback_query(F.data.startswith("admin:svc_edit:"))
async def admin_svc_edit(callback: CallbackQuery) -> None:
    """Show service details with inline edit options.

    Builds a proper keyboard with distinct callback data for each
    editable field (name, description, price, duration) instead of
    reusing the same callback for all buttons.
    """
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()

    parts = callback.data.split(":")
    service_key = parts[2]

    async with get_session() as session:
        result = await session.execute(
            select(Service).where(Service.service_key == service_key)
        )
        service = result.scalar_one_or_none()

    if service is None:
        await callback.message.edit_text(
            "&#9888;&#65039; Service not found.",
            parse_mode="HTML",
            reply_markup=_back_to_panel(),
        )
        return

    prices_str = json.dumps(service.prices, ensure_ascii=False) if service.prices else "{}"
    durations_str = json.dumps(service.duration_options, ensure_ascii=False) if service.duration_options else "[]"

    text = (
        f"&#128142; <b>Edit Service: {service.name_en}</b>\n\n"
        f"&#11045; Key: <code>{service.service_key}</code>\n"
        f"&#11045; Category: {service.category}\n"
        f"&#11045; Name (EN): {service.name_en}\n"
        f"&#11045; Name (AR): {service.name_ar or 'N/A'}\n"
        f"&#11045; Desc (EN): {service.description_en[:80] + '...' if service.description_en and len(service.description_en) > 80 else (service.description_en or 'N/A')}\n"
        f"&#11045; Prices: {prices_str}\n"
        f"&#11045; Durations: {durations_str}\n"
        f"&#11045; Active: {'&#128994; Yes' if service.is_active else '&#128308; No'}\n"
        f"&#11045; Popular: {'&#11088; Yes' if service.is_popular else 'No'}\n"
        f"&#11045; Sort Order: {service.sort_order}\n"
    )

    # Build proper keyboard with distinct callbacks per field
    rows = [
        [InlineKeyboardButton(
            text="&#9999;&#65039; Edit Name (EN/AR)",
            callback_data=f"admin:svc_edit_name:{service_key}",
        )],
        [InlineKeyboardButton(
            text="&#9999;&#65039; Edit Description (EN/AR)",
            callback_data=f"admin:svc_edit_desc:{service_key}",
        )],
        [InlineKeyboardButton(
            text="&#9999;&#65039; Edit Prices (JSON)",
            callback_data=f"admin:svc_edit_price:{service_key}",
        )],
        [InlineKeyboardButton(
            text="&#9999;&#65039; Edit Durations (JSON)",
            callback_data=f"admin:svc_edit_duration:{service_key}",
        )],
        [InlineKeyboardButton(
            text="&#128260; Toggle Active",
            callback_data=f"admin:svc_toggle:{service_key}",
        )],
        [InlineKeyboardButton(
            text="&#8617;&#65039; Back to Services",
            callback_data="admin:content_services",
        )],
        [InlineKeyboardButton(
            text="&#8617;&#65039; Back to Panel",
            callback_data="admin:panel",
        )],
    ]

    await callback.message.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )


# --- Service Edit FSM handlers --------------------------------------


@router.callback_query(F.data.startswith("admin:svc_edit_name:"))
async def admin_svc_edit_name_start(callback: CallbackQuery, state: FSMContext) -> None:
    """Start editing service name (EN and AR)."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()

    parts = callback.data.split(":")
    service_key = parts[3]

    await state.set_state(States.ADMIN_EDIT_SERVICE_NAME)
    await state.update_data(service_key=service_key)

    await callback.message.edit_text(
        "&#9999;&#65039; <b>Edit Service Name</b>\n\n"
        "Send the new name in this format:\n"
        "<code>English Name|Arabic Name</code>\n\n"
        "Example: <code>Deep Tissue Massage|مساج الأنسجة العميقة</code>\n\n"
        "If you only want to change one language, send just that name "
        "(the other will be kept unchanged).",
        parse_mode="HTML",
        reply_markup=_back_to_panel(),
    )


@router.message(StateFilter(States.ADMIN_EDIT_SERVICE_NAME), F.text)
async def admin_svc_edit_name_save(message: Message, state: FSMContext) -> None:
    """Save the edited service name(s)."""
    if not is_admin(message.from_user.id):
        return

    data = await state.get_data()
    service_key = data["service_key"]
    text = message.text.strip()

    if "|" in text:
        parts = text.split("|", 1)
        name_en = parts[0].strip()
        name_ar = parts[1].strip() or None
    else:
        name_en = text
        name_ar = None

    if not name_en:
        await message.answer("&#9888;&#65039; English name cannot be empty. Try again:")
        return

    async with get_session() as session:
        result = await session.execute(
            select(Service).where(Service.service_key == service_key)
        )
        service = result.scalar_one_or_none()
        if service is None:
            await state.clear()
            await message.answer("&#9888;&#65039; Service not found.", reply_markup=_back_to_panel())
            return

        old_en = service.name_en
        service.name_en = name_en
        if name_ar:
            service.name_ar = name_ar
        await session.commit()

    await log_admin_action(
        admin_id=message.from_user.id,
        action="edit_service_name",
        target_type="service",
        target_id=service_key,
        details=f"'{old_en}' → '{name_en}'",
    )
    await state.clear()

    await message.answer(
        f"&#9989; Service name updated to <b>{name_en}</b>.",
        parse_mode="HTML",
        reply_markup=_back_to_panel(),
    )


@router.callback_query(F.data.startswith("admin:svc_edit_desc:"))
async def admin_svc_edit_desc_start(callback: CallbackQuery, state: FSMContext) -> None:
    """Start editing service description."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()

    parts = callback.data.split(":")
    service_key = parts[3]

    await state.set_state(States.ADMIN_EDIT_SERVICE_DESC)
    await state.update_data(service_key=service_key)

    await callback.message.edit_text(
        "&#9999;&#65039; <b>Edit Service Description</b>\n\n"
        "Send the new description in this format:\n"
        "<code>English description|Arabic description</code>\n\n"
        "If you only want to change one language, send just that description.",
        parse_mode="HTML",
        reply_markup=_back_to_panel(),
    )


@router.message(StateFilter(States.ADMIN_EDIT_SERVICE_DESC), F.text)
async def admin_svc_edit_desc_save(message: Message, state: FSMContext) -> None:
    """Save the edited service description(s)."""
    if not is_admin(message.from_user.id):
        return

    data = await state.get_data()
    service_key = data["service_key"]
    text = message.text.strip()

    if "|" in text:
        parts = text.split("|", 1)
        desc_en = parts[0].strip()
        desc_ar = parts[1].strip() or None
    else:
        desc_en = text
        desc_ar = None

    if not desc_en:
        await message.answer("&#9888;&#65039; English description cannot be empty. Try again:")
        return

    async with get_session() as session:
        result = await session.execute(
            select(Service).where(Service.service_key == service_key)
        )
        service = result.scalar_one_or_none()
        if service is None:
            await state.clear()
            await message.answer("&#9888;&#65039; Service not found.", reply_markup=_back_to_panel())
            return

        service.description_en = desc_en
        if desc_ar:
            service.description_ar = desc_ar
        await session.commit()

    await log_admin_action(
        admin_id=message.from_user.id,
        action="edit_service_desc",
        target_type="service",
        target_id=service_key,
        details=f"Updated description for {service.name_en}",
    )
    await state.clear()

    await message.answer(
        "&#9989; Service description updated.",
        parse_mode="HTML",
        reply_markup=_back_to_panel(),
    )


@router.callback_query(F.data.startswith("admin:svc_edit_price:"))
async def admin_svc_edit_price_start(callback: CallbackQuery, state: FSMContext) -> None:
    """Start editing service prices."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()

    parts = callback.data.split(":")
    service_key = parts[3]

    await state.set_state(States.ADMIN_EDIT_SERVICE_PRICE)
    await state.update_data(service_key=service_key)

    # Show current prices
    async with get_session() as session:
        result = await session.execute(
            select(Service).where(Service.service_key == service_key)
        )
        service = result.scalar_one_or_none()

    current = json.dumps(service.prices, ensure_ascii=False, indent=2) if service and service.prices else "{}"

    await callback.message.edit_text(
        "&#9999;&#65039; <b>Edit Service Prices</b>\n\n"
        f"Current prices:\n<pre>{current}</pre>\n\n"
        "Send the new prices as JSON. Example:\n"
        "<code>{\"60\": 350, \"90\": 450, \"120\": 550}</code>",
        parse_mode="HTML",
        reply_markup=_back_to_panel(),
    )


@router.message(StateFilter(States.ADMIN_EDIT_SERVICE_PRICE), F.text)
async def admin_svc_edit_price_save(message: Message, state: FSMContext) -> None:
    """Save the edited service prices."""
    if not is_admin(message.from_user.id):
        return

    data = await state.get_data()
    service_key = data["service_key"]
    text = message.text.strip()

    try:
        new_prices = json.loads(text)
        if not isinstance(new_prices, dict):
            raise ValueError("Must be a JSON object")
    except (json.JSONDecodeError, ValueError) as e:
        await message.answer(f"&#9888;&#65039; Invalid JSON: {e}\n\nPlease send valid JSON:")
        return

    async with get_session() as session:
        result = await session.execute(
            select(Service).where(Service.service_key == service_key)
        )
        service = result.scalar_one_or_none()
        if service is None:
            await state.clear()
            await message.answer("&#9888;&#65039; Service not found.", reply_markup=_back_to_panel())
            return

        service.prices = new_prices
        await session.commit()

    await log_admin_action(
        admin_id=message.from_user.id,
        action="edit_service_price",
        target_type="service",
        target_id=service_key,
        details=f"Prices updated: {json.dumps(new_prices)}",
    )
    await state.clear()

    await message.answer(
        "&#9989; Service prices updated.",
        parse_mode="HTML",
        reply_markup=_back_to_panel(),
    )


@router.callback_query(F.data.startswith("admin:svc_edit_duration:"))
async def admin_svc_edit_duration_start(callback: CallbackQuery, state: FSMContext) -> None:
    """Start editing service duration options."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()

    parts = callback.data.split(":")
    service_key = parts[3]

    await state.set_state(States.ADMIN_EDIT_SERVICE_DURATION)
    await state.update_data(service_key=service_key)

    async with get_session() as session:
        result = await session.execute(
            select(Service).where(Service.service_key == service_key)
        )
        service = result.scalar_one_or_none()

    current = json.dumps(service.duration_options, ensure_ascii=False, indent=2) if service and service.duration_options else "[]"

    await callback.message.edit_text(
        "&#9999;&#65039; <b>Edit Service Durations</b>\n\n"
        f"Current durations:\n<pre>{current}</pre>\n\n"
        "Send the new durations as a JSON array. Example:\n"
        "<code>[\"60\", \"90\", \"120\"]</code>",
        parse_mode="HTML",
        reply_markup=_back_to_panel(),
    )


@router.message(StateFilter(States.ADMIN_EDIT_SERVICE_DURATION), F.text)
async def admin_svc_edit_duration_save(message: Message, state: FSMContext) -> None:
    """Save the edited service duration options."""
    if not is_admin(message.from_user.id):
        return

    data = await state.get_data()
    service_key = data["service_key"]
    text = message.text.strip()

    try:
        new_durations = json.loads(text)
        if not isinstance(new_durations, list):
            raise ValueError("Must be a JSON array")
    except (json.JSONDecodeError, ValueError) as e:
        await message.answer(f"&#9888;&#65039; Invalid JSON: {e}\n\nPlease send a valid JSON array:")
        return

    async with get_session() as session:
        result = await session.execute(
            select(Service).where(Service.service_key == service_key)
        )
        service = result.scalar_one_or_none()
        if service is None:
            await state.clear()
            await message.answer("&#9888;&#65039; Service not found.", reply_markup=_back_to_panel())
            return

        service.duration_options = new_durations
        await session.commit()

    await log_admin_action(
        admin_id=message.from_user.id,
        action="edit_service_duration",
        target_type="service",
        target_id=service_key,
        details=f"Durations updated: {json.dumps(new_durations)}",
    )
    await state.clear()

    await message.answer(
        "&#9989; Service durations updated.",
        parse_mode="HTML",
        reply_markup=_back_to_panel(),
    )


# ===================================================================
# 8. FAQ Management
# ===================================================================


# --- admin:content_faqs ---------------------------------------------


@router.callback_query(F.data == "admin:content_faqs")
async def admin_content_faqs(callback: CallbackQuery) -> None:
    """List FAQs with management options."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()

    async with get_session() as session:
        result = await session.execute(
            select(FAQ).order_by(FAQ.sort_order, FAQ.id)
        )
        faqs = result.scalars().all()

    if not faqs:
        await callback.message.edit_text(
            "&#10067;&#65039; <b>FAQs</b>\n\nNo FAQs found.",
            parse_mode="HTML",
            reply_markup=_back_to_panel(),
        )
        return

    faqs_list = [
        {"id": f.id, "question_en": f.question_en}
        for f in faqs
    ]

    text = "&#10067;&#65039; <b>FAQ Management</b>\n\n"
    for f in faqs_list:
        text += f"&#128221; {f['question_en'][:60]}{'...' if len(f['question_en']) > 60 else ''}\n"

    await callback.message.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=admin_kb.faq_management(faqs_list),
    )


# --- admin:faq_delete:{id} ------------------------------------------


@router.callback_query(F.data.startswith("admin:faq_delete:"))
async def admin_faq_delete(callback: CallbackQuery) -> None:
    """Delete a FAQ entry."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()

    parts = callback.data.split(":")
    faq_id = int(parts[2])

    async with get_session() as session:
        result = await session.execute(select(FAQ).where(FAQ.id == faq_id))
        faq = result.scalar_one_or_none()
        if faq is None:
            await callback.answer("FAQ not found.", show_alert=True)
            return

        question_preview = faq.question_en[:50]
        await session.delete(faq)
        await session.commit()

    await log_admin_action(
        admin_id=callback.from_user.id,
        action="delete_faq",
        target_type="faq",
        target_id=str(faq_id),
        details=f"Deleted: {question_preview}",
    )

    await callback.answer("FAQ deleted.", show_alert=True)

    # Refresh the FAQ list
    async with get_session() as session:
        result = await session.execute(
            select(FAQ).order_by(FAQ.sort_order, FAQ.id)
        )
        faqs = result.scalars().all()

    if not faqs:
        await callback.message.edit_text(
            "&#10067;&#65039; <b>FAQs</b>\n\nNo FAQs found.",
            parse_mode="HTML",
            reply_markup=_back_to_panel(),
        )
        return

    faqs_list = [{"id": f.id, "question_en": f.question_en} for f in faqs]
    text = "&#10067;&#65039; <b>FAQ Management</b>\n\n"
    for f in faqs_list:
        text += f"&#128221; {f['question_en'][:60]}{'...' if len(f['question_en']) > 60 else ''}\n"

    await callback.message.edit_text(
        text, parse_mode="HTML",
        reply_markup=admin_kb.faq_management(faqs_list),
    )


# --- admin:faq_add (FSM) --------------------------------------------


@router.callback_query(F.data == "admin:faq_add")
async def admin_faq_add_start(callback: CallbackQuery, state: FSMContext) -> None:
    """Start adding a new FAQ — ask for question."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()

    await state.set_state("admin:faq_add_question")
    await callback.message.edit_text(
        "&#10067;&#65039; <b>Add New FAQ</b>\n\n"
        "Send the question in this format:\n"
        "<code>English question|Arabic question</code>\n\n"
        "Example: <code>What are your hours?|ما هي ساعات العمل؟</code>",
        parse_mode="HTML",
        reply_markup=_back_to_panel(),
    )


@router.message(StateFilter("admin:faq_add_question"), F.text)
async def admin_faq_add_question(message: Message, state: FSMContext) -> None:
    """Save question and ask for the answer."""
    if not is_admin(message.from_user.id):
        return

    text = message.text.strip()
    if "|" in text:
        parts = text.split("|", 1)
        q_en = parts[0].strip()
        q_ar = parts[1].strip() or None
    else:
        q_en = text
        q_ar = None

    if not q_en:
        await message.answer("&#9888;&#65039; Question cannot be empty. Try again:")
        return

    await state.update_data(faq_q_en=q_en, faq_q_ar=q_ar)
    await state.set_state("admin:faq_add_answer")

    await message.answer(
        f"&#10003; Question saved: <b>{q_en}</b>\n\n"
        "Now send the answer in the same format:\n"
        "<code>English answer|Arabic answer</code>",
        parse_mode="HTML",
        reply_markup=_back_to_panel(),
    )


@router.message(StateFilter("admin:faq_add_answer"), F.text)
async def admin_faq_add_answer(message: Message, state: FSMContext) -> None:
    """Save the answer and create the FAQ."""
    if not is_admin(message.from_user.id):
        return

    text = message.text.strip()
    if "|" in text:
        parts = text.split("|", 1)
        a_en = parts[0].strip()
        a_ar = parts[1].strip() or None
    else:
        a_en = text
        a_ar = None

    if not a_en:
        await message.answer("&#9888;&#65039; Answer cannot be empty. Try again:")
        return

    data = await state.get_data()
    q_en = data["faq_q_en"]
    q_ar = data.get("faq_q_ar")

    async with get_session() as session:
        session.add(FAQ(
            question_en=q_en,
            question_ar=q_ar,
            answer_en=a_en,
            answer_ar=a_ar,
        ))
        await session.commit()

    await log_admin_action(
        admin_id=message.from_user.id,
        action="add_faq",
        target_type="faq",
        details=f"Q: {q_en[:80]}",
    )
    await state.clear()

    await message.answer(
        "&#9989; FAQ added successfully!",
        parse_mode="HTML",
        reply_markup=_back_to_panel(),
    )


# ===================================================================
# 9. Center Info Management
# ===================================================================


# --- admin:content_info ---------------------------------------------


@router.callback_query(F.data == "admin:content_info")
async def admin_content_info(callback: CallbackQuery) -> None:
    """Show editable center info fields."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()

    async with get_session() as session:
        result = await session.execute(
            select(CenterInfo).order_by(CenterInfo.id)
        )
        items = result.scalars().all()

    if not items:
        await callback.message.edit_text(
            "&#127963;&#65039; <b>Center Info</b>\n\nNo info entries found.",
            parse_mode="HTML",
            reply_markup=_back_to_panel(),
        )
        return

    info_items = [
        {"key": item.key, "label": item.key.replace("_", " ").title()}
        for item in items
    ]

    text = "&#127963;&#65039; <b>Center Information</b>\n\n"
    for item in items:
        val = item.value_en or item.value_ar or "N/A"
        if val and len(val) > 60:
            val = val[:60] + "..."
        text += f"&#11045; <b>{item.key.replace('_', ' ').title()}</b>: {val}\n"

    await callback.message.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=admin_kb.center_info_menu(info_items),
    )


# --- admin:info_edit:{key} ------------------------------------------


@router.callback_query(F.data.startswith("admin:info_edit:"))
async def admin_info_edit_start(callback: CallbackQuery, state: FSMContext) -> None:
    """Ask for new value for a center info field."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()

    parts = callback.data.split(":")
    info_key = parts[2]

    # Show current value
    async with get_session() as session:
        result = await session.execute(
            select(CenterInfo).where(CenterInfo.key == info_key)
        )
        item = result.scalar_one_or_none()

    current_val = "N/A"
    if item:
        current_val = item.value_en or item.value_ar or "N/A"
        if len(current_val) > 200:
            current_val = current_val[:200] + "..."

    await state.set_state(States.ADMIN_EDIT_CENTER_INFO)
    await state.update_data(info_key=info_key)

    await callback.message.edit_text(
        f"&#9999;&#65039; <b>Edit: {info_key.replace('_', ' ').title()}</b>\n\n"
        f"Current value:\n{current_val}\n\n"
        "Send the new value in this format:\n"
        "<code>English value|Arabic value</code>\n\n"
        "Or send just one value (will be set for both languages).",
        parse_mode="HTML",
        reply_markup=_back_to_panel(),
    )


@router.message(StateFilter(States.ADMIN_EDIT_CENTER_INFO), F.text)
async def admin_info_edit_save(message: Message, state: FSMContext) -> None:
    """Save the edited center info value."""
    if not is_admin(message.from_user.id):
        return

    data = await state.get_data()
    info_key = data["info_key"]
    text = message.text.strip()

    if "|" in text:
        parts = text.split("|", 1)
        val_en = parts[0].strip()
        val_ar = parts[1].strip()
    else:
        val_en = text
        val_ar = text

    async with get_session() as session:
        result = await session.execute(
            select(CenterInfo).where(CenterInfo.key == info_key)
        )
        item = result.scalar_one_or_none()
        if item:
            item.value_en = val_en
            item.value_ar = val_ar
        else:
            session.add(CenterInfo(
                key=info_key,
                value_en=val_en,
                value_ar=val_ar,
            ))
        await session.commit()

    await log_admin_action(
        admin_id=message.from_user.id,
        action="edit_center_info",
        target_type="center_info",
        target_id=info_key,
        details=f"Updated {info_key}",
    )
    await state.clear()

    await message.answer(
        f"&#9989; <b>{info_key.replace('_', ' ').title()}</b> updated.",
        parse_mode="HTML",
        reply_markup=_back_to_panel(),
    )


# ===================================================================
# 10. Working Hours Management
# ===================================================================


# --- admin:content_hours --------------------------------------------


@router.callback_query(F.data == "admin:content_hours")
async def admin_content_hours(callback: CallbackQuery) -> None:
    """Show current working hours with edit option."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()

    async with get_session() as session:
        result = await session.execute(
            select(WorkingHours)
            .where(WorkingHours.is_exception.is_(False))
            .order_by(WorkingHours.day_of_week)
        )
        hours = result.scalars().all()

    if not hours:
        # Create default hours if none exist
        hours = []
        for d in range(7):
            hours.append(WorkingHours(
                day_of_week=d,
                is_working=True if d < 6 else False,  # Mon-Sat
                start_time="10:00",
                end_time="22:00",
            ))

    hours_list = [
        {"day": h.day_of_week, "open": h.start_time, "close": h.end_time, "is_working": h.is_working}
        for h in hours
    ]

    text = "&#128336; <b>Working Hours</b>\n\n"
    for h in hours_list:
        day_name = Weekdays.EN_FULL.get(h["day"], f"Day {h['day']}")
        if h["is_working"]:
            text += f"  {day_name}: {h['open']} — {h['close']}\n"
        else:
            text += f"  {day_name}: &#128683; Closed\n"

    await callback.message.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=admin_kb.working_hours_display(hours_list),
    )


# --- admin:hours_edit -----------------------------------------------


@router.callback_query(F.data == "admin:hours_edit")
async def admin_hours_edit_start(callback: CallbackQuery, state: FSMContext) -> None:
    """Start editing working hours — show format instructions."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()

    await state.set_state(States.ADMIN_EDIT_WORKING_HOURS)

    await callback.message.edit_text(
        "&#128336; <b>Edit Working Hours</b>\n\n"
        "Send working hours as a JSON object. Each day is a key (0=Mon to 6=Sun).\n\n"
        "Format:\n"
        "<pre>{\n"
        '  "0": {"is_working": true, "start": "10:00", "end": "22:00"},\n'
        '  "1": {"is_working": true, "start": "10:00", "end": "22:00"},\n'
        '  "5": {"is_working": true, "start": "10:00", "end": "00:00"},\n'
        '  "6": {"is_working": false}\n'
        "}</pre>\n\n"
        "Days not included will keep their current values.\n"
        "Send <code>reset</code> to reset to default Mon-Sat 10:00-22:00.",
        parse_mode="HTML",
        reply_markup=_back_to_panel(),
    )


@router.message(StateFilter(States.ADMIN_EDIT_WORKING_HOURS), F.text)
async def admin_hours_edit_save(message: Message, state: FSMContext) -> None:
    """Save the edited working hours."""
    if not is_admin(message.from_user.id):
        return

    text = message.text.strip()

    if text.lower() == "reset":
        # Reset to defaults
        defaults = {
            0: ("10:00", "22:00"),
            1: ("10:00", "22:00"),
            2: ("10:00", "22:00"),
            3: ("10:00", "22:00"),
            4: ("10:00", "22:00"),
            5: ("10:00", "00:00"),
            6: None,  # Closed
        }

        async with get_session() as session:
            for day_num, times in defaults.items():
                result = await session.execute(
                    select(WorkingHours).where(
                        WorkingHours.day_of_week == day_num,
                        WorkingHours.is_exception.is_(False),
                    )
                )
                wh = result.scalar_one_or_none()
                if wh is None:
                    if times:
                        session.add(WorkingHours(
                            day_of_week=day_num,
                            is_working=True,
                            start_time=times[0],
                            end_time=times[1],
                        ))
                    else:
                        session.add(WorkingHours(
                            day_of_week=day_num,
                            is_working=False,
                            start_time="00:00",
                            end_time="00:00",
                        ))
                else:
                    if times:
                        wh.is_working = True
                        wh.start_time = times[0]
                        wh.end_time = times[1]
                    else:
                        wh.is_working = False
            await session.commit()

        await log_admin_action(
            admin_id=message.from_user.id,
            action="reset_working_hours",
            target_type="working_hours",
        )
        await state.clear()
        await message.answer(
            "&#9989; Working hours reset to defaults.",
            parse_mode="HTML",
            reply_markup=_back_to_panel(),
        )
        return

    try:
        hours_data = json.loads(text)
        if not isinstance(hours_data, dict):
            raise ValueError("Must be a JSON object")
    except (json.JSONDecodeError, ValueError) as e:
        await message.answer(f"&#9888;&#65039; Invalid JSON: {e}\n\nPlease send valid JSON or <code>reset</code>:")
        return

    async with get_session() as session:
        for day_str, day_info in hours_data.items():
            try:
                day_num = int(day_str)
                if not 0 <= day_num <= 6:
                    continue
            except ValueError:
                continue

            if not isinstance(day_info, dict):
                continue

            result = await session.execute(
                select(WorkingHours).where(
                    WorkingHours.day_of_week == day_num,
                    WorkingHours.is_exception.is_(False),
                )
            )
            wh = result.scalar_one_or_none()
            if wh is None:
                wh = WorkingHours(day_of_week=day_num, is_exception=False)
                session.add(wh)

            wh.is_working = day_info.get("is_working", True)
            wh.start_time = day_info.get("start", "10:00")
            wh.end_time = day_info.get("end", "22:00")

        await session.commit()

    await log_admin_action(
        admin_id=message.from_user.id,
        action="edit_working_hours",
        target_type="working_hours",
        details=json.dumps(hours_data),
    )
    await state.clear()

    await message.answer(
        "&#9989; Working hours updated.",
        parse_mode="HTML",
        reply_markup=_back_to_panel(),
    )


# ===================================================================
# 11. PIN Change (with old PIN verification)
# ===================================================================


# --- admin:change_pin ------------------------------------------------


@router.callback_query(F.data == "admin:change_pin")
async def admin_change_pin_start(callback: CallbackQuery, state: FSMContext) -> None:
    """Initiate PIN change — ask for OLD PIN first."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()

    await state.set_state(States.ADMIN_CHANGE_PIN_VERIFY_OLD)

    await callback.message.edit_text(
        "&#128273; <b>Change Admin PIN</b>\n\n"
        "&#128274; Step 1: Enter your <b>current</b> PIN to verify your identity.",
        parse_mode="HTML",
        reply_markup=admin_kb.pin_setup(),
    )


# --- admin:pin_old (re-prompt for old PIN) --------------------------


@router.callback_query(F.data == "admin:pin_old")
async def admin_pin_old_callback(callback: CallbackQuery) -> None:
    """Re-prompt for old PIN (button from pin_setup keyboard)."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()
    # Just re-send the same message — the FSM state is already set
    await callback.message.edit_text(
        "&#128273; <b>Change Admin PIN</b>\n\n"
        "&#128274; Step 1: Enter your <b>current</b> PIN to verify your identity.",
        parse_mode="HTML",
        reply_markup=admin_kb.pin_setup(),
    )


# --- FSM: admin:pin_verify_old --------------------------------------


@router.message(StateFilter(States.ADMIN_CHANGE_PIN_VERIFY_OLD), F.text)
async def admin_pin_verify_old(message: Message, state: FSMContext) -> None:
    """Verify the old PIN, then ask for the new one."""
    if not is_admin(message.from_user.id):
        return

    entered = message.text.strip()

    if not validate_pin(entered):
        await message.answer(
            "&#10060; Invalid PIN format.\nPIN must be exactly 4 digits. Try again:"
        )
        return

    stored = await get_admin_pin()
    if entered != stored:
        await message.answer(
            "&#10060; Incorrect PIN.\nThe PIN you entered does not match the current PIN.\n\nPlease try again:"
        )
        return

    # Old PIN verified — move to new PIN entry
    await state.set_state(States.ADMIN_CHANGE_PIN_ENTER_NEW)

    await message.answer(
        "&#9989; Old PIN verified.\n\n"
        "&#128273; Step 2: Enter your <b>new</b> 4-digit PIN:",
        parse_mode="HTML",
        reply_markup=admin_kb.pin_new_entry(),
    )


# --- admin:pin_new (re-prompt for new PIN) --------------------------


@router.callback_query(F.data == "admin:pin_new")
async def admin_pin_new_callback(callback: CallbackQuery) -> None:
    """Re-prompt for new PIN (button from pin_new_entry keyboard)."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()
    await callback.message.edit_text(
        "&#9989; Old PIN verified.\n\n"
        "&#128273; Step 2: Enter your <b>new</b> 4-digit PIN:",
        parse_mode="HTML",
        reply_markup=admin_kb.pin_new_entry(),
    )


# --- FSM: admin:pin_enter_new ---------------------------------------


@router.message(StateFilter(States.ADMIN_CHANGE_PIN_ENTER_NEW), F.text)
async def admin_pin_enter_new(message: Message, state: FSMContext) -> None:
    """Validate and save the new PIN."""
    if not is_admin(message.from_user.id):
        return

    new_pin = message.text.strip()

    if not validate_pin(new_pin):
        await message.answer(
            "&#10060; Invalid PIN format.\nPIN must be exactly 4 digits. Try again:"
        )
        return

    # Don't allow same PIN as current
    stored = await get_admin_pin()
    if new_pin == stored:
        await message.answer(
            "&#9888;&#65039; New PIN must be different from the current PIN. Try again:"
        )
        return

    await set_admin_pin(new_pin)

    await log_admin_action(
        admin_id=message.from_user.id,
        action="change_pin",
        details="Admin PIN changed",
    )
    await state.clear()

    await message.answer(
        "&#9989; <b>PIN changed successfully!</b>\n\n"
        "Your new admin PIN is now active.",
        parse_mode="HTML",
        reply_markup=admin_kb.back_to_panel(),
    )


# ===================================================================
# 12. Language Switching
# ===================================================================


# --- admin:language (menu) ------------------------------------------


@router.callback_query(F.data == "admin:language")
async def admin_language_menu(callback: CallbackQuery) -> None:
    """Show language selection menu."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()
    await callback.message.edit_text(
        "&#127760; <b>Admin Panel Language</b>\n\n"
        "Select the display language for the admin panel:",
        parse_mode="HTML",
        reply_markup=admin_kb.language_menu(),
    )


# --- admin:lang_en --------------------------------------------------


@router.callback_query(F.data == "admin:lang_en")
async def admin_lang_en(callback: CallbackQuery) -> None:
    """Switch admin panel to English."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()
    global admin_kb
    admin_kb = AdminKeyboards("en")
    await callback.message.edit_text(
        "&#127760; Language set to <b>English</b>.",
        parse_mode="HTML",
        reply_markup=admin_kb.back_to_panel(),
    )


# --- admin:lang_ar --------------------------------------------------


@router.callback_query(F.data == "admin:lang_ar")
async def admin_lang_ar(callback: CallbackQuery) -> None:
    """Switch admin panel to Arabic."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()
    global admin_kb
    admin_kb = AdminKeyboards("ar")
    await callback.message.edit_text(
        "&#127760; تم تغيير اللغة إلى <b>العربية</b>.",
        parse_mode="HTML",
        reply_markup=admin_kb.back_to_panel(),
    )


# ===================================================================
# 13. Email Template Management
# ===================================================================


# --- admin:email_templates ------------------------------------------


@router.callback_query(F.data == "admin:email_templates")
async def admin_email_templates(callback: CallbackQuery) -> None:
    """List all email templates with edit buttons."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()

    async with get_session() as session:
        result = await session.execute(
            select(EmailTemplate).order_by(EmailTemplate.template_key)
        )
        templates = result.scalars().all()

    if not templates:
        await callback.message.edit_text(
            "&#128231; <b>Email Templates</b>\n\nNo templates found.",
            parse_mode="HTML",
            reply_markup=_back_to_panel(),
        )
        return

    templates_list = [
        {"key": t.template_key, "name": t.subject_en}
        for t in templates
    ]

    text = "&#128231; <b>Email Templates</b>\n\n"
    for t in templates_list:
        text += f"&#128196; {t['name']} (<code>{t['key']}</code>)\n"

    await callback.message.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=admin_kb.email_templates_list(templates_list),
    )


# --- admin:email_edit:{template_key} --------------------------------


@router.callback_query(F.data.startswith("admin:email_edit:"))
async def admin_email_edit_start(callback: CallbackQuery, state: FSMContext) -> None:
    """Show current template and ask for new content."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()

    parts = callback.data.split(":")
    template_key = parts[2]

    async with get_session() as session:
        result = await session.execute(
            select(EmailTemplate).where(EmailTemplate.template_key == template_key)
        )
        template = result.scalar_one_or_none()

    if template is None:
        await callback.message.edit_text(
            "&#9888;&#65039; Template not found.",
            parse_mode="HTML",
            reply_markup=_back_to_panel(),
        )
        return

    await state.set_state(States.ADMIN_EDIT_EMAIL_TEMPLATE)
    await state.update_data(template_key=template_key)

    current_subject = template.subject_en
    current_body = template.body_html
    if len(current_body) > 300:
        current_body = current_body[:300] + "..."

    await callback.message.edit_text(
        f"&#128231; <b>Edit Template: {template_key}</b>\n\n"
        f"&#11045; Subject: {current_subject}\n"
        f"&#11045; Category: {template.category}\n"
        f"&#11045; Active: {'&#128994; Yes' if template.is_active else '&#128308; No'}\n\n"
        f"&#11045; Body (preview):\n<pre>{current_body}</pre>\n\n"
        "Send the <b>new HTML body</b> for this template.\n"
        "Use <code>cancel</code> to abort.",
        parse_mode="HTML",
        reply_markup=_back_to_panel(),
    )


@router.message(StateFilter(States.ADMIN_EDIT_EMAIL_TEMPLATE), F.text)
async def admin_email_edit_save(message: Message, state: FSMContext) -> None:
    """Save the edited email template body."""
    if not is_admin(message.from_user.id):
        return

    text = message.text.strip()

    if text.lower() == "cancel":
        await state.clear()
        await message.answer(
            "&#8617;&#65039; Template edit cancelled.",
            parse_mode="HTML",
            reply_markup=_back_to_panel(),
        )
        return

    data = await state.get_data()
    template_key = data["template_key"]

    async with get_session() as session:
        result = await session.execute(
            select(EmailTemplate).where(EmailTemplate.template_key == template_key)
        )
        template = result.scalar_one_or_none()
        if template is None:
            await state.clear()
            await message.answer("&#9888;&#65039; Template not found.", reply_markup=_back_to_panel())
            return

        template.body_html = text
        await session.commit()

    await log_admin_action(
        admin_id=message.from_user.id,
        action="edit_email_template",
        target_type="email_template",
        target_id=template_key,
        details=f"Updated HTML body ({len(text)} chars)",
    )
    await state.clear()

    await message.answer(
        f"&#9989; Template <b>{template_key}</b> updated.",
        parse_mode="HTML",
        reply_markup=_back_to_panel(),
    )


# ===================================================================
# 14. Broadcast
# ===================================================================


# --- admin:broadcast ------------------------------------------------


@router.callback_query(F.data == "admin:broadcast")
async def admin_broadcast_start(callback: CallbackQuery, state: FSMContext) -> None:
    """Start the broadcast flow — ask for message text."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()

    await state.set_state(States.ADMIN_BROADCAST_TEXT)

    await callback.message.edit_text(
        "&#128226; <b>Send Broadcast</b>\n\n"
        "Enter the message you want to send to all active users.\n\n"
        "<b>Tip:</b> You can use HTML formatting.\n"
        "Send <code>cancel</code> to abort.",
        parse_mode="HTML",
        reply_markup=_back_to_panel(),
    )


@router.message(StateFilter(States.ADMIN_BROADCAST_TEXT), F.text)
async def admin_broadcast_text(message: Message, state: FSMContext) -> None:
    """Preview the broadcast and ask for confirmation."""
    if not is_admin(message.from_user.id):
        return

    text = message.text.strip()

    if text.lower() == "cancel":
        await state.clear()
        await message.answer(
            "&#8617;&#65039; Broadcast cancelled.",
            parse_mode="HTML",
            reply_markup=_back_to_panel(),
        )
        return

    if len(text) < 5:
        await message.answer("&#9888;&#65039; Message is too short (min 5 chars). Try again:")
        return

    # Count target users
    async with get_session() as session:
        r = await session.execute(
            select(func.count(User.id)).where(User.is_active.is_(True))
        )
        target_count = r.scalar_one()

    await state.update_data(broadcast_text=text, target_count=target_count)
    await state.set_state(States.ADMIN_BROADCAST_CONFIRM)

    preview = text if len(text) <= 400 else text[:400] + "..."

    await message.answer(
        f"&#128226; <b>Broadcast Preview</b>\n\n"
        f"&#128101; Target: <b>{target_count}</b> active users\n\n"
        f"<i>Message:</i>\n{preview}\n\n"
        f"{'&#9888;&#65039; Message was truncated for preview.' if len(text) > 400 else ''}\n\n"
        "Send this broadcast?",
        parse_mode="HTML",
        reply_markup=admin_kb.confirm_action(
            yes_data="admin:broadcast_confirm_yes",
            no_data="admin:broadcast_confirm_no",
        ),
    )


@router.callback_query(F.data == "admin:broadcast_confirm_yes")
async def admin_broadcast_confirm_yes(callback: CallbackQuery, state: FSMContext) -> None:
    """Execute the broadcast."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer("Sending broadcast...")

    data = await state.get_data()
    text = data["broadcast_text"]
    await state.clear()

    sent = 0
    failed = 0

    async with get_session() as session:
        result = await session.execute(
            select(User).where(User.is_active.is_(True))
        )
        users = result.scalars().all()

    for user in users:
        try:
            await callback.bot.send_message(
                chat_id=user.telegram_id,
                text=text,
                parse_mode="HTML",
            )
            sent += 1
        except Exception:
            failed += 1

    await log_admin_action(
        admin_id=callback.from_user.id,
        action="broadcast",
        details=f"sent={sent}, failed={failed}, text_len={len(text)}",
    )

    await callback.message.edit_text(
        "&#128226; <b>Broadcast Complete</b>\n\n"
        f"&#9989; Sent: <b>{sent}</b>\n"
        f"&#10060; Failed: <b>{failed}</b>",
        parse_mode="HTML",
        reply_markup=_back_to_panel(),
    )


@router.callback_query(F.data == "admin:broadcast_confirm_no")
async def admin_broadcast_confirm_no(callback: CallbackQuery, state: FSMContext) -> None:
    """Cancel the broadcast."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()
    await state.clear()
    await callback.message.edit_text(
        "&#128226; Broadcast cancelled.",
        parse_mode="HTML",
        reply_markup=_back_to_panel(),
    )


# ===================================================================
# 15. Exports
# ===================================================================


# --- admin:exports --------------------------------------------------


@router.callback_query(F.data == "admin:exports")
async def admin_exports(callback: CallbackQuery) -> None:
    """Show export sub-menu."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()
    await callback.message.edit_text(
        "&#128229; <b>Export Data</b>\n\n"
        "Select what you'd like to export as CSV:",
        parse_mode="HTML",
        reply_markup=admin_kb.export_menu(),
    )


# --- admin:export_users ---------------------------------------------


@router.callback_query(F.data == "admin:export_users")
async def admin_export_users(callback: CallbackQuery) -> None:
    """Generate and send users CSV."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer("Generating users CSV...")

    try:
        filepath = await ExportService.export_users_csv()
        doc = FSInputFile(filepath, filename="users_export.csv")
        await callback.message.answer_document(
            document=doc,
            caption="&#128101; <b>Users Export</b>\n\nCSV file with all user data.",
            parse_mode="HTML",
        )
        await log_admin_action(
            admin_id=callback.from_user.id,
            action="export_users",
        )
    except Exception as exc:
        logger.error("Export users failed: {}", exc)
        await callback.message.answer(
            f"&#10060; Export failed: {exc}",
            parse_mode="HTML",
        )


# --- admin:export_bookings ------------------------------------------


@router.callback_query(F.data == "admin:export_bookings")
async def admin_export_bookings(callback: CallbackQuery) -> None:
    """Generate and send bookings CSV."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer("Generating bookings CSV...")

    try:
        filepath = await ExportService.export_appointments_csv()
        doc = FSInputFile(filepath, filename="appointments_export.csv")
        await callback.message.answer_document(
            document=doc,
            caption="&#128203; <b>Appointments Export</b>\n\nCSV file with all booking data.",
            parse_mode="HTML",
        )
        await log_admin_action(
            admin_id=callback.from_user.id,
            action="export_bookings",
        )
    except Exception as exc:
        logger.error("Export bookings failed: {}", exc)
        await callback.message.answer(
            f"&#10060; Export failed: {exc}",
            parse_mode="HTML",
        )


# --- admin:export_revenue -------------------------------------------


@router.callback_query(F.data == "admin:export_revenue")
async def admin_export_revenue(callback: CallbackQuery) -> None:
    """Generate and send revenue CSV."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer("Generating revenue report...")

    try:
        filepath = await ExportService.export_report_csv()
        doc = FSInputFile(filepath, filename="revenue_report.csv")
        await callback.message.answer_document(
            document=doc,
            caption="&#128200; <b>Revenue Report</b>\n\nCSV file with analytics data.",
            parse_mode="HTML",
        )
        await log_admin_action(
            admin_id=callback.from_user.id,
            action="export_revenue",
        )
    except Exception as exc:
        logger.error("Export revenue failed: {}", exc)
        await callback.message.answer(
            f"&#10060; Export failed: {exc}",
            parse_mode="HTML",
        )


# ===================================================================
# 16. Settings
# ===================================================================


# --- admin:settings -------------------------------------------------


@router.callback_query(F.data == "admin:settings")
async def admin_settings(callback: CallbackQuery) -> None:
    """Show current settings with edit options."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return
    await callback.answer()

    async with get_session() as session:
        result = await session.execute(
            select(AdminSettings).order_by(AdminSettings.key)
        )
        settings = result.scalars().all()

    if not settings:
        await callback.message.edit_text(
            "&#9881;&#65039; <b>Settings</b>\n\nNo settings found in the database.",
            parse_mode="HTML",
            reply_markup=_back_to_panel(),
        )
        return

    text = "&#9881;&#65039; <b>Bot Settings</b>\n\n"
    for s in settings:
        val = str(s.value) if s.value is not None else "N/A"
        if len(val) > 80:
            val = val[:80] + "..."
        updated = s.updated_at.strftime("%Y-%m-%d %H:%M") if s.updated_at else "N/A"
        text += f"&#11045; <b>{s.key}</b>: {val}\n"
        text += f"    <i>Updated: {updated}</i>\n"

    await callback.message.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=_back_to_panel(),
    )


# ===================================================================
# 17. Legacy Redirects
# ===================================================================


# --- admin:booking_status:{ref}:{status} → admin:bk_status:  --------


@router.callback_query(F.data.startswith("admin:booking_status:"))
async def admin_legacy_booking_status(callback: CallbackQuery) -> None:
    """Redirect old-style ``admin:booking_status:`` callbacks to ``admin:bk_status:``."""
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return

    # Rewrite the callback data and re-dispatch
    parts = callback.data.split(":")
    # admin:booking_status:{ref}:{status} → admin:bk_status:{ref}:{status}
    if len(parts) >= 4:
        new_data = f"admin:bk_status:{parts[2]}:{parts[3]}"
        callback.data = new_data
        await admin_bk_status(callback)
    else:
        await callback.answer("Invalid callback data.", show_alert=True)


# ===================================================================
# 18. Catch-all for unmatched admin: callbacks
# ===================================================================


@router.callback_query(F.data.startswith("admin:"))
async def admin_fallback(callback: CallbackQuery) -> None:
    """Catch any ``admin:`` callback that wasn't matched by a more
    specific handler.  Shows an error message with a back button.

    This MUST be the LAST admin callback handler registered so that
    aiogram only reaches it when no other handler matched.
    """
    if not is_admin(callback.from_user.id):
        await callback.answer("Access denied", show_alert=True)
        return

    logger.warning(
        "Unmatched admin callback from user {}: {}",
        callback.from_user.id,
        callback.data,
    )

    await callback.answer()
    try:
        await callback.message.edit_text(
            "&#9888;&#65039; <b>Unknown Action</b>\n\n"
            f"The action <code>{callback.data}</code> is not recognized.\n\n"
            "Please return to the admin panel and try again.",
            parse_mode="HTML",
            reply_markup=_back_to_panel(),
        )
    except Exception:
        # If the message can't be edited (e.g. too old), send new
        await callback.message.answer(
            "&#9888;&#65039; <b>Unknown Action</b>\n\n"
            "Please return to the admin panel.",
            parse_mode="HTML",
            reply_markup=_back_to_panel(),
        )