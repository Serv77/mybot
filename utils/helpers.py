"""
General-purpose helper functions for RUS ELITE SPA Telegram Bot.

All formatting functions support English (``"en"``) and Arabic (``"ar"``)
and produce strings ready to be embedded in Telegram messages.
"""

from __future__ import annotations

import html
import uuid
from datetime import date, datetime, time, timedelta
from typing import List, Optional

from zoneinfo import ZoneInfo

from config import bot_config

# ===================================================================
# Arabic localisation data
# ===================================================================

_AR_MONTHS = [
    "يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
    "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر",
]

_EN_MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]

_EN_DAYS_SHORT = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
_AR_DAYS_SHORT = ["إثنين", "ثلاثاء", "أربعاء", "خميس", "جمعة", "سبت", "أحد"]

_EN_DAYS_FULL = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

_AR_PERIODS = {
    (0, 4): "صباحاً",
    (4, 12): "صباحاً",
    (12, 12): "ظهراً",
    (12, 17): "مساءً",
    (17, 24): "مساءً",
}

_UAE_TZ = ZoneInfo("Asia/Dubai")
_UAE_VAT_RATE = 0.05


# ===================================================================
# Price formatting
# ===================================================================


def format_price(amount, currency: str = "AED", lang: str = "en") -> str:
    """Format a numeric *amount* as a human-readable price string.

    Examples
    --------
    >>> format_price(1250)
    '1,250 AED'
    >>> format_price(1250, lang="ar")
    '1,250 درهم'
    """
    formatted = f"{amount:,.0f}"

    if lang == "ar":
        currency_label = "درهم" if currency == "AED" else currency
        return f"{formatted} {currency_label}"

    return f"{formatted} {currency}"


# ===================================================================
# Date formatting
# ===================================================================


def format_date(d: date, lang: str = "en") -> str:
    """Format a :class:`datetime.date` in a human-friendly way.

    English: ``"January 15, 2024"``
    Arabic:  ``"15 يناير 2024"``
    """
    if lang == "ar":
        return f"{d.day} {_AR_MONTHS[d.month - 1]} {d.year}"

    return f"{_EN_MONTHS[d.month - 1]} {d.day}, {d.year}"


# ===================================================================
# Time formatting
# ===================================================================


def _period_ar(hour: int) -> str:
    """Return the Arabic period string for a given 24h *hour*."""
    for (lo, hi), label in _AR_PERIODS.items():
        if lo <= hour < hi:
            return label
    return "صباحاً"


def format_time(t: time, lang: str = "en") -> str:
    """Format a :class:`datetime.time` as a 12-hour clock string.

    English: ``"2:00 PM"``
    Arabic:  ``"2:00 مساءً"``
    """
    if lang == "ar":
        h = t.hour
        period = _period_ar(h)
        display_h = h % 12
        if display_h == 0:
            display_h = 12
        return f"{display_h}:{t.minute:02d} {period}"

    # English 12-hour
    period = "AM" if t.hour < 12 else "PM"
    display_h = t.hour % 12
    if display_h == 0:
        display_h = 12
    return f"{display_h}:{t.minute:02d} {period}"


# ===================================================================
# Combined datetime formatting
# ===================================================================


def format_datetime(dt: datetime, lang: str = "en") -> str:
    """Format a :class:`datetime.datetime` combining date and time.

    English: ``"January 15, 2024 at 2:00 PM"``
    Arabic:  ``"15 يناير 2024 في 2:00 مساءً"``
    """
    d_str = format_date(dt.date(), lang=lang)
    t_str = format_time(dt.time(), lang=lang)

    if lang == "ar":
        return f"{d_str} في {t_str}"

    return f"{d_str} at {t_str}"


# ===================================================================
# Duration formatting
# ===================================================================


def format_duration(minutes: int, lang: str = "en") -> str:
    """Format a duration in *minutes* as a human-readable string.

    English: ``"1h 30min"``
    Arabic:  ``"ساعة و30 دقيقة"``
    """
    if minutes < 60:
        if lang == "ar":
            return f"{minutes} دقيقة"
        return f"{minutes}min"

    hours = minutes // 60
    remaining = minutes % 60

    if remaining == 0:
        if lang == "ar":
            if hours == 1:
                return "ساعة واحدة"
            elif hours == 2:
                return "ساعتين"
            elif 3 <= hours <= 10:
                return f"{hours} ساعات"
            else:
                return f"{hours} ساعة"
        return f"{hours}h"

    if lang == "ar":
        h_word = "ساعة" if hours == 1 else "ساعات"
        return f"{h_word} و{remaining} دقيقة"

    return f"{hours}h {remaining}min"


# ===================================================================
# Star rating
# ===================================================================


def format_stars(rating: float) -> str:
    """Return a 5-star visual rating string.

    >>> format_stars(3.5)
    '⭐⭐⭐⭐☆'
    """
    full = int(rating)
    has_half = (rating - full) >= 0.5

    if has_half:
        full += 1  # round up for display

    filled = "⭐" * full
    empty = "☆" * (5 - full)
    return filled + empty


# ===================================================================
# Booking reference generation
# ===================================================================


def generate_booking_ref() -> str:
    """Generate a unique 8-character uppercase alphanumeric reference.

    Uses UUID4 converted to base-36 and uppercased.
    """
    raw = uuid.uuid4().hex.upper()[:8]
    return raw


# ===================================================================
# Date option buttons
# ===================================================================


def generate_date_options(days_ahead: int = 14, lang: str = "en") -> List[str]:
    """Return a list of date strings suitable for inline keyboard buttons.

    Only includes dates that fall on working days (per config).

    English format: ``"Jan 15 (Mon)"``
    Arabic format:  ``"15 يناير (إثنين)"``

    Parameters
    ----------
    days_ahead:
        How many days into the future to offer.
    lang:
        ``"en"`` or ``"ar"``.
    """
    today = get_dubai_now().date()
    options: List[str] = []

    for i in range(1, days_ahead + 1):
        d = today + timedelta(days=i)
        if not is_working_day(d):
            continue

        if lang == "ar":
            text = f"{d.day} {_AR_MONTHS[d.month - 1]} ({_AR_DAYS_SHORT[d.weekday()]})"
        else:
            short_month = _EN_MONTHS[d.month - 1][:3]
            text = f"{short_month} {d.day} ({_EN_DAYS_SHORT[d.weekday()]})"

        options.append(text)

    return options


# ===================================================================
# Time slot generation
# ===================================================================


def generate_time_slots(
    start_hour: int = 10,
    end_hour: int = 24,
    booked_slots: Optional[list] = None,
    lang: str = "en",
    service_duration: int = 60,
    slot_interval: int = 30,
) -> List[dict]:
    """Generate available time slots for a booking.

    Each slot is a dict with:
    - ``"time"``: ``HH:MM`` 24-hour string (e.g. ``"14:00"``)
    - ``"label"``: formatted for display (e.g. ``"2:00 PM"``)
    - ``"available"``: *True* if not in *booked_slots* (and not blocked
      by an adjacent booking that overlaps with the service duration)

    Parameters
    ----------
    start_hour:
        First bookable hour (default from config: ``10``).
    end_hour:
        Hour at which booking stops.  ``0`` or ``24`` means midnight.
    booked_slots:
        List of ``HH:MM`` strings already taken.
    lang:
        ``"en"`` or ``"ar"``.
    service_duration:
        Duration of the selected service in minutes.  A slot is marked
        unavailable if a neighbouring booking overlaps within this window.
    slot_interval:
        Interval between slots in minutes (default ``30``).
    """
    if booked_slots is None:
        booked_slots = []

    # Normalise booked_slots and compute their end times for overlap checks
    booked_set: set[str] = set()
    booked_end_times: list[tuple[time, time]] = []  # (start, end) of each booking

    for s in booked_slots:
        s = s.strip()
        if not s:
            continue
        booked_set.add(s)
        # Parse start time
        try:
            parts = s.split(":")
            h, m = int(parts[0]), int(parts[1])
            start_t = time(hour=h, minute=m)
            # Estimate booking end: assume 60 min if not known
            end_t = (datetime.combine(date.today(), start_t) + timedelta(minutes=60)).time()
            booked_end_times.append((start_t, end_t))
        except (ValueError, IndexError):
            pass

    # Read from config if defaults are passed
    if start_hour == 10 and end_hour == 24:
        try:
            cfg_start = int(bot_config.WORKING_HOURS_START.split(":")[0])
            cfg_end = int(bot_config.WORKING_HOURS_END.split(":")[0])
            start_hour = cfg_start
            end_hour = cfg_end
        except (ValueError, IndexError):
            pass

    # Handle midnight: end_hour=0 means 24
    if end_hour == 0:
        end_hour = 24

    slots: List[dict] = []

    # Generate slots at the configured interval
    current_minutes = start_hour * 60
    end_minutes = end_hour * 60

    while current_minutes < end_minutes:
        h = current_minutes // 60
        m = current_minutes % 60
        time_str = f"{h:02d}:{m:02d}"
        t = time(hour=h, minute=m)
        label = format_time(t, lang=lang)

        # Check availability: the slot itself must not be booked, AND
        # no existing booking should overlap with [slot_start, slot_start + service_duration)
        slot_end_minutes = current_minutes + service_duration
        available = True

        if time_str in booked_set:
            available = False
        else:
            # Check overlap with each booked slot
            for bk_start, bk_end in booked_end_times:
                bk_start_min = bk_start.hour * 60 + bk_start.minute
                bk_end_min = bk_end.hour * 60 + bk_end.minute
                # Overlap if intervals intersect
                if current_minutes < bk_end_min and slot_end_minutes > bk_start_min:
                    available = False
                    break

        slots.append({
            "time": time_str,
            "label": label,
            "available": available,
        })

        current_minutes += slot_interval

    return slots


# ===================================================================
# Date parsing from button text
# ===================================================================

# English: "Jan 15 (Mon)" or "Jan 15"
_EN_DATE_BTN_RE = r"^([A-Za-z]{3})\s+(\d{1,2})(?:\s+\([A-Za-z]{3}\))?$"
# Arabic: "15 يناير (إثنين)" or "15 يناير"
_AR_DATE_BTN_RE = r"^(\d{1,2})\s+(.+?)(?:\s+\(.+?\))?$"


def parse_date_from_button(date_text: str) -> Optional[date]:
    """Parse a date button label back into a :class:`datetime.date`.

    Accepts:
    - English: ``"Jan 15 (Mon)"`` or ``"Jan 15"``
    - Arabic:  ``"15 يناير (إثنين)"`` or ``"15 يناير"``
    - ISO:     ``"2024-01-15"``
    """
    import re

    if not date_text:
        return None

    date_text = date_text.strip()

    # Try ISO format first
    if re.match(r"^\d{4}-\d{2}-\d{2}$", date_text):
        try:
            parts = date_text.split("-")
            return date(int(parts[0]), int(parts[1]), int(parts[2]))
        except ValueError:
            return None

    current_year = get_dubai_now().year

    # Try English format: "Jan 15 (Mon)"
    m = re.match(_EN_DATE_BTN_RE, date_text)
    if m:
        month_str = m.group(1)
        day_str = m.group(2)
        try:
            month_idx = _EN_MONTHS.index(month_str.capitalize())
            # Also check 3-letter abbreviations
            if month_idx == -1:
                for i, name in enumerate(_EN_MONTHS):
                    if name[:3].lower() == month_str.lower():
                        month_idx = i
                        break
            if month_idx == -1:
                return None
            return date(year=current_year, month=month_idx + 1, day=int(day_str))
        except (ValueError, IndexError):
            return None

    # Try Arabic format: "15 يناير (إثنين)"
    m = re.match(_AR_DATE_BTN_RE, date_text)
    if m:
        day_str = m.group(1)
        month_str = m.group(2).strip()
        try:
            month_idx = _AR_MONTHS.index(month_str)
            return date(year=current_year, month=month_idx + 1, day=int(day_str))
        except ValueError:
            return None

    return None


# ===================================================================
# Working-day / working-hours checks
# ===================================================================


def is_working_day(d: date) -> bool:
    """Return *True* if *d* falls on a configured working day.

    Compares the full English day name (``"Monday"``, ``"Tuesday"``, …)
    against :pydata:`config.bot_config.WORKING_DAYS`.
    """
    day_full = _EN_DAYS_FULL[d.weekday()]
    return day_full in bot_config.WORKING_DAYS


def is_working_hours(t: time) -> bool:
    """Return *True* if *t* falls within configured working hours.

    Handles the midnight edge case: if ``working_hours_end`` is
    ``"00:00"``, it is treated as ``24:00`` (end of day).
    """
    try:
        start_parts = bot_config.WORKING_HOURS_START.split(":")
        end_parts = bot_config.WORKING_HOURS_END.split(":")
        start = time(hour=int(start_parts[0]), minute=int(start_parts[1]))
        end = time(hour=int(end_parts[0]), minute=int(end_parts[1]))
    except (ValueError, IndexError):
        return True  # fallback: allow if config is bad

    # Handle midnight case: 00:00 means 24:00
    if end == time(0, 0):
        end = time(23, 59, 59)

    if start <= end:
        return start <= t <= end
    else:
        # Overnight shift (e.g. 22:00 – 06:00)
        return t >= start or t <= end


# ===================================================================
# HTML escaping
# ===================================================================


def escape_html(text: str) -> str:
    """Escape *text* for safe inclusion in Telegram HTML messages.

    Converts ``&``, ``<``, ``>`` to their HTML entity equivalents.
    """
    return html.escape(text, quote=False)


# ===================================================================
# Text truncation / splitting
# ===================================================================


def truncate_text(text: str, max_length: int = 4096) -> str:
    """Truncate *text* to *max_length*, trying not to cut mid-word.

    If the text is already short enough it is returned unchanged.
    An ellipsis ``"…"`` is appended when truncation occurs.
    """
    if len(text) <= max_length:
        return text

    # Leave room for ellipsis
    limit = max_length - 1
    truncated = text[:limit]

    # Try to break at the last space
    last_space = truncated.rfind(" ")
    if last_space > limit * 0.7:  # only break if we don't lose too much
        truncated = truncated[:last_space]

    return truncated + "…"


def split_long_message(text: str, max_length: int = 4096) -> List[str]:
    """Split *text* into chunks of at most *max_length* characters.

    Tries to break at newline boundaries first, then at spaces,
    and finally falls back to a hard cut.
    """
    if len(text) <= max_length:
        return [text]

    chunks: List[str] = []

    while text:
        if len(text) <= max_length:
            chunks.append(text)
            break

        # Try newline break
        nl_pos = text.rfind("\n", 0, max_length)
        if nl_pos > max_length * 0.5:
            chunks.append(text[:nl_pos])
            text = text[nl_pos + 1:]  # skip the newline
            continue

        # Try space break
        sp_pos = text.rfind(" ", 0, max_length)
        if sp_pos > max_length * 0.5:
            chunks.append(text[:sp_pos])
            text = text[sp_pos + 1:]  # skip the space
            continue

        # Hard cut
        chunks.append(text[:max_length])
        text = text[max_length:]

    return chunks


# ===================================================================
# Timezone helpers
# ===================================================================


def get_dubai_now() -> datetime:
    """Return the current datetime in the Dubai timezone (Asia/Dubai)."""
    return datetime.now(_UAE_TZ)


# ===================================================================
# Price / tax helpers
# ===================================================================


def calculate_price_with_tax(price: float, includes_tax: bool) -> float:
    """Calculate the final price respecting UAE 5% VAT.

    Parameters
    ----------
    price:
        The listed price.
    includes_tax:
        If *True*, the *price* already includes VAT – return as-is.
        If *False*, add 5% VAT and return the total.

    Returns
    -------
    float
        The final amount the customer pays.
    """
    if includes_tax:
        return price

    return round(price * (1 + _UAE_VAT_RATE), 2)