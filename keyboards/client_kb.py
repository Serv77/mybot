"""
Client-facing keyboard builders for the RUS ELITE SPA Telegram Bot.

All methods return ``InlineKeyboardMarkup``.  There are no reply keyboards.
Callback data is kept under 64 bytes by using IDs and short date formats
(e.g. ``book:date:2024-01-15`` instead of human-readable strings).
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder

from config import get_all_services
from localization import get_templates
from localization.constants import (
    BookingStatus,
    CallbackPatterns,
    Categories,
    Weekdays,
)

# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

# Map short category identifiers (used in callbacks) to the ``category``
# field stored in the service catalogue dicts.
_CATEGORY_MAP: dict[str, str] = {
    Categories.SIGNATURE: "signature",
    Categories.STANDARD: "standard",
    Categories.FACIAL: "facial",
    Categories.MOROCCAN_BATH: "moroccan_bath",
    Categories.SPECIAL: "special",
}

_EN_MONTHS = (
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
)
_AR_MONTHS = (
    "يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
    "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر",
)


def _fmt_duration(dur: int) -> str:
    """Convert an integer duration in minutes to a human-readable label."""
    return f"{dur} min"


def _fmt_date(date_str: str, lang: str = "en") -> str:
    """Format ``YYYY-MM-DD`` into a compact display string.

    Examples::

        _fmt_date("2024-01-15", "en")  -> "Mon, Jan 15"
        _fmt_date("2024-01-15", "ar")  -> "إثنين 15 يناير"
    """
    try:
        dt = datetime.strptime(date_str, "%Y-%m-%d")
        wday_idx = dt.weekday()  # 0 = Monday
        if lang == "ar":
            day = Weekdays.AR[wday_idx]
            month = _AR_MONTHS[dt.month - 1]
            return f"{day} {dt.day} {month}"
        day = Weekdays.EN[wday_idx]
        month = _EN_MONTHS[dt.month - 1]
        return f"{day}, {month} {dt.day}"
    except (ValueError, IndexError):
        return date_str


def _svc_name(service: dict, lang: str) -> str:
    """Return the localised display name for a service dict.

    Services have ``name_en`` and ``name_ar`` as top-level keys.
    """
    return service.get(f"name_{lang}", service.get("name_en", ""))


def _expert_name(expert: dict, lang: str) -> str:
    """Return the localised display name for an expert dict."""
    return expert.get(f"name_{lang}", expert.get("name_en", str(expert.get("id", ""))))


# ===========================================================================
# Client Keyboards
# ===========================================================================


class ClientKeyboards:
    """Builds every client-facing keyboard used by the RUS ELITE SPA bot.

    Parameters
    ----------
    lang:
        Language code (``"en"`` or ``"ar"``).  Defaults to ``"en"``.
    """

    def __init__(self, lang: str = "en") -> None:
        self.lang = lang
        self.tpl = get_templates(lang)

    # ------------------------------------------------------------------
    # Main Menu (inline only)
    # ------------------------------------------------------------------

    def inline_main_menu(self, show_home: bool = False) -> InlineKeyboardMarkup:
        """Inline version of the main menu (all buttons, 2 columns).

        Layout (5 rows of 2, optionally 6th row of 1):
            Row 1: [💎 Services & Prices] [📅 Book Appointment]
            Row 2: [📋 My Bookings]     [👤 My Profile]
            Row 3: [📍 Our Location]    [❓ FAQ]
            Row 4: [📞 Contact Us]      [🌐 Change Language]
            Row 5: [🏠 Home]  (only if *show_home* is ``True``)

        The *Change Language* button fires ``lang:{target}`` where *target*
        is the opposite of the current language so the handler can switch.
        """
        target_lang = "ar" if self.lang == "en" else "en"
        builder = InlineKeyboardBuilder()
        builder.button(text=self.tpl.BTN_SERVICES_PRICES, callback_data=CallbackPatterns.MENU_SERVICES)
        builder.button(text=self.tpl.BTN_BOOK_NOW, callback_data=CallbackPatterns.MENU_BOOK)
        builder.button(text=self.tpl.BTN_MY_BOOKINGS, callback_data=CallbackPatterns.MENU_MY_BOOKINGS)
        builder.button(text=self.tpl.BTN_MY_PROFILE, callback_data=CallbackPatterns.MENU_PROFILE)
        builder.button(text="📍 Our Location" if self.lang == "en" else "📍 موقعنا", callback_data=CallbackPatterns.MENU_LOCATION)
        builder.button(text=self.tpl.BTN_FAQ, callback_data=CallbackPatterns.MENU_FAQ)
        builder.button(text=self.tpl.BTN_CONTACT_US, callback_data=CallbackPatterns.MENU_CONTACT)
        builder.button(text=self.tpl.BTN_CHANGE_LANGUAGE, callback_data=f"lang:{target_lang}")
        if show_home:
            builder.button(text=self.tpl.BTN_HOME, callback_data=CallbackPatterns.MENU_HOME)
            builder.adjust(2, 2, 2, 2, 1)
        else:
            builder.adjust(2, 2, 2, 2)
        return builder.as_markup()

    # ------------------------------------------------------------------
    # Onboarding
    # ------------------------------------------------------------------

    def language_select(self) -> InlineKeyboardMarkup:
        """Language selection: English / Arabic (1 row, 2 columns)."""
        builder = InlineKeyboardBuilder()
        builder.button(text="English 🇬🇧", callback_data="lang:en")
        builder.button(text="العربية 🇦🇪", callback_data="lang:ar")
        builder.adjust(2)
        return builder.as_markup()

    # ------------------------------------------------------------------
    # Services
    # ------------------------------------------------------------------

    def services_categories(self) -> InlineKeyboardMarkup:
        """Five service-category buttons (2-2-1) + Back.

        Categories are emitted in the order defined in ``Categories.ALL``.
        """
        builder = InlineKeyboardBuilder()
        for cat_id, btn_attr in (
            (Categories.SIGNATURE, "BTN_CAT_SIGNATURE"),
            (Categories.STANDARD, "BTN_CAT_STANDARD"),
            (Categories.FACIAL, "BTN_CAT_FACIAL"),
            (Categories.MOROCCAN_BATH, "BTN_CAT_MOROCCAN_BATH"),
            (Categories.SPECIAL, "BTN_CAT_SPECIAL"),
        ):
            builder.button(
                text=getattr(self.tpl, btn_attr),
                callback_data=f"{CallbackPatterns.SVC_CATEGORY}:{cat_id}",
            )
        builder.button(text=self.tpl.BTN_BACK, callback_data=CallbackPatterns.MENU_HOME)
        builder.adjust(2, 2, 1, 1)
        return builder.as_markup()

    def services_list(
        self,
        category: str,
        page: int = 0,
        per_page: int = 6,
    ) -> InlineKeyboardMarkup:
        """Paginated list of services for *category* + Back.

        Parameters
        ----------
        category:
            Short category id (``"signature"``, ``"standard"``, etc.).
        page:
            Zero-based page index.
        per_page:
            Maximum services per page.
        """
        all_services = get_all_services()
        cat_field = _CATEGORY_MAP.get(category, category)
        services = [(k, v) for k, v in all_services.items() if v.get("category") == cat_field]

        total = len(services)
        start = page * per_page
        end = start + per_page
        page_services = services[start:end]
        max_page = max(0, (total - 1) // per_page) if total else 0

        # --- Build rows manually for full control over layout ---
        rows: list[list[InlineKeyboardButton]] = []

        # Service rows — 2 per row
        svc_row: list[InlineKeyboardButton] = []
        for svc_key, svc in page_services:
            name = _svc_name(svc, self.lang)
            popular = "🔥 " if svc.get("is_popular") else ""
            svc_row.append(
                InlineKeyboardButton(
                    text=f"{popular}{name}",
                    callback_data=f"{CallbackPatterns.SVC_DETAIL}:{svc_key}",
                )
            )
            if len(svc_row) == 2:
                rows.append(svc_row)
                svc_row = []
        if svc_row:
            rows.append(svc_row)

        # Pagination row
        nav: list[InlineKeyboardButton] = []
        if page > 0:
            nav.append(
                InlineKeyboardButton(
                    text=self.tpl.BTN_PREV,
                    callback_data=f"{CallbackPatterns.SVC_PAGE}:{category}:{page - 1}",
                )
            )
        if page < max_page:
            nav.append(
                InlineKeyboardButton(
                    text=self.tpl.BTN_NEXT,
                    callback_data=f"{CallbackPatterns.SVC_PAGE}:{category}:{page + 1}",
                )
            )
        if nav:
            rows.append(nav)

        # Back row
        rows.append(
            [InlineKeyboardButton(text=self.tpl.BTN_BACK, callback_data=CallbackPatterns.MENU_SERVICES)]
        )

        return InlineKeyboardMarkup(inline_keyboard=rows)

    def service_detail(
        self,
        service_key: str,
        has_couple: bool = False,
    ) -> InlineKeyboardMarkup:
        """*Book This Service* + *Back* buttons.

        ``has_couple`` is accepted for API completeness; the handler
        decides whether to show couple-related information.
        """
        builder = InlineKeyboardBuilder()
        builder.button(
            text=self.tpl.BTN_BOOK_THIS_SERVICE,
            callback_data=f"{CallbackPatterns.SVC_BOOK}:{service_key}",
        )
        builder.button(text=self.tpl.BTN_BACK, callback_data=CallbackPatterns.MENU_SERVICES)
        builder.adjust(1, 1)
        return builder.as_markup()

    # ------------------------------------------------------------------
    # Booking Flow
    # ------------------------------------------------------------------

    def booking_duration(
        self,
        durations: list[int],
        service_key: str,
    ) -> InlineKeyboardMarkup:
        """Duration option buttons (2 columns) + Cancel.

        Parameters
        ----------
        durations:
            List of integer durations in minutes (e.g. ``[60, 90, 120]``).
        service_key:
            The service being booked (kept for future extensibility;
            the callback itself omits it to save bytes — the handler
            tracks context via FSM state).
        """
        builder = InlineKeyboardBuilder()
        for dur in durations:
            label = _fmt_duration(dur)
            builder.button(
                text=f"⏱️ {label}",
                callback_data=f"book:duration:{dur}",
            )
        builder.button(text=self.tpl.BTN_CANCEL, callback_data=CallbackPatterns.BOOK_CANCEL)
        builder.adjust(2, 1)
        return builder.as_markup()

    def booking_type(
        self,
        service_key: str,
        has_couple: bool = False,
    ) -> InlineKeyboardMarkup:
        """Single / Couple session selection + Back.

        If *has_couple* is ``False`` the couple button is omitted.
        """
        builder = InlineKeyboardBuilder()
        builder.button(
            text=self.tpl.BTN_SINGLE,
            callback_data=f"{CallbackPatterns.BOOK_TYPE}:single",
        )
        if has_couple:
            builder.button(
                text=self.tpl.BTN_COUPLE,
                callback_data=f"{CallbackPatterns.BOOK_TYPE}:couple",
            )
        builder.button(text=self.tpl.BTN_BACK, callback_data=CallbackPatterns.NAV_BACK)
        builder.adjust(2 if has_couple else 1, 1)
        return builder.as_markup()

    def booking_dates(self, dates: list[str]) -> InlineKeyboardMarkup:
        """Date buttons (2 columns) + Cancel.

        Parameters
        ----------
        dates:
            List of date strings in ``YYYY-MM-DD`` format.
        """
        rows: list[list[InlineKeyboardButton]] = []

        # Date rows — 2 per row
        date_row: list[InlineKeyboardButton] = []
        for date_str in dates:
            display = _fmt_date(date_str, self.lang)
            date_row.append(
                InlineKeyboardButton(
                    text=f"📆 {display}",
                    callback_data=f"{CallbackPatterns.BOOK_DATE}:{date_str}",
                )
            )
            if len(date_row) == 2:
                rows.append(date_row)
                date_row = []
        if date_row:
            rows.append(date_row)

        # Cancel row
        rows.append(
            [InlineKeyboardButton(text=self.tpl.BTN_CANCEL, callback_data=CallbackPatterns.BOOK_CANCEL)]
        )

        return InlineKeyboardMarkup(inline_keyboard=rows)

    def booking_times(self, slots: list[str]) -> InlineKeyboardMarkup:
        """Time-slot buttons (3 columns) + Back.

        Parameters
        ----------
        slots:
            List of time strings (e.g. ``["10:00", "10:30", "11:00"]``).
        """
        rows: list[list[InlineKeyboardButton]] = []

        # Time rows — 3 per row
        time_row: list[InlineKeyboardButton] = []
        for slot in slots:
            time_row.append(
                InlineKeyboardButton(
                    text=f"🕐 {slot}",
                    callback_data=f"{CallbackPatterns.BOOK_TIME}:{slot}",
                )
            )
            if len(time_row) == 3:
                rows.append(time_row)
                time_row = []
        if time_row:
            rows.append(time_row)

        # Back row (go back to date selection)
        rows.append(
            [InlineKeyboardButton(text=self.tpl.BTN_BACK, callback_data=CallbackPatterns.NAV_BACK)]
        )

        return InlineKeyboardMarkup(inline_keyboard=rows)

    def booking_expert_choice(self) -> InlineKeyboardMarkup:
        """*Any Available Expert* / *Choose Specific Expert* + Back."""
        builder = InlineKeyboardBuilder()
        builder.button(
            text=self.tpl.BTN_ANY_EXPERT,
            callback_data=f"{CallbackPatterns.BOOK_EXPERT}:any",
        )
        builder.button(
            text=self.tpl.BTN_CHOOSE_EXPERT,
            callback_data="book:choose_expert",
        )
        builder.button(text=self.tpl.BTN_BACK, callback_data=CallbackPatterns.NAV_BACK)
        builder.adjust(1, 1, 1)
        return builder.as_markup()

    def booking_experts_list(self, experts: list[dict]) -> InlineKeyboardMarkup:
        """List of expert buttons (2 cols) + *Any* + Back.

        Each *expert* dict **must** contain at least:

        * ``id``  — unique identifier used in callback data.
        * ``name_en`` / ``name_ar`` — display names (or a ``name`` key).

        Callback data uses the expert **id**, never the name, to stay
        under the 64-byte Telegram limit.
        """
        rows: list[list[InlineKeyboardButton]] = []

        # Expert rows — 2 per row
        exp_row: list[InlineKeyboardButton] = []
        for expert in experts:
            eid = expert["id"]
            name = _expert_name(expert, self.lang)
            exp_row.append(
                InlineKeyboardButton(
                    text=f"👩‍⚕️ {name}",
                    callback_data=f"{CallbackPatterns.BOOK_EXPERT}:{eid}",
                )
            )
            if len(exp_row) == 2:
                rows.append(exp_row)
                exp_row = []
        if exp_row:
            rows.append(exp_row)

        # "Any Expert" row
        rows.append(
            [
                InlineKeyboardButton(
                    text=self.tpl.BTN_ANY_EXPERT,
                    callback_data=f"{CallbackPatterns.BOOK_EXPERT}:any",
                )
            ]
        )

        # Back row
        rows.append(
            [InlineKeyboardButton(text=self.tpl.BTN_BACK, callback_data="book:choose_expert")]
        )

        return InlineKeyboardMarkup(inline_keyboard=rows)

    def booking_summary(self) -> InlineKeyboardMarkup:
        """*Confirm Booking* / *Modify Booking* / *Cancel*."""
        builder = InlineKeyboardBuilder()
        builder.button(
            text=self.tpl.BTN_CONFIRM_BOOKING,
            callback_data=CallbackPatterns.BOOK_CONFIRM,
        )
        builder.button(
            text=self.tpl.BTN_MODIFY_BOOKING,
            callback_data=CallbackPatterns.BOOK_MODIFY,
        )
        builder.button(
            text=self.tpl.BTN_CANCEL,
            callback_data=CallbackPatterns.BOOK_CANCEL,
        )
        builder.adjust(1, 1, 1)
        return builder.as_markup()

    # ------------------------------------------------------------------
    # My Bookings
    # ------------------------------------------------------------------

    def my_bookings_list(self, bookings: list[dict]) -> InlineKeyboardMarkup:
        """List of booking buttons + Back.

        Each booking dict should have at least ``ref`` (or ``id``),
        ``date``, and ``time``.

        Button text is auto-truncated to 40 characters for readability.
        """
        builder = InlineKeyboardBuilder()
        for b in bookings:
            ref = b.get("ref", b.get("id", "?"))
            date = b.get("date", "")
            time = b.get("time", "")
            display = f"📋 #{ref} — {date} {time}".strip()
            if len(display) > 40:
                display = display[:37] + "..."
            builder.button(
                text=display,
                callback_data=f"{CallbackPatterns.MYBOOK_DETAIL}:{ref}",
            )
        builder.button(text=self.tpl.BTN_BACK, callback_data=CallbackPatterns.MENU_HOME)
        builder.adjust(1)
        return builder.as_markup()

    def booking_actions(
        self,
        booking_ref: str,
        status: str,
    ) -> InlineKeyboardMarkup:
        """Cancel button (for future bookings with pending/confirmed status) + Back.

        The cancel button is shown when *status* is in
        :pyattr:`BookingStatus.CANCELLABLE` or explicitly pending/confirmed.
        """
        builder = InlineKeyboardBuilder()
        if status in BookingStatus.CANCELLABLE or status in (BookingStatus.PENDING, BookingStatus.CONFIRMED):
            builder.button(
                text=self.tpl.BTN_CANCEL_BOOKING,
                callback_data=f"{CallbackPatterns.MYBOOK_CANCEL}:{booking_ref}",
            )
        builder.button(text=self.tpl.BTN_BACK, callback_data=CallbackPatterns.MENU_MY_BOOKINGS)
        builder.adjust(1, 1)
        return builder.as_markup()

    def cancel_booking_confirm(self, booking_ref: str) -> InlineKeyboardMarkup:
        """Confirm booking cancellation with Yes/No."""
        builder = InlineKeyboardBuilder()
        builder.button(text=self.tpl.BTN_YES, callback_data=f"mybook:cancel_confirm:{booking_ref}")
        builder.button(text=self.tpl.BTN_NO, callback_data=CallbackPatterns.MENU_MY_BOOKINGS)
        builder.adjust(2)
        return builder.as_markup()

    def confirm_cancel(self, action_data: str) -> InlineKeyboardMarkup:
        """Yes / No confirmation dialog.

        Parameters
        ----------
        action_data:
            The full callback string to fire when the user taps *Yes*.
        """
        builder = InlineKeyboardBuilder()
        builder.button(text=self.tpl.BTN_YES, callback_data=action_data)
        builder.button(text=self.tpl.BTN_NO, callback_data=CallbackPatterns.MENU_MY_BOOKINGS)
        builder.adjust(2)
        return builder.as_markup()

    # ------------------------------------------------------------------
    # Profile
    # ------------------------------------------------------------------

    def profile_menu(self) -> InlineKeyboardMarkup:
        """Edit Name, Phone, Email, Language, History, Back.

        Layout: five option buttons in 2-column pairs + single history + Back.
        """
        builder = InlineKeyboardBuilder()
        builder.button(text=self.tpl.BTN_EDIT_NAME, callback_data=CallbackPatterns.PROF_EDIT_NAME)
        builder.button(text=self.tpl.BTN_EDIT_PHONE, callback_data=CallbackPatterns.PROF_EDIT_PHONE)
        builder.button(text=self.tpl.BTN_EDIT_EMAIL, callback_data=CallbackPatterns.PROF_EDIT_EMAIL)
        builder.button(text=self.tpl.BTN_CHANGE_LANG, callback_data=CallbackPatterns.PROF_CHANGE_LANG)
        builder.button(text=self.tpl.BTN_MY_HISTORY, callback_data=CallbackPatterns.PROF_HISTORY)
        builder.button(text=self.tpl.BTN_BACK, callback_data=CallbackPatterns.MENU_HOME)
        builder.adjust(2, 2, 1, 1)
        return builder.as_markup()

    def notification_settings(
        self,
        reminders_on: bool = True,
        promos_on: bool = True,
        email_on: bool = True,
    ) -> InlineKeyboardMarkup:
        """Toggle buttons for notification preferences + Back.

        Each toggle button shows ✅ or ❌ to indicate the current state.
        """
        r_status = "✅" if reminders_on else "❌"
        e_status = "✅" if email_on else "❌"

        builder = InlineKeyboardBuilder()
        builder.button(
            text=self.tpl.BTN_TOGGLE_REMINDERS.format(status=r_status),
            callback_data=CallbackPatterns.NOTIF_REMINDERS,
        )
        builder.button(
            text=self.tpl.BTN_TOGGLE_EMAIL.format(status=e_status),
            callback_data=CallbackPatterns.NOTIF_EMAIL,
        )
        builder.button(text=self.tpl.BTN_BACK, callback_data=CallbackPatterns.MENU_PROFILE)
        builder.adjust(1, 1, 1)
        return builder.as_markup()

    # ------------------------------------------------------------------
    # Location
    # ------------------------------------------------------------------

    def location_menu(self) -> InlineKeyboardMarkup:
        """Location buttons: Map, Google Maps, Back."""
        builder = InlineKeyboardBuilder()
        builder.button(text="📍 View on Map", callback_data="location:map")
        builder.button(text="🗺️ Open in Google Maps", callback_data="location:google_maps")
        builder.button(text=self.tpl.BTN_BACK, callback_data=CallbackPatterns.MENU_HOME)
        builder.adjust(1, 1, 1)
        return builder.as_markup()

    # ------------------------------------------------------------------
    # FAQ
    # ------------------------------------------------------------------

    def faq_list(self, faqs: list[dict]) -> InlineKeyboardMarkup:
        """FAQ question buttons + Back.

        Each FAQ dict should have ``id`` and ``question_en``/``question_ar``.
        Button text shows the actual question text (truncated to 50 chars).
        """
        builder = InlineKeyboardBuilder()
        for faq in faqs:
            qid = faq["id"]
            question = faq.get(
                f"question_{self.lang}", faq.get("question_en", str(qid))
            )
            if len(question) > 50:
                question = question[:47] + "..."
            builder.button(
                text=f"❓ {question}",
                callback_data=f"{CallbackPatterns.FAQ_QUESTION}:{qid}",
            )
        builder.button(text=self.tpl.BTN_BACK, callback_data=CallbackPatterns.MENU_HOME)
        builder.adjust(1)
        return builder.as_markup()

    def faq_back(self) -> InlineKeyboardMarkup:
        """Single *Back to FAQ* button."""
        builder = InlineKeyboardBuilder()
        builder.button(
            text=self.tpl.BTN_FAQ_BACK,
            callback_data=CallbackPatterns.MENU_FAQ,
        )
        return builder.as_markup()

    # ------------------------------------------------------------------
    # Contact
    # ------------------------------------------------------------------

    def contact_buttons(self) -> InlineKeyboardMarkup:
        """Call, WhatsApp, Directions, Website (2×2 grid) + Back.

        All contact buttons use callback data; the handler is responsible
        for opening phone links, WhatsApp deep-links, map URLs, etc.
        """
        builder = InlineKeyboardBuilder()
        builder.button(text=self.tpl.BTN_CALL_US, callback_data="contact:call")
        builder.button(text=self.tpl.BTN_WHATSAPP, callback_data="contact:whatsapp")
        builder.button(text=self.tpl.BTN_GET_DIRECTIONS, callback_data="contact:directions")
        builder.button(text=self.tpl.BTN_VISIT_WEBSITE, callback_data="contact:website")
        builder.button(text=self.tpl.BTN_BACK, callback_data=CallbackPatterns.MENU_HOME)
        builder.adjust(2, 2, 1)
        return builder.as_markup()

    # ------------------------------------------------------------------
    # Generic
    # ------------------------------------------------------------------

    def back_button(
        self,
        callback_data: str = CallbackPatterns.MENU_HOME,
    ) -> InlineKeyboardMarkup:
        """Single *Back* button with a configurable callback target."""
        builder = InlineKeyboardBuilder()
        builder.button(text=self.tpl.BTN_BACK, callback_data=callback_data)
        return builder.as_markup()

    def cancel_button(self) -> InlineKeyboardMarkup:
        """Single *Cancel* button (fires ``book:cancel``)."""
        builder = InlineKeyboardBuilder()
        builder.button(text=self.tpl.BTN_CANCEL, callback_data=CallbackPatterns.BOOK_CANCEL)
        return builder.as_markup()