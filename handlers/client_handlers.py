"""
Client-side handlers for RUS ELITE SPA Telegram Bot.

This is the MAIN CLIENT INTERACTION file containing ALL client-facing
handlers: onboarding, main menu, service browsing, full booking flow,
my bookings, profile management, FAQ, about, contact, location, and feedback.

Uses aiogram 3.x Router pattern with FSM states for multi-step flows.
All keyboards are InlineKeyboardMarkup -- no ReplyKeyboardMarkup is sent.
"""

from __future__ import annotations

import asyncio
import re
from datetime import date, datetime, time, timedelta
from typing import Optional

from aiogram import Router, F
from aiogram.filters import Command, CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import default_state
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
)
from loguru import logger
from sqlalchemy import select

from config import bot_config, get_all_services, get_service_price
from localization import get_templates
from localization.constants import States, Categories, CallbackPatterns
from database.db_setup import get_session
from database.models import (
    User, Booking, Service, Expert, FAQ, CenterInfo, BookingStatus,
)
from services.user_service import UserService
from services.booking_service import BookingService
from services.email_service import EmailService
from keyboards.client_kb import ClientKeyboards
from security.validators import validate_name
from utils.helpers import (
    format_price,
    format_date,
    format_time,
    format_duration,
    is_working_day,
    get_dubai_now,
    truncate_text,
)

router = Router()


# ===================================================================
# Internal Helpers
# ===================================================================


async def get_user_safe(
    event: Message | CallbackQuery,
) -> tuple[User | None, str, object, ClientKeyboards]:
    """Fetch user from DB and return (user, lang, templates, keyboards).

    Returns (None, "en", Templates("en"), ClientKeyboards("en")) when the
    user does not exist yet (e.g. before /start creates the record).
    """
    tg_id = event.from_user.id if event.from_user else 0
    async with get_session() as session:
        user = await UserService.get_by_telegram_id(session, tg_id)
    if user is None:
        lang = bot_config.DEFAULT_LANGUAGE
        return None, lang, get_templates(lang), ClientKeyboards(lang)
    lang = user.language or bot_config.DEFAULT_LANGUAGE
    return user, lang, get_templates(lang), ClientKeyboards(lang)


def _get_service_by_key(service_key: str) -> dict | None:
    """Return a service config dict by its key, or None."""
    return get_all_services().get(service_key)


def _parse_duration_minutes(duration_val: str | int) -> int:
    """Parse a duration value (str or int) into integer minutes."""
    try:
        return int(duration_val)
    except (ValueError, TypeError):
        return 60


def _generate_iso_dates(days_ahead: int = 14) -> list[str]:
    """Return ISO date strings (YYYY-MM-DD) for upcoming working days."""
    today = get_dubai_now().date()
    dates: list[str] = []
    for i in range(1, days_ahead + 1):
        d = today + timedelta(days=i)
        if is_working_day(d):
            dates.append(d.isoformat())
    return dates


def _build_service_price_line(svc: dict, lang: str) -> str:
    """Build a human-readable price summary for a service."""
    lines: list[str] = []
    prices: dict = svc.get("prices", {})
    for dur_min in sorted(prices.keys(), key=lambda x: int(x)):
        price = prices[dur_min]
        dur_label = format_duration(int(dur_min), lang=lang)
        tax_note = ""
        if svc.get("includes_tax"):
            tax_note = " *" if lang == "en" else " *"
        lines.append(f"  • {dur_label} — {format_price(price, lang=lang)}{tax_note}")
    return "\n".join(lines)


def _status_display(status_val: str, t) -> str:
    """Return a localized status string."""
    mapping = {
        "pending": t.STATUS_PENDING,
        "confirmed": t.STATUS_CONFIRMED,
        "in_progress": t.STATUS_IN_PROGRESS,
        "completed": t.STATUS_COMPLETED,
        "cancelled": t.STATUS_CANCELLED,
        "no_show": "❓ No Show",
    }
    return mapping.get(status_val, status_val)


async def _edit_msg(
    callback: CallbackQuery,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> None:
    """Safely edit a callback query message."""
    try:
        await callback.message.edit_text(
            text=text,
            reply_markup=reply_markup,
        )
    except Exception:
        try:
            await callback.message.answer(
                text=text,
                reply_markup=reply_markup,
            )
        except Exception:
            logger.warning("Failed to edit/answer message for user {}", callback.from_user.id)


# ===================================================================
# View helpers -- each edits the message in-place with the right view
# ===================================================================


async def _show_main_menu(callback: CallbackQuery, user: User, lang: str, t, kb: ClientKeyboards) -> None:
    """Edit the message to show the main menu."""
    name = user.full_name or "Guest"
    text = t.MAIN_MENU.format(name=name)
    await _edit_msg(callback, text, kb.inline_main_menu(show_home=False))


async def _show_service_categories(callback: CallbackQuery, lang: str, t, kb: ClientKeyboards) -> None:
    """Edit the message to show service categories."""
    await _edit_msg(callback, t.SERVICES_CHOOSE_CATEGORY, kb.services_categories())


async def _show_my_bookings(callback: CallbackQuery, user: User, lang: str, t, kb: ClientKeyboards) -> None:
    """Edit the message to show the user's bookings."""
    async with get_session() as session:
        bookings = await BookingService.get_user_bookings(session, user.id, include_completed=False)

    if not bookings:
        await _edit_msg(callback, t.NO_BOOKINGS, kb.back_button(CallbackPatterns.MENU_HOME))
        return

    booking_dicts: list[dict] = []
    for b in bookings:
        booking_dicts.append({
            "ref": b.booking_ref,
            "date": format_date(b.booking_date, lang=lang),
            "time": format_time(b.booking_time, lang=lang),
        })

    text = t.MY_BOOKINGS_TITLE
    markup = kb.my_bookings_list(booking_dicts)
    await _edit_msg(callback, text, markup)


async def _show_profile(callback: CallbackQuery, user: User, lang: str, t, kb: ClientKeyboards) -> None:
    """Edit the message to show the user's profile."""
    lang_display = "English" if lang == "en" else "العربية"
    member_since = user.member_since.strftime("%Y-%m-%d") if user.member_since else "N/A"
    text = t.PROFILE_INFO.format(
        name=user.full_name or "—",
        phone=user.phone or "—",
        email=user.email or "—",
        language=lang_display,
        visits=user.total_visits,
        referral_code=user.referral_code or "—",
        member_since=member_since,
    )
    await _edit_msg(callback, text, kb.profile_menu())


async def _show_about(callback: CallbackQuery, lang: str, t, kb: ClientKeyboards) -> None:
    """Edit the message to show about center info."""
    # Try to get dynamic content from CenterInfo table first
    about_text = t.ABOUT_TEXT
    try:
        async with get_session() as session:
            result = await session.execute(
                select(CenterInfo).where(CenterInfo.key == "about")
            )
            info = result.scalar_one_or_none()
            if info and (info.value_en or info.value_ar):
                about_text = info.value_ar if lang == "ar" else info.value_en
    except Exception:
        pass

    await _edit_msg(callback, about_text, kb.back_button(CallbackPatterns.MENU_HOME))


async def _show_faq_list(callback: CallbackQuery, lang: str, t, kb: ClientKeyboards) -> None:
    """Edit the message to show FAQ list with question TEXT on buttons."""
    faq_dicts: list[dict] = []
    try:
        async with get_session() as session:
            result = await session.execute(
                select(FAQ)
                .where(FAQ.is_active.is_(True))
                .order_by(FAQ.sort_order, FAQ.id)
            )
            faqs = result.scalars().all()
            for faq in faqs:
                faq_dicts.append({
                    "id": faq.id,
                    "question_en": faq.question_en,
                    "question_ar": faq.question_ar or faq.question_en,
                })
    except Exception as exc:
        logger.warning("Error loading FAQs: {}", exc)

    if not faq_dicts:
        await _edit_msg(
            callback,
            t.FAQ_TITLE + "\n\n" + ("No FAQs available yet." if lang == "en" else "لا توجد أسئلة شائعة بعد."),
            kb.back_button(CallbackPatterns.MENU_HOME),
        )
        return

    await _edit_msg(callback, t.FAQ_TITLE, kb.faq_list(faq_dicts))


async def _show_contact(callback: CallbackQuery, lang: str, t, kb: ClientKeyboards) -> None:
    """Edit the message to show contact information."""
    address = bot_config.SPA_ADDRESS if lang == "en" else bot_config.SPA_ADDRESS_ar
    phone = bot_config.SPA_PHONE
    whatsapp = bot_config.BUSINESS_CONFIG.get("whatsapp", phone)
    website = bot_config.SPA_WEBSITE

    # Build working hours string
    wh_start = bot_config.WORKING_HOURS_START
    wh_end = bot_config.WORKING_HOURS_END
    if wh_end == "00:00":
        wh_end_display = "12:00 AM" if lang == "en" else "12:00 ص"
    else:
        try:
            h, m = map(int, wh_end.split(":"))
            end_t = time(hour=h, minute=m)
            wh_end_display = format_time(end_t, lang=lang)
        except Exception:
            wh_end_display = wh_end

    working_hours = f"10:00 AM – {wh_end_display}" if lang == "en" else f"10:00 ص – {wh_end_display}"

    text = t.CONTACT_INFO.format(
        address=address,
        phone=phone,
        whatsapp=whatsapp or phone,
        website=website,
        working_hours=working_hours,
    )
    await _edit_msg(callback, text, kb.contact_buttons())


async def _show_location(callback: CallbackQuery, lang: str, t, kb: ClientKeyboards) -> None:
    """Edit the message to show location with map info."""
    address = bot_config.SPA_ADDRESS if lang == "en" else bot_config.SPA_ADDRESS_ar
    lat = bot_config.SPA_LOCATION_LAT
    lon = bot_config.SPA_LOCATION_LON

    if lang == "ar":
        text = (
            f"📍 موقعنا\n\n"
            f"🔹 {address}\n\n"
            f"🌐 الإحداثيات:\n"
            f"   {lat}, {lon}"
        )
    else:
        text = (
            f"📍 Our Location\n\n"
            f"🔹 {address}\n\n"
            f"🌐 Coordinates:\n"
            f"   {lat}, {lon}"
        )

    await _edit_msg(callback, text, kb.location_menu())


# ===================================================================
# Slot generation (properly accounts for duration & existing bookings)
# ===================================================================


async def _get_available_slots(
    booking_date: date,
    duration_minutes: int,
    service_key: str = "",
) -> list[str]:
    """Get available time slots for a given date and service duration.

    Uses 30-minute intervals.  Filters out slots that would overlap with
    existing active bookings.
    """
    if not is_working_day(booking_date):
        return []

    # Parse working hours from config
    try:
        start_parts = bot_config.WORKING_HOURS_START.split(":")
        end_parts = bot_config.WORKING_HOURS_END.split(":")
        start_min = int(start_parts[0]) * 60 + int(start_parts[1])
        end_min = int(end_parts[0]) * 60 + int(end_parts[1])
    except (ValueError, IndexError):
        start_min = 10 * 60
        end_min = 24 * 60

    if end_min == 0:
        end_min = 24 * 60

    # Fetch existing active bookings for this date
    async with get_session() as session:
        result = await session.execute(
            select(Booking).where(
                Booking.booking_date == booking_date,
                Booking.status.in_([
                    BookingStatus.pending,
                    BookingStatus.confirmed,
                    BookingStatus.in_progress,
                ]),
            )
        )
        existing = result.scalars().all()

    # Build busy ranges as (start_minutes, end_minutes)
    busy_ranges: list[tuple[int, int]] = []
    for b in existing:
        b_start = b.booking_time.hour * 60 + b.booking_time.minute
        b_end = b_start + b.duration
        busy_ranges.append((b_start, b_end))

    # Generate 30-minute interval slots
    available: list[str] = []
    current = start_min
    slot_interval = 30

    while current + duration_minutes <= end_min:
        slot_end = current + duration_minutes
        overlap = False
        for busy_start, busy_end in busy_ranges:
            if current < busy_end and slot_end > busy_start:
                overlap = True
                break
        if not overlap:
            h = current // 60
            m = current % 60
            available.append(f"{h:02d}:{m:02d}")
        current += slot_interval

    return available


async def _send_booking_email(
    user: User,
    booking: Booking,
    service: Service | dict,
    expert_name: str,
    lang: str,
) -> None:
    """Send booking confirmation email in background (fire-and-forget)."""
    try:
        email_svc = EmailService()
        await email_svc.send_booking_confirmation(
            user=user,
            booking=booking,
            service=service,
            expert_name=expert_name,
            language=lang,
        )
    except Exception as exc:
        logger.warning("Failed to send booking email: {}", exc)


async def _send_cancellation_email(
    user: User,
    booking: Booking,
    service: Service | dict,
    lang: str,
) -> None:
    """Send cancellation confirmation email in background (fire-and-forget)."""
    try:
        email_svc = EmailService()
        await email_svc.send_cancellation_confirmation(
            user=user,
            booking=booking,
            service=service,
            language=lang,
        )
    except Exception as exc:
        logger.warning("Failed to send cancellation email: {}", exc)


# ===================================================================
# 1. /start command
# ===================================================================


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    """Handle /start -- get or create user, show language selection or main menu."""
    tg_id = message.from_user.id
    username = message.from_user.username
    is_admin = tg_id in bot_config.ADMIN_IDS

    async with get_session() as session:
        user = await UserService.get_by_telegram_id(session, tg_id)
        if user is None:
            # Create a new user (not yet onboarded)
            user = await UserService.create_user(
                session=session,
                telegram_id=tg_id,
                username=username,
                full_name=None,
                phone=None,
                email=None,
                language=bot_config.DEFAULT_LANGUAGE,
                is_admin=is_admin,
            )

    # Clear any leftover FSM state
    await state.clear()

    kb = ClientKeyboards(bot_config.DEFAULT_LANGUAGE)
    t = get_templates(bot_config.DEFAULT_LANGUAGE)

    if not user.onboarded:
        await message.answer(t.ONBOARD_SELECT_LANG, reply_markup=kb.language_select())
        return

    # Already onboarded -- load proper language
    lang = user.language or bot_config.DEFAULT_LANGUAGE
    kb = ClientKeyboards(lang)
    t = get_templates(lang)

    if is_admin:
        text = t.WELCOME_BACK.format(name=user.full_name or "Admin")
        text += "\n\n🔧 /admin — Admin Panel"
        await message.answer(text, reply_markup=kb.inline_main_menu(show_home=False))
    else:
        text = t.WELCOME_BACK.format(name=user.full_name or "Guest")
        await message.answer(text, reply_markup=kb.inline_main_menu(show_home=False))


# ===================================================================
# 2. Language selection
# ===================================================================


@router.callback_query(F.data.startswith("lang:"))
async def cb_language(callback: CallbackQuery, state: FSMContext) -> None:
    """Handle language selection (lang:en / lang:ar)."""
    parts = callback.data.split(":")
    if len(parts) != 2:
        await callback.answer()
        return
    selected_lang = parts[1]
    if selected_lang not in ("en", "ar"):
        await callback.answer()
        return

    tg_id = callback.from_user.id
    kb = ClientKeyboards(selected_lang)
    t = get_templates(selected_lang)

    async with get_session() as session:
        user = await UserService.get_by_telegram_id(session, tg_id)

        if user is None:
            # First-time user just selected a language -- create user
            user = await UserService.create_user(
                session=session,
                telegram_id=tg_id,
                username=callback.from_user.username,
                full_name=None,
                phone=None,
                email=None,
                language=selected_lang,
                is_admin=tg_id in bot_config.ADMIN_IDS,
            )
        else:
            await UserService.update_language(session, tg_id, selected_lang)

    await callback.answer()
    await state.clear()

    if not user.onboarded:
        # Continue onboarding -- ask for name
        await state.set_state(States.ONBOARD_NAME)
        await _edit_msg(callback, t.ONBOARD_ASK_NAME, kb.cancel_button())
    else:
        # Existing user -- show main menu in new language
        await _show_main_menu(callback, user, selected_lang, t, kb)


# ===================================================================
# 3. Onboarding flow
# ===================================================================


@router.message(States.ONBOARD_NAME)
async def onboard_name(message: Message, state: FSMContext) -> None:
    """Collect user's name during onboarding."""
    name = message.text.strip() if message.text else ""
    # Validate: at least 2 chars, letters/spaces/hyphens only
    if not validate_name(name):
        t = get_templates(bot_config.DEFAULT_LANGUAGE)
        kb = ClientKeyboards(bot_config.DEFAULT_LANGUAGE)
        await message.answer(t.ONBOARD_INVALID_NAME)
        return

    await state.update_data(onboard_name=name)
    await state.set_state(States.ONBOARD_PHONE)

    # Get language from user if already selected
    async with get_session() as session:
        user = await UserService.get_by_telegram_id(session, message.from_user.id)
    lang = user.language if user and user.language else bot_config.DEFAULT_LANGUAGE
    t = get_templates(lang)
    kb = ClientKeyboards(lang)

    await message.answer(
        t.ONBOARD_ASK_PHONE,
        reply_markup=kb.cancel_button(),
    )


@router.message(States.ONBOARD_PHONE)
async def onboard_phone(message: Message, state: FSMContext) -> None:
    """Collect user's phone number during onboarding."""
    phone = message.text.strip() if message.text else ""
    # Accept if message has a phone number from the share button
    if message.contact and message.contact.phone_number:
        phone = message.contact.phone_number

    # Normalize: keep only digits, +, spaces, hyphens, parens
    phone_clean = re.sub(r"[^\d+\-\s()]", "", phone)
    if len(phone_clean) < 7:
        t = get_templates(bot_config.DEFAULT_LANGUAGE)
        kb = ClientKeyboards(bot_config.DEFAULT_LANGUAGE)
        await message.answer(t.ONBOARD_INVALID_PHONE)
        return

    await state.update_data(onboard_phone=phone_clean)
    await state.set_state(States.ONBOARD_EMAIL)

    async with get_session() as session:
        user = await UserService.get_by_telegram_id(session, message.from_user.id)
    lang = user.language if user and user.language else bot_config.DEFAULT_LANGUAGE
    t = get_templates(lang)
    kb = ClientKeyboards(lang)

    await message.answer(
        t.ONBOARD_ASK_EMAIL,
        reply_markup=kb.cancel_button(),
    )


@router.message(States.ONBOARD_EMAIL)
async def onboard_email(message: Message, state: FSMContext) -> None:
    """Collect user's email during onboarding and complete registration."""
    email = (message.text or "").strip()

    # Basic email validation
    if email and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        t = get_templates(bot_config.DEFAULT_LANGUAGE)
        kb = ClientKeyboards(bot_config.DEFAULT_LANGUAGE)
        await message.answer(t.ONBOARD_INVALID_EMAIL)
        return

    if not email:
        email = None  # Email is optional

    data = await state.get_data()
    name = data.get("onboard_name", "")
    phone = data.get("onboard_phone", "")
    await state.clear()

    tg_id = message.from_user.id

    async with get_session() as session:
        user = await UserService.get_by_telegram_id(session, tg_id)
        if user:
            await UserService.complete_onboarding(
                session=session,
                user_id=user.id,
                full_name=name,
                phone=phone,
                email=email,
            )

    lang = user.language if user and user.language else bot_config.DEFAULT_LANGUAGE
    t = get_templates(lang)
    kb = ClientKeyboards(lang)

    # Send onboarding complete message
    text = t.ONBOARD_COMPLETE.format(name=name)
    await message.answer(text, reply_markup=kb.inline_main_menu(show_home=False))

    # Send welcome email in background
    if user and user.email:
        try:
            email_svc = EmailService()
            await email_svc.send_welcome(user=user, language=lang)
        except Exception as exc:
            logger.warning("Failed to send welcome email: {}", exc)


# ===================================================================
# 4. /help command
# ===================================================================


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    """Show help text in user's language."""
    _, lang, t, kb = await get_user_safe(message)

    if lang == "ar":
        help_text = (
            "📖 مساعدة البوت\n\n"
            "مرحباً بك في RUS ELITE SPA!\n\n"
            "🔹 💎 الخدمات والأسعار — تصفح علاجاتنا\n"
            "🔹 📅 حجز موعد — احجز موعدك القادم\n"
            "🔹 📋 مواعيدي — عرض وإدارة حجوزاتك\n"
            "🔹 👤 ملفي الشخصي — تحديث معلوماتك\n"
            "🔹 📍 موقعنا — اعثر علينا\n"
            "🔹 ❓ الأسئلة الشائعة — إجابات سريعة\n"
            "🔹 📞 اتصل بنا — تواصل معنا\n\n"
            "استخدم /start للعودة إلى القائمة الرئيسية."
        )
    else:
        help_text = (
            "📖 Bot Help\n\n"
            "Welcome to RUS ELITE SPA!\n\n"
            "🔹 💎 Services & Prices — Browse our treatments\n"
            "🔹 📅 Book Appointment — Schedule your next visit\n"
            "🔹 📋 My Bookings — View & manage your bookings\n"
            "🔹 👤 My Profile — Update your information\n"
            "🔹 📍 Our Location — Find us\n"
            "🔹 ❓ FAQ — Quick answers\n"
            "🔹 📞 Contact Us — Get in touch\n\n"
            "Use /start to return to the main menu."
        )

    await message.answer(help_text, reply_markup=kb.inline_main_menu(show_home=False))


# ===================================================================
# 5. Menu navigation callbacks
# ===================================================================


@router.callback_query(F.data == CallbackPatterns.MENU_HOME)
async def cb_menu_home(callback: CallbackQuery, state: FSMContext) -> None:
    """Show main menu."""
    await state.clear()
    user, lang, t, kb = await get_user_safe(callback)
    if user is None:
        await callback.answer("Please use /start first", show_alert=True)
        return
    await _show_main_menu(callback, user, lang, t, kb)
    await callback.answer()


@router.callback_query(F.data == CallbackPatterns.MENU_SERVICES)
async def cb_menu_services(callback: CallbackQuery) -> None:
    """Show service categories."""
    _, lang, t, kb = await get_user_safe(callback)
    await _show_service_categories(callback, lang, t, kb)
    await callback.answer()


@router.callback_query(F.data == CallbackPatterns.MENU_BOOK)
async def cb_menu_book(callback: CallbackQuery) -> None:
    """Book appointment -- show service categories."""
    _, lang, t, kb = await get_user_safe(callback)
    await _show_service_categories(callback, lang, t, kb)
    await callback.answer()


@router.callback_query(F.data == CallbackPatterns.MENU_MY_BOOKINGS)
async def cb_menu_my_bookings(callback: CallbackQuery) -> None:
    """Show user's bookings."""
    user, lang, t, kb = await get_user_safe(callback)
    if user is None:
        await callback.answer("Please use /start first", show_alert=True)
        return
    await _show_my_bookings(callback, user, lang, t, kb)
    await callback.answer()


@router.callback_query(F.data == CallbackPatterns.MENU_CANCEL_APPOINTMENT)
async def cb_menu_cancel(callback: CallbackQuery) -> None:
    """Cancel appointment -- alias for my bookings (shows cancellable ones)."""
    user, lang, t, kb = await get_user_safe(callback)
    if user is None:
        await callback.answer("Please use /start first", show_alert=True)
        return
    await _show_my_bookings(callback, user, lang, t, kb)
    await callback.answer()


@router.callback_query(F.data == CallbackPatterns.MENU_PROFILE)
async def cb_menu_profile(callback: CallbackQuery) -> None:
    """Show profile."""
    user, lang, t, kb = await get_user_safe(callback)
    if user is None:
        await callback.answer("Please use /start first", show_alert=True)
        return
    await _show_profile(callback, user, lang, t, kb)
    await callback.answer()


@router.callback_query(F.data == CallbackPatterns.MENU_ABOUT)
async def cb_menu_about(callback: CallbackQuery) -> None:
    """Show about center."""
    _, lang, t, kb = await get_user_safe(callback)
    await _show_about(callback, lang, t, kb)
    await callback.answer()


@router.callback_query(F.data == CallbackPatterns.MENU_FAQ)
async def cb_menu_faq(callback: CallbackQuery) -> None:
    """Show FAQ list with question TEXT on buttons."""
    _, lang, t, kb = await get_user_safe(callback)
    await _show_faq_list(callback, lang, t, kb)
    await callback.answer()


@router.callback_query(F.data == CallbackPatterns.MENU_CONTACT)
async def cb_menu_contact(callback: CallbackQuery) -> None:
    """Show contact info."""
    _, lang, t, kb = await get_user_safe(callback)
    await _show_contact(callback, lang, t, kb)
    await callback.answer()


@router.callback_query(F.data == CallbackPatterns.MENU_LOCATION)
async def cb_menu_location(callback: CallbackQuery) -> None:
    """Show location -- NEW handler."""
    _, lang, t, kb = await get_user_safe(callback)
    await _show_location(callback, lang, t, kb)
    await callback.answer()


# ===================================================================
# 6. Service browsing
# ===================================================================


@router.callback_query(F.data.startswith("svc:cat:"))
async def cb_svc_category(callback: CallbackQuery) -> None:
    """Show services in a category."""
    category = callback.data.split(":")[-1]
    _, lang, t, kb = await get_user_safe(callback)

    markup = kb.services_list(category, page=0)
    cat_names = {
        "signature": t.BTN_CAT_SIGNATURE,
        "standard": t.BTN_CAT_STANDARD,
        "facial": t.BTN_CAT_FACIAL,
        "moroccan_bath": t.BTN_CAT_MOROCCAN_BATH,
        "special": t.BTN_CAT_SPECIAL,
    }
    header = cat_names.get(category, category)
    await _edit_msg(callback, f"💅 {header}", markup)
    await callback.answer()


@router.callback_query(F.data.startswith("svc:page:"))
async def cb_svc_page(callback: CallbackQuery) -> None:
    """Paginated service list."""
    parts = callback.data.split(":")
    if len(parts) < 4:
        await callback.answer()
        return
    category = parts[2]
    try:
        page = int(parts[3])
    except ValueError:
        page = 0

    _, lang, t, kb = await get_user_safe(callback)
    markup = kb.services_list(category, page=page)
    cat_names = {
        "signature": t.BTN_CAT_SIGNATURE,
        "standard": t.BTN_CAT_STANDARD,
        "facial": t.BTN_CAT_FACIAL,
        "moroccan_bath": t.BTN_CAT_MOROCCAN_BATH,
        "special": t.BTN_CAT_SPECIAL,
    }
    header = cat_names.get(category, category)
    await _edit_msg(callback, f"💅 {header}", markup)
    await callback.answer()


@router.callback_query(F.data.startswith("svc:detail:"))
async def cb_svc_detail(callback: CallbackQuery) -> None:
    """Show service details with Book button."""
    service_key = callback.data.split(":")[-1]
    _, lang, t, kb = await get_user_safe(callback)

    svc = _get_service_by_key(service_key)
    if svc is None:
        await _edit_msg(callback, t.ERROR_SERVICE_UNAVAILABLE, kb.back_button(CallbackPatterns.MENU_SERVICES))
        await callback.answer()
        return

    name = svc.get(f"name_{lang}", svc.get("name_en", "Unknown"))
    description = svc.get(f"description_{lang}", svc.get("description_en", ""))
    price_list = _build_service_price_line(svc, lang)
    has_couple = bool(svc.get("couple_prices"))

    text = t.SERVICE_DETAIL.format(
        service_name=name,
        description=description,
        price_list=price_list,
    )

    if svc.get("is_popular"):
        text = f"{t.SERVICE_POPULAR}\n\n{text}"

    if svc.get("includes_tax"):
        text += f"\n\n{t.SERVICE_INCLUDES_TAX}"
    else:
        text += f"\n\n{t.SERVICE_EXCLUDES_TAX}"

    if has_couple:
        text += f"\n\n{t.SERVICE_COUPLE_INFO}"

    markup = kb.service_detail(service_key, has_couple=has_couple)
    await _edit_msg(callback, truncate_text(text), markup)
    await callback.answer()


@router.callback_query(F.data.startswith("svc:book:"))
async def cb_svc_book(callback: CallbackQuery, state: FSMContext) -> None:
    """Start booking flow for a specific service."""
    service_key = callback.data.split(":")[-1]
    _, lang, t, kb = await get_user_safe(callback)

    svc = _get_service_by_key(service_key)
    if svc is None:
        await _edit_msg(callback, t.ERROR_SERVICE_UNAVAILABLE, kb.back_button(CallbackPatterns.MENU_SERVICES))
        await callback.answer()
        return

    # Store service key in FSM
    await state.clear()
    await state.set_state(States.BOOKING_DURATION)
    await state.update_data(service_key=service_key)

    durations = svc.get("duration_options", [60])
    markup = kb.booking_duration(durations, service_key)
    await _edit_msg(callback, t.BOOKING_SELECT_DURATION, markup)
    await callback.answer()


# ===================================================================
# 7. Complete booking flow
# ===================================================================


@router.callback_query(F.data.startswith("book:duration:"), States.BOOKING_DURATION)
async def cb_book_duration(callback: CallbackQuery, state: FSMContext) -> None:
    """Select duration, then show single/couple choice."""
    dur_str = callback.data.split(":")[-1]
    duration = _parse_duration_minutes(dur_str)
    _, lang, t, kb = await get_user_safe(callback)

    data = await state.get_data()
    service_key = data.get("service_key", "")
    svc = _get_service_by_key(service_key)

    has_couple = False
    if svc:
        has_couple = bool(svc.get("couple_prices", {}).get(duration))

    await state.update_data(duration=duration)
    await state.set_state(States.BOOKING_TYPE)

    markup = kb.booking_type(service_key, has_couple=has_couple)
    await _edit_msg(callback, t.BOOKING_IS_COUPLE, markup)
    await callback.answer()


@router.callback_query(F.data.startswith("book:type:"), States.BOOKING_TYPE)
async def cb_book_type(callback: CallbackQuery, state: FSMContext) -> None:
    """Show date selection (working days only, using fixed is_working_day())."""
    book_type = callback.data.split(":")[-1]  # "single" or "couple"
    _, lang, t, kb = await get_user_safe(callback)

    is_couple = book_type == "couple"
    await state.update_data(is_couple=is_couple)
    await state.set_state(States.BOOKING_DATE)

    # Generate working-day dates
    iso_dates = _generate_iso_dates(days_ahead=bot_config.MAX_FUTURE_BOOKING_DAYS)

    if not iso_dates:
        await _edit_msg(callback, t.NO_SLOTS_AVAILABLE, kb.back_button(CallbackPatterns.MENU_HOME))
        await callback.answer()
        return

    markup = kb.booking_dates(iso_dates)
    await _edit_msg(callback, t.BOOKING_SELECT_DATE, markup)
    await callback.answer()


@router.callback_query(F.data.startswith("book:date:"), States.BOOKING_DATE)
async def cb_book_date(callback: CallbackQuery, state: FSMContext) -> None:
    """Generate time slots based on date, duration, and existing bookings."""
    date_str = callback.data.split(":")[-1]
    _, lang, t, kb = await get_user_safe(callback)

    try:
        booking_date = date.fromisoformat(date_str)
    except ValueError:
        await callback.answer("Invalid date", show_alert=True)
        return

    data = await state.get_data()
    duration = data.get("duration", 60)
    service_key = data.get("service_key", "")

    await state.update_data(booking_date=date_str)
    await state.set_state(States.BOOKING_TIME)

    # Get available slots with proper duration and overlap checking
    slots = await _get_available_slots(booking_date, duration, service_key)

    if not slots:
        await _edit_msg(callback, t.NO_SLOTS_AVAILABLE, kb.back_button(CallbackPatterns.NAV_BACK))
        await callback.answer()
        return

    date_display = format_date(booking_date, lang=lang)
    text = t.TIME_SLOTS_TITLE.format(date=date_display)
    markup = kb.booking_times(slots)
    await _edit_msg(callback, text, markup)
    await callback.answer()


@router.callback_query(F.data.startswith("book:time:"), States.BOOKING_TIME)
async def cb_book_time(callback: CallbackQuery, state: FSMContext) -> None:
    """Show expert choice."""
    time_str = callback.data.split(":")[-1]
    _, lang, t, kb = await get_user_safe(callback)

    await state.update_data(booking_time=time_str)
    await state.set_state(States.BOOKING_EXPERT)

    markup = kb.booking_expert_choice()
    await _edit_msg(callback, t.BOOKING_SELECT_EXPERT, markup)
    await callback.answer()


@router.callback_query(F.data == "book:choose_expert", States.BOOKING_EXPERT)
async def cb_book_choose_expert_list(callback: CallbackQuery, state: FSMContext) -> None:
    """Show list of available experts to choose from."""
    await callback.answer()
    _, lang, t, kb = await get_user_safe(callback)

    async with get_session() as session:
        result = await session.execute(
            select(Expert).where(Expert.is_active.is_(True)).order_by(Expert.sort_order)
        )
        experts = result.scalars().all()

    expert_list = [
        {"id": e.id, "name_en": e.name, "name_ar": e.name_ar or e.name}
        for e in experts
    ]
    markup = kb.booking_experts_list(expert_list)
    await _edit_msg(callback, t.BOOKING_SELECT_EXPERT, markup)


@router.callback_query(F.data.startswith("book:expert:"), States.BOOKING_EXPERT)
async def cb_book_expert(callback: CallbackQuery, state: FSMContext) -> None:
    """Show booking summary."""
    expert_val = callback.data.split(":")[-1]  # "any" or expert id
    _, lang, t, kb = await get_user_safe(callback)

    expert_id: Optional[int] = None
    expert_display = t.BTN_ANY_EXPERT.replace("🔀 ", "") if lang == "en" else "أي معالج متاح"

    if expert_val != "any":
        try:
            expert_id = int(expert_val)
            async with get_session() as session:
                result = await session.execute(
                    select(Expert).where(Expert.id == expert_id, Expert.is_active.is_(True))
                )
                expert_obj = result.scalar_one_or_none()
                if expert_obj:
                    expert_display = expert_obj.name_ar if lang == "ar" and expert_obj.name_ar else expert_obj.name
                else:
                    expert_id = None
        except (ValueError, Exception):
            expert_id = None

    data = await state.get_data()
    service_key = data.get("service_key", "")
    duration = data.get("duration", 60)
    is_couple = data.get("is_couple", False)
    booking_date_str = data.get("booking_date", "")
    booking_time_str = data.get("booking_time", "")

    svc = _get_service_by_key(service_key)
    if not svc:
        await _edit_msg(callback, t.ERROR_SERVICE_UNAVAILABLE, kb.back_button(CallbackPatterns.MENU_HOME))
        await callback.answer()
        return

    # Get price
    price = get_service_price(service_key, duration, is_couple)
    if price is None:
        price = 0

    # Format values
    svc_name = svc.get(f"name_{lang}", svc.get("name_en", "Unknown"))
    duration_label = format_duration(duration, lang=lang)
    type_label = t.BTN_COUPLE if is_couple else t.BTN_SINGLE

    try:
        b_date = date.fromisoformat(booking_date_str)
        date_label = format_date(b_date, lang=lang)
    except (ValueError, TypeError):
        date_label = booking_date_str

    try:
        h, m = map(int, booking_time_str.split(":"))
        b_time = time(hour=h, minute=m)
        time_label = format_time(b_time, lang=lang)
    except (ValueError, TypeError):
        time_label = booking_time_str

    price_label = format_price(price, lang=lang)

    text = t.BOOKING_SUMMARY.format(
        service_name=svc_name,
        duration=duration_label,
        booking_type=type_label,
        date=date_label,
        time=time_label,
        expert=expert_display,
        price=price_label,
    )

    # Store for confirmation
    await state.update_data(
        expert_id=expert_id,
        expert_display=expert_display,
        price=price,
    )
    await state.set_state(States.BOOKING_CONFIRM)

    markup = kb.booking_summary()
    await _edit_msg(callback, text, markup)
    await callback.answer()


@router.callback_query(F.data == CallbackPatterns.BOOK_CONFIRM, States.BOOKING_CONFIRM)
async def cb_book_confirm(callback: CallbackQuery, state: FSMContext) -> None:
    """CREATE BOOKING, send confirmation email, show success."""
    user, lang, t, kb = await get_user_safe(callback)
    if user is None:
        await callback.answer("Please use /start first", show_alert=True)
        return

    data = await state.get_data()
    service_key = data.get("service_key", "")
    duration = data.get("duration", 60)
    is_couple = data.get("is_couple", False)
    booking_date_str = data.get("booking_date", "")
    booking_time_str = data.get("booking_time", "")
    expert_id = data.get("expert_id")
    expert_display = data.get("expert_display", "Any")
    price = data.get("price", 0)

    svc = _get_service_by_key(service_key)
    if not svc:
        await _edit_msg(callback, t.ERROR_GENERIC, kb.back_button(CallbackPatterns.MENU_HOME))
        await callback.answer()
        return

    try:
        b_date = date.fromisoformat(booking_date_str)
    except (ValueError, TypeError):
        await _edit_msg(callback, t.ERROR_GENERIC, kb.back_button(CallbackPatterns.MENU_HOME))
        await callback.answer()
        return

    try:
        h, m = map(int, booking_time_str.split(":"))
        b_time = time(hour=h, minute=m)
    except (ValueError, TypeError):
        await _edit_msg(callback, t.ERROR_GENERIC, kb.back_button(CallbackPatterns.MENU_HOME))
        await callback.answer()
        return

    includes_tax = bool(svc.get("includes_tax", False))

    # Create the booking
    try:
        async with get_session() as session:
            booking = await BookingService.create_booking(
                session=session,
                user_id=user.id,
                service_key=service_key,
                expert_id=expert_id,
                booking_date=b_date,
                booking_time=b_time,
                duration=duration,
                is_couple=is_couple,
                price=price,
                includes_tax=includes_tax,
            )
            # Re-fetch to ensure relationships are loaded
            result = await session.execute(
                select(Booking).where(Booking.id == booking.id)
            )
            booking = result.scalar_one()
    except Exception as exc:
        logger.error("Failed to create booking: {}", exc)
        await _edit_msg(callback, t.DOUBLE_BOOKING_ERROR, kb.back_button(CallbackPatterns.MENU_HOME))
        await callback.answer()
        return

    # Format success message
    svc_name = svc.get(f"name_{lang}", svc.get("name_en", "Unknown"))
    date_label = format_date(b_date, lang=lang)
    time_label = format_time(b_time, lang=lang)

    text = t.BOOKING_SUCCESS.format(
        service_name=svc_name,
        date=date_label,
        time=time_label,
        booking_id=booking.booking_ref,
    )

    await state.clear()

    # Send success message
    await _edit_msg(callback, text, kb.inline_main_menu(show_home=False))
    await callback.answer()

    # Send booking confirmation email in background (fire-and-forget)
    if user.email:
        asyncio.create_task(
            _send_booking_email(user, booking, svc, expert_display, lang)
        )


@router.callback_query(F.data == CallbackPatterns.BOOK_MODIFY, States.BOOKING_CONFIRM)
async def cb_book_modify(callback: CallbackQuery, state: FSMContext) -> None:
    """Go back to re-select expert (allows full re-booking)."""
    _, lang, t, kb = await get_user_safe(callback)
    await state.set_state(States.BOOKING_EXPERT)
    # Remove expert/time from state so user can re-select
    data = await state.get_data()
    data.pop("expert_id", None)
    data.pop("expert_display", None)
    data.pop("booking_time", None)
    data.pop("price", None)
    await state.update_data(**data)

    # Go back to time selection
    await state.set_state(States.BOOKING_DATE)
    iso_dates = _generate_iso_dates(days_ahead=bot_config.MAX_FUTURE_BOOKING_DAYS)
    markup = kb.booking_dates(iso_dates)
    await _edit_msg(callback, t.BOOKING_SELECT_DATE, markup)
    await callback.answer()


@router.callback_query(F.data == CallbackPatterns.BOOK_CANCEL)
async def cb_book_cancel(callback: CallbackQuery, state: FSMContext) -> None:
    """Cancel booking flow, go back to main menu."""
    await state.clear()
    user, lang, t, kb = await get_user_safe(callback)
    if user is None:
        await callback.answer()
        return
    await _show_main_menu(callback, user, lang, t, kb)
    await callback.answer()


# ===================================================================
# 8. My bookings
# ===================================================================


@router.callback_query(F.data.startswith("mybook:detail:"))
async def cb_mybook_detail(callback: CallbackQuery) -> None:
    """Show booking detail."""
    ref = callback.data.split(":")[-1]
    user, lang, t, kb = await get_user_safe(callback)
    if user is None:
        await callback.answer("Please use /start first", show_alert=True)
        return

    async with get_session() as session:
        booking = await BookingService.get_by_ref(session, ref)

    if booking is None or booking.user_id != user.id:
        await _edit_msg(callback, t.ERROR_BOOKING_NOT_FOUND, kb.back_button(CallbackPatterns.MENU_MY_BOOKINGS))
        await callback.answer()
        return

    # Build detail text
    svc_name = booking.service.name_ar if lang == "ar" and booking.service.name_ar else booking.service.name_en
    date_label = format_date(booking.booking_date, lang=lang)
    time_label = format_time(booking.booking_time, lang=lang)
    status_label = _status_display(booking.status.value, t)
    duration_label = format_duration(booking.duration, lang=lang)
    type_label = ("Couple" if lang == "en" else "للأزواج") if booking.is_couple else ("Single" if lang == "en" else "فردية")

    expert_name = "—"
    if booking.expert:
        expert_name = booking.expert.name_ar if lang == "ar" and booking.expert.name_ar else booking.expert.name

    if lang == "ar":
        text = (
            f"📋 تفاصيل الحجز #{booking.booking_ref}\n\n"
            f"🔹 الخدمة: {svc_name}\n"
            f"🔹 المدة: {duration_label}\n"
            f"🔹 النوع: {type_label}\n"
            f"🔹 التاريخ: {date_label}\n"
            f"🔹 الوقت: {time_label}\n"
            f"🔹 المعالج: {expert_name}\n"
            f"🔹 السعر: {format_price(booking.price, lang=lang)}\n"
            f"🔹 الحالة: {status_label}"
        )
    else:
        text = (
            f"📋 Booking #{booking.booking_ref}\n\n"
            f"🔹 Service: {svc_name}\n"
            f"🔹 Duration: {duration_label}\n"
            f"🔹 Type: {type_label}\n"
            f"🔹 Date: {date_label}\n"
            f"🔹 Time: {time_label}\n"
            f"🔹 Therapist: {expert_name}\n"
            f"🔹 Price: {format_price(booking.price, lang=lang)}\n"
            f"🔹 Status: {status_label}"
        )

    markup = kb.booking_actions(booking.booking_ref, booking.status.value)
    await _edit_msg(callback, text, markup)
    await callback.answer()


@router.callback_query(F.data.startswith("mybook:cancel:"))
async def cb_mybook_cancel(callback: CallbackQuery) -> None:
    """Show cancellation confirmation."""
    ref = callback.data.split(":")[-1]
    user, lang, t, kb = await get_user_safe(callback)

    if lang == "ar":
        text = f"⚠️ تأكيد الإلغاء\n\nهل أنت متأكد أنك تريد إلغاء الحجز #{ref}؟"
    else:
        text = f"⚠️ Confirm Cancellation\n\nAre you sure you want to cancel booking #{ref}?"

    markup = kb.cancel_booking_confirm(ref)
    await _edit_msg(callback, text, markup)
    await callback.answer()


@router.callback_query(F.data.startswith("mybook:cancel_confirm:"))
async def cb_mybook_cancel_confirm(callback: CallbackQuery) -> None:
    """Execute cancellation, update status, send cancellation email."""
    ref = callback.data.split(":")[-1]
    user, lang, t, kb = await get_user_safe(callback)
    if user is None:
        await callback.answer("Please use /start first", show_alert=True)
        return

    async with get_session() as session:
        booking = await BookingService.get_by_ref(session, ref)
        if booking is None or booking.user_id != user.id:
            await _edit_msg(callback, t.ERROR_BOOKING_NOT_FOUND, kb.back_button(CallbackPatterns.MENU_MY_BOOKINGS))
            await callback.answer()
            return

        # Check if cancellable
        if booking.status not in (BookingStatus.pending, BookingStatus.confirmed):
            contact_info = bot_config.SPA_PHONE
            text = t.BOOKING_CANNOT_CANCEL.format(contact_info=contact_info)
            await _edit_msg(callback, text, kb.back_button(CallbackPatterns.MENU_MY_BOOKINGS))
            await callback.answer()
            return

        # Perform cancellation
        success = await BookingService.cancel_booking(session, booking.id)
        if not success:
            await _edit_msg(callback, t.ERROR_GENERIC, kb.back_button(CallbackPatterns.MENU_MY_BOOKINGS))
            await callback.answer()
            return

        # Re-fetch for email
        result = await session.execute(select(Booking).where(Booking.id == booking.id))
        booking = result.scalar_one()

    text = t.BOOKING_CANCELLED.format(booking_id=ref)
    await _edit_msg(callback, text, kb.inline_main_menu(show_home=False))
    await callback.answer()

    # Send cancellation email in background
    if user.email and booking.service:
        asyncio.create_task(
            _send_cancellation_email(user, booking, booking.service, lang)
        )


# ===================================================================
# 9. Profile management
# ===================================================================


@router.callback_query(F.data == CallbackPatterns.PROF_EDIT_NAME)
async def cb_prof_edit_name(callback: CallbackQuery, state: FSMContext) -> None:
    """Start FSM for name edit."""
    await state.set_state(States.PROF_EDIT_NAME)
    _, lang, t, kb = await get_user_safe(callback)
    if lang == "ar":
        text = "✏️ تعديل الاسم\n\nيرجى إدخال اسمك الجديد:"
    else:
        text = "✏️ Edit Name\n\nPlease enter your new name:"
    await _edit_msg(callback, text, kb.cancel_button())
    await callback.answer()


@router.message(States.PROF_EDIT_NAME)
async def prof_edit_name(message: Message, state: FSMContext) -> None:
    """Save edited name."""
    name = (message.text or "").strip()
    if len(name) < 2:
        t = get_templates(bot_config.DEFAULT_LANGUAGE)
        await message.answer(t.ONBOARD_INVALID_NAME)
        return

    tg_id = message.from_user.id
    async with get_session() as session:
        user = await UserService.get_by_telegram_id(session, tg_id)
        if user:
            await UserService.update_name(session, user.id, name)

    lang = user.language if user and user.language else bot_config.DEFAULT_LANGUAGE
    t = get_templates(lang)
    kb = ClientKeyboards(lang)

    await state.clear()
    await message.answer(t.PROFILE_UPDATED, reply_markup=kb.inline_main_menu(show_home=False))


@router.callback_query(F.data == CallbackPatterns.PROF_EDIT_PHONE)
async def cb_prof_edit_phone(callback: CallbackQuery, state: FSMContext) -> None:
    """Start FSM for phone edit."""
    await state.set_state(States.PROF_EDIT_PHONE)
    _, lang, t, kb = await get_user_safe(callback)
    if lang == "ar":
        text = "✏️ تعديل رقم الهاتف\n\nيرجى إدخال رقم هاتفك الجديد:"
    else:
        text = "✏️ Edit Phone\n\nPlease enter your new phone number:"
    await _edit_msg(callback, text, kb.cancel_button())
    await callback.answer()


@router.message(States.PROF_EDIT_PHONE)
async def prof_edit_phone(message: Message, state: FSMContext) -> None:
    """Save edited phone."""
    phone = (message.text or "").strip()
    phone_clean = re.sub(r"[^\d+\-\s()]", "", phone)
    if len(phone_clean) < 7:
        t = get_templates(bot_config.DEFAULT_LANGUAGE)
        await message.answer(t.ONBOARD_INVALID_PHONE)
        return

    tg_id = message.from_user.id
    async with get_session() as session:
        user = await UserService.get_by_telegram_id(session, tg_id)
        if user:
            await UserService.update_phone(session, user.id, phone_clean)

    lang = user.language if user and user.language else bot_config.DEFAULT_LANGUAGE
    t = get_templates(lang)
    kb = ClientKeyboards(lang)

    await state.clear()
    await message.answer(t.PROFILE_UPDATED, reply_markup=kb.inline_main_menu(show_home=False))


@router.callback_query(F.data == CallbackPatterns.PROF_EDIT_EMAIL)
async def cb_prof_edit_email(callback: CallbackQuery, state: FSMContext) -> None:
    """Start FSM for email edit."""
    await state.set_state(States.PROF_EDIT_EMAIL)
    _, lang, t, kb = await get_user_safe(callback)
    if lang == "ar":
        text = "✏️ تعديل البريد الإلكتروني\n\nيرجى إدخال بريدك الإلكتروني الجديد:"
    else:
        text = "✏️ Edit Email\n\nPlease enter your new email address:"
    await _edit_msg(callback, text, kb.cancel_button())
    await callback.answer()


@router.message(States.PROF_EDIT_EMAIL)
async def prof_edit_email(message: Message, state: FSMContext) -> None:
    """Save edited email."""
    email = (message.text or "").strip()
    if email and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        t = get_templates(bot_config.DEFAULT_LANGUAGE)
        await message.answer(t.ONBOARD_INVALID_EMAIL)
        return

    tg_id = message.from_user.id
    async with get_session() as session:
        user = await UserService.get_by_telegram_id(session, tg_id)
        if user:
            await UserService.update_email(session, user.id, email)

    lang = user.language if user and user.language else bot_config.DEFAULT_LANGUAGE
    t = get_templates(lang)
    kb = ClientKeyboards(lang)

    await state.clear()
    await message.answer(t.PROFILE_UPDATED, reply_markup=kb.inline_main_menu(show_home=False))


@router.callback_query(F.data == CallbackPatterns.PROF_CHANGE_LANG)
async def cb_prof_lang(callback: CallbackQuery, state: FSMContext) -> None:
    """Show language selection from profile."""
    await state.clear()
    _, lang, t, kb = await get_user_safe(callback)
    await _edit_msg(callback, t.ONBOARD_SELECT_LANG, kb.language_select())
    await callback.answer()


@router.callback_query(F.data == CallbackPatterns.PROF_HISTORY)
async def cb_prof_history(callback: CallbackQuery) -> None:
    """Show booking history."""
    user, lang, t, kb = await get_user_safe(callback)
    if user is None:
        await callback.answer("Please use /start first", show_alert=True)
        return

    async with get_session() as session:
        bookings = await BookingService.get_user_bookings(
            session, user.id, include_completed=True, limit=20
        )

    if not bookings:
        await _edit_msg(callback, t.NO_BOOKINGS, kb.back_button(CallbackPatterns.MENU_PROFILE))
        await callback.answer()
        return

    if lang == "ar":
        text = "📜 سجل الزيارات\n\n"
    else:
        text = "📜 Visit History\n\n"

    for b in bookings[:10]:
        svc_name = b.service.name_ar if lang == "ar" and b.service.name_ar else b.service.name_en
        date_label = format_date(b.booking_date, lang=lang)
        time_label = format_time(b.booking_time, lang=lang)
        status_label = _status_display(b.status.value, t)
        if lang == "ar":
            text += (
                f"📌 #{b.booking_ref}\n"
                f"   {svc_name} — {date_label} {time_label}\n"
                f"   الحالة: {status_label}\n\n"
            )
        else:
            text += (
                f"📌 #{b.booking_ref}\n"
                f"   {svc_name} — {date_label} {time_label}\n"
                f"   Status: {status_label}\n\n"
            )

    text = truncate_text(text)
    await _edit_msg(callback, text, kb.back_button(CallbackPatterns.MENU_PROFILE))
    await callback.answer()


# ===================================================================
# 10. FAQ
# ===================================================================


@router.callback_query(F.data.startswith("faq:q:"))
async def cb_faq_question(callback: CallbackQuery) -> None:
    """Show FAQ answer with question TEXT displayed (not just number)."""
    faq_id_str = callback.data.split(":")[-1]
    _, lang, t, kb = await get_user_safe(callback)

    try:
        faq_id = int(faq_id_str)
    except ValueError:
        await callback.answer()
        return

    async with get_session() as session:
        result = await session.execute(select(FAQ).where(FAQ.id == faq_id))
        faq = result.scalar_one_or_none()

    if faq is None:
        await _edit_msg(callback, t.ERROR_GENERIC, kb.back_button(CallbackPatterns.MENU_FAQ))
        await callback.answer()
        return

    # Show the question TEXT (not just the ID)
    question = faq.question_ar if lang == "ar" and faq.question_ar else faq.question_en
    answer = faq.answer_ar if lang == "ar" and faq.answer_ar else faq.answer_en

    text = f"❓ {question}\n\n💬 {answer}"
    text = truncate_text(text)

    # Show a "Back to FAQ" button
    markup = kb.faq_back()
    await _edit_msg(callback, text, markup)
    await callback.answer()


# ===================================================================
# 11. Contact
# ===================================================================


@router.callback_query(F.data == "contact:call")
async def cb_contact_call(callback: CallbackQuery) -> None:
    """Send phone number."""
    _, lang, t, kb = await get_user_safe(callback)
    phone = bot_config.SPA_PHONE
    if lang == "ar":
        text = f"📞 رقم الهاتف:\n\n{phone}\n\nاضغط على الرقم للاتصال مباشرة."
    else:
        text = f"📞 Phone Number:\n\n{phone}\n\nTap the number to call directly."
    await _edit_msg(callback, text, kb.back_button(CallbackPatterns.MENU_CONTACT))
    await callback.answer()


@router.callback_query(F.data == "contact:whatsapp")
async def cb_contact_whatsapp(callback: CallbackQuery) -> None:
    """Send WhatsApp link."""
    _, lang, t, kb = await get_user_safe(callback)
    phone = bot_config.BUSINESS_CONFIG.get("whatsapp", bot_config.SPA_PHONE)
    # Strip non-digits for WhatsApp link
    phone_digits = re.sub(r"\D", "", phone)
    whatsapp_url = f"https://wa.me/{phone_digits}"

    if lang == "ar":
        text = f"💬 واتساب\n\nتواصل معنا عبر واتساب:\n{whatsapp_url}"
    else:
        text = f"💬 WhatsApp\n\nChat with us on WhatsApp:\n{whatsapp_url}"

    await _edit_msg(callback, text, kb.back_button(CallbackPatterns.MENU_CONTACT))
    await callback.answer()


@router.callback_query(F.data == "contact:directions")
async def cb_contact_directions(callback: CallbackQuery) -> None:
    """Send Google Maps link."""
    _, lang, t, kb = await get_user_safe(callback)
    maps_url = bot_config.SPA_GOOGLE_MAPS

    if lang == "ar":
        text = f"📍 الاتجاهات\n\n{maps_url}"
    else:
        text = f"📍 Directions\n\n{maps_url}"

    await _edit_msg(callback, text, kb.back_button(CallbackPatterns.MENU_CONTACT))
    await callback.answer()


@router.callback_query(F.data == "contact:website")
async def cb_contact_website(callback: CallbackQuery) -> None:
    """Send website link."""
    _, lang, t, kb = await get_user_safe(callback)
    website = bot_config.SPA_WEBSITE

    if lang == "ar":
        text = f"🌐 الموقع الإلكتروني\n\n{website}"
    else:
        text = f"🌐 Website\n\n{website}"

    await _edit_msg(callback, text, kb.back_button(CallbackPatterns.MENU_CONTACT))
    await callback.answer()


# ===================================================================
# 12. Location (NEW)
# ===================================================================


@router.callback_query(F.data == "location:map")
async def cb_location_map(callback: CallbackQuery) -> None:
    """Send venue location text with coordinates."""
    _, lang, t, kb = await get_user_safe(callback)
    await _show_location(callback, lang, t, kb)
    await callback.answer()


@router.callback_query(F.data == "location:google_maps")
async def cb_location_google_maps(callback: CallbackQuery) -> None:
    """Send Google Maps URL as button."""
    _, lang, t, kb = await get_user_safe(callback)
    maps_url = bot_config.SPA_GOOGLE_MAPS

    if lang == "ar":
        text = f"🗺️ خرائط جوجل\n\n{maps_url}"
    else:
        text = f"🗺️ Google Maps\n\n{maps_url}"

    markup = kb.back_button(CallbackPatterns.MENU_LOCATION)
    await _edit_msg(callback, text, markup)
    await callback.answer()


# ===================================================================
# 13. Booking navigation
# ===================================================================


@router.callback_query(F.data == CallbackPatterns.NAV_BACK)
async def cb_nav_back(callback: CallbackQuery, state: FSMContext) -> None:
    """Go back in booking flow (to previous step)."""
    current_state = await state.get_state()
    _, lang, t, kb = await get_user_safe(callback)

    data = await state.get_data()
    service_key = data.get("service_key", "")

    # Determine which step to go back to
    if current_state == States.BOOKING_TYPE:
        # Go back to duration selection
        svc = _get_service_by_key(service_key)
        durations = svc.get("duration_options", [60]) if svc else [60]
        await state.set_state(States.BOOKING_DURATION)
        markup = kb.booking_duration(durations, service_key)
        await _edit_msg(callback, t.BOOKING_SELECT_DURATION, markup)

    elif current_state == States.BOOKING_DATE:
        # Go back to type selection
        svc = _get_service_by_key(service_key)
        has_couple = bool(svc.get("couple_prices")) if svc else False
        await state.set_state(States.BOOKING_TYPE)
        markup = kb.booking_type(service_key, has_couple=has_couple)
        await _edit_msg(callback, t.BOOKING_IS_COUPLE, markup)

    elif current_state == States.BOOKING_TIME:
        # Go back to date selection
        await state.set_state(States.BOOKING_DATE)
        iso_dates = _generate_iso_dates(days_ahead=bot_config.MAX_FUTURE_BOOKING_DAYS)
        markup = kb.booking_dates(iso_dates)
        await _edit_msg(callback, t.BOOKING_SELECT_DATE, markup)

    elif current_state == States.BOOKING_EXPERT:
        # Go back to time selection
        booking_date_str = data.get("booking_date", "")
        duration = data.get("duration", 60)

        try:
            b_date = date.fromisoformat(booking_date_str)
            slots = await _get_available_slots(b_date, duration, service_key)
            date_display = format_date(b_date, lang=lang)
            text = t.TIME_SLOTS_TITLE.format(date=date_display)

            if not slots:
                text = t.NO_SLOTS_AVAILABLE
                markup = kb.back_button(CallbackPatterns.NAV_BACK)
            else:
                markup = kb.booking_times(slots)
        except (ValueError, TypeError):
            text = t.NO_SLOTS_AVAILABLE
            markup = kb.back_button(CallbackPatterns.NAV_BACK)

        await state.set_state(States.BOOKING_TIME)
        await _edit_msg(callback, text, markup)

    elif current_state == States.BOOKING_CONFIRM:
        # Go back to expert selection
        await state.set_state(States.BOOKING_EXPERT)
        markup = kb.booking_expert_choice()
        await _edit_msg(callback, t.BOOKING_SELECT_EXPERT, markup)

    else:
        # Unknown state -- just go home
        user, lang2, t2, kb2 = await get_user_safe(callback)
        if user:
            await _show_main_menu(callback, user, lang2, t2, kb2)

    await callback.answer()


@router.callback_query(F.data == CallbackPatterns.NAV_HOME)
async def cb_nav_home(callback: CallbackQuery, state: FSMContext) -> None:
    """Go to main menu."""
    await state.clear()
    user, lang, t, kb = await get_user_safe(callback)
    if user is None:
        await callback.answer()
        return
    await _show_main_menu(callback, user, lang, t, kb)
    await callback.answer()


# ===================================================================
# 14. Feedback
# ===================================================================


@router.callback_query(F.data.startswith("feedback:rate:"))
async def cb_feedback_rate(callback: CallbackQuery, state: FSMContext) -> None:
    """Store rating, ask for comment."""
    rating_str = callback.data.split(":")[-1]
    _, lang, t, kb = await get_user_safe(callback)

    try:
        rating = int(rating_str)
        if not 1 <= rating <= 5:
            raise ValueError
    except (ValueError, TypeError):
        await callback.answer()
        return

    await state.set_state(States.FEEDBACK_COMMENT)
    await state.update_data(feedback_rating=rating)

    stars = "⭐" * rating
    if lang == "ar":
        text = f"💬 شاركنا رأيك\n\nتقييمك: {stars}\n\nيرجى كتابة تعليقك (اختياري):"
    else:
        text = f"💬 Share Your Feedback\n\nYour rating: {stars}\n\nPlease write a comment (optional):"

    cancel_kb = kb.cancel_button()
    await _edit_msg(callback, text, cancel_kb)
    await callback.answer()


@router.callback_query(F.data == "feedback:submit", States.FEEDBACK_COMMENT)
async def cb_feedback_submit(callback: CallbackQuery, state: FSMContext) -> None:
    """Save feedback with no comment."""
    user, lang, t, kb = await get_user_safe(callback)
    if user is None:
        await callback.answer()
        return

    data = await state.get_data()
    rating = data.get("feedback_rating", 5)
    booking_id = data.get("feedback_booking_id")

    if booking_id:
        try:
            async with get_session() as session:
                await BookingService.add_feedback(
                    session=session,
                    booking_id=booking_id,
                    rating=rating,
                    comment=None,
                )
        except Exception as exc:
            logger.warning("Failed to save feedback: {}", exc)

    await state.clear()
    await _edit_msg(callback, t.FEEDBACK_THANKYOU, kb.inline_main_menu(show_home=False))
    await callback.answer()


@router.message(States.FEEDBACK_COMMENT)
async def feedback_comment(message: Message, state: FSMContext) -> None:
    """Save feedback with comment."""
    user, lang, t, kb = await get_user_safe(message)
    if user is None:
        await state.clear()
        return

    data = await state.get_data()
    rating = data.get("feedback_rating", 5)
    booking_id = data.get("feedback_booking_id")
    comment = (message.text or "").strip() or None

    if booking_id:
        try:
            async with get_session() as session:
                await BookingService.add_feedback(
                    session=session,
                    booking_id=booking_id,
                    rating=rating,
                    comment=comment,
                )
        except Exception as exc:
            logger.warning("Failed to save feedback: {}", exc)

    await state.clear()
    await message.answer(t.FEEDBACK_THANKYOU, reply_markup=kb.inline_main_menu(show_home=False))


# ===================================================================
# Notification toggles
# ===================================================================


@router.callback_query(F.data == CallbackPatterns.NOTIF_REMINDERS)
async def cb_notif_reminders(callback: CallbackQuery) -> None:
    """Toggle booking reminders."""
    user, lang, t, kb = await get_user_safe(callback)
    if user is None:
        await callback.answer()
        return

    async with get_session() as session:
        new_val = await UserService.toggle_reminders(session, user.id)

    status_text = "✅" if new_val else "❌"
    if lang == "ar":
        text = f"⏰ تذكيرات الحجوزات: {status_text}"
    else:
        text = f"⏰ Booking Reminders: {status_text}"

    await _edit_msg(callback, text, kb.back_button(CallbackPatterns.MENU_PROFILE))
    await callback.answer()


@router.callback_query(F.data == CallbackPatterns.NOTIF_EMAIL)
async def cb_notif_email(callback: CallbackQuery) -> None:
    """Toggle email notifications."""
    user, lang, t, kb = await get_user_safe(callback)
    if user is None:
        await callback.answer()
        return

    async with get_session() as session:
        new_val = await UserService.toggle_email_notifications(session, user.id)

    status_text = "✅" if new_val else "❌"
    if lang == "ar":
        text = f"📧 إشعارات البريد الإلكتروني: {status_text}"
    else:
        text = f"📧 Email Notifications: {status_text}"

    await _edit_msg(callback, text, kb.back_button(CallbackPatterns.MENU_PROFILE))
    await callback.answer()


# ===================================================================
# Catch-all for unrecognized callbacks (prevent "button expired" errors)
# ===================================================================


@router.callback_query(~F.data.startswith("admin:"))
async def cb_fallback(callback: CallbackQuery) -> None:
    """Handle unrecognized callbacks gracefully."""
    logger.debug("Unrecognized callback: {}", callback.data)
    await callback.answer()