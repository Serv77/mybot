"""
Validation utilities for RUS ELITE SPA Telegram Bot.

All validators return strict boolean / parsed values and are safe to
call from any layer (handlers, middleware, background tasks).
"""

from __future__ import annotations

import re
from datetime import date, time
from typing import Optional

# Maximum allowed length for free-text inputs (e.g. names, notes).
_MAX_TEXT_LENGTH = 500

# ---------------------------------------------------------------------------
# Phone (UAE-strict)
# ---------------------------------------------------------------------------

# After stripping +971/971 prefix and all formatting chars,
# a valid UAE number must be exactly 10 digits starting with "05".
_UAE_PHONE_FINAL_RE = re.compile(r"^05\d{8}$")

# International prefix patterns (must be checked before digit stripping)
_UAE_INTL_PREFIX_RE = re.compile(r"^(?:\+?971)")


def _normalize_uae_phone(phone: str) -> str | None:
    """Strip formatting and UAE country code, returning raw digits or *None*.

    Always returns a string starting with ``05`` (10 digits) for valid
    numbers, or *None* if the input cannot be normalised.
    """
    phone = phone.strip()

    # Detect whether an international prefix (+971 / 971) is present
    had_intl_prefix = bool(_UAE_INTL_PREFIX_RE.match(phone))

    # Remove international prefix if present
    phone = _UAE_INTL_PREFIX_RE.sub("", phone)

    # Strip all spaces, dashes, parentheses
    phone = re.sub(r"[\s\-()]", "", phone)

    if not phone or not phone.isdigit():
        return None

    # If the international prefix was stripped, the remainder starts with
    # '5' and is 9 digits.  Prepend '0' to get the 10-digit local format.
    if had_intl_prefix:
        if len(phone) == 9 and phone.startswith("5"):
            phone = "0" + phone
        else:
            return None

    return phone


def validate_phone(phone: str) -> bool:
    """Return *True* only for valid UAE mobile numbers.

    Accepted formats (all equivalent):
    - ``0501234567``
    - ``05 012 34567``
    - ``05-012-34567``
    - ``+971501234567``
    - ``+971 50 123 4567``

    Rules (strict):
    - Must resolve to exactly **10 digits** starting with ``05``.
    - ``+971`` / ``971`` prefix is accepted and stripped before validation.
    - Anything else (wrong prefix, wrong length, non-numeric junk) is rejected.
    """
    if not phone or not isinstance(phone, str):
        return False

    digits = _normalize_uae_phone(phone)
    if digits is None:
        return False

    return bool(_UAE_PHONE_FINAL_RE.match(digits))


def validate_uae_phone(phone: str) -> tuple[bool, str]:
    """Validate UAE phone number. Returns (is_valid, normalized_phone).

    Normalized format: ``05XXXXXXXX`` (10 digits, no spaces/dashes).

    If *phone* is invalid, returns ``(False, "")``.
    """
    if not phone or not isinstance(phone, str):
        return False, ""

    digits = _normalize_uae_phone(phone)
    if digits is None or not _UAE_PHONE_FINAL_RE.match(digits):
        return False, ""

    return True, digits


# ---------------------------------------------------------------------------
# Name
# ---------------------------------------------------------------------------

# Letters (Latin + Cyrillic + Arabic), spaces, hyphens, apostrophes
_NAME_RE = re.compile(
    r"^[\w\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF"
    r"\uFB50-\uFDFF\uFE70-\uFEFF\s\-']{2,128}$",
    re.UNICODE,
)

# Digits inside a name string are never valid.
_DIGIT_RE = re.compile(r"\d")


def validate_name(name: str) -> bool:
    """Return *True* if *name* is 2–128 characters of allowed characters.

    Allowed: Latin/Cyrillic/Arabic letters, spaces, hyphens, apostrophes.
    **No digits** are permitted anywhere in the name.
    """
    if not name or not isinstance(name, str):
        return False

    name = name.strip()

    # Length bounds
    if len(name) < 2 or len(name) > 128:
        return False

    # Reject any digits
    if _DIGIT_RE.search(name):
        return False

    return bool(_NAME_RE.match(name))


# ---------------------------------------------------------------------------
# Email
# ---------------------------------------------------------------------------

_EMAIL_RE = re.compile(
    r"^[a-zA-Z0-9!#$%&'*+/=?^_`{|}~-]+"
    r"(?:\.[a-zA-Z0-9!#$%&'*+/=?^_`{|}~-]+)*"
    r"@"
    r"(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+"
    r"[a-zA-Z]{2,}$"
)


def validate_email(email: str) -> bool:
    """Return *True* if *email* matches a strict email pattern.

    Requirements:
    - Valid local part (at least one character before ``@``).
    - Valid domain part with **at least one dot**.
    - TLD of at least 2 alphabetic characters.
    - Maximum length of 254 characters (RFC 5321).
    - Rejects malformed inputs like ``test@``, ``@test.com``, ``a@b.c``.
    """
    if not email or not isinstance(email, str):
        return False

    email = email.strip()

    # RFC 5321 maximum length
    if len(email) > 254:
        return False

    # Must contain exactly one @
    if email.count("@") != 1:
        return False

    local, _, domain = email.partition("@")

    # Local and domain must both be non-empty
    if not local or not domain:
        return False

    # Domain must contain at least one dot
    if "." not in domain:
        return False

    # TLD must be at least 2 characters
    tld = domain.rsplit(".", 1)[-1]
    if len(tld) < 2 or not tld.isalpha():
        return False

    # Full structural check via regex
    return bool(_EMAIL_RE.match(email))


# ---------------------------------------------------------------------------
# PIN
# ---------------------------------------------------------------------------

_PIN_RE = re.compile(r"^\d{4}$")


def validate_pin(pin: str) -> bool:
    """Return *True* if *pin* is exactly 4 digits."""
    if not pin or not isinstance(pin, str):
        return False
    return bool(_PIN_RE.match(pin.strip()))


# ---------------------------------------------------------------------------
# Time  (HH:MM)
# ---------------------------------------------------------------------------

_TIME_FORMATS = ["%H:%M", "%H:%M"]


def validate_time(time_str: str) -> Optional[time]:
    """Parse ``HH:MM`` and return a :class:`datetime.time`, or *None*."""
    if not time_str or not isinstance(time_str, str):
        return None

    time_str = time_str.strip()
    try:
        hour, minute = time_str.split(":")
        hour = int(hour)
        minute = int(minute)
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            return time(hour=hour, minute=minute)
    except (ValueError, IndexError):
        pass

    return None


# ---------------------------------------------------------------------------
# Date  (YYYY-MM-DD)
# ---------------------------------------------------------------------------


def validate_date(date_str: str) -> Optional[date]:
    """Parse ``YYYY-MM-DD`` and return a :class:`datetime.date`, or *None*."""
    if not date_str or not isinstance(date_str, str):
        return None

    date_str = date_str.strip()
    try:
        parts = date_str.split("-")
        if len(parts) != 3:
            return None
        year, month, day = int(parts[0]), int(parts[1]), int(parts[2])
        return date(year=year, month=month, day=day)
    except (ValueError, IndexError):
        return None


# ---------------------------------------------------------------------------
# Booking reference
# ---------------------------------------------------------------------------

_BOOKING_REF_RE = re.compile(r"^[A-Z0-9]{8}$")


def validate_booking_ref(ref: str) -> bool:
    """Return *True* if *ref* is exactly 8 uppercase alphanumeric chars."""
    if not ref or not isinstance(ref, str):
        return False
    return bool(_BOOKING_REF_RE.match(ref.strip()))


# ---------------------------------------------------------------------------
# Input sanitisation
# ---------------------------------------------------------------------------

# Characters that are never meaningful in user-submitted free text and
# could be used for injection or markup abuse.
_DANGEROUS_CHARS_RE = re.compile(
    r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]"  # control characters
    r"|[<>]"  # HTML/XML tags
)

# Telegram MarkdownV2 special characters that we strip when the input is
# meant to be used in plain-text contexts.
_MARKDOWN_V2_SPECIALS = re.compile(r"[_*[\]()~`>#+\-=|{}.!]")


def sanitize_input(text: str) -> str:
    """Remove dangerous / control characters and enforce a length limit.

    The function:
    1. Strips leading/trailing whitespace.
    2. Removes ASCII control characters (except ``\\n``, ``\\t``, ``\\r``).
    3. Removes ``<`` and ``>`` to prevent HTML injection in messages.
    4. Collapses consecutive whitespace into a single space.
    5. Truncates to :data:`_MAX_TEXT_LENGTH` characters.
    """
    if not text or not isinstance(text, str):
        return ""

    text = text.strip()

    # Remove dangerous control chars but keep \n, \t, \r
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)

    # Strip angle brackets
    text = text.replace("<", "").replace(">", "")

    # Collapse whitespace (preserve newlines)
    lines = text.splitlines()
    cleaned_lines: list[str] = []
    for line in lines:
        cleaned = re.sub(r"[ \t]+", " ", line).strip()
        if cleaned:
            cleaned_lines.append(cleaned)
    text = "\n".join(cleaned_lines)

    # Enforce max length
    if len(text) > _MAX_TEXT_LENGTH:
        text = text[:_MAX_TEXT_LENGTH].rsplit(" ", 1)[0]  # avoid mid-word cut

    return text


# ---------------------------------------------------------------------------
# Rate-limit key helper
# ---------------------------------------------------------------------------


def rate_limit_key(user_id: int, window: str = "minute") -> str:
    """Build a Redis / in-memory rate-limit key.

    Parameters
    ----------
    user_id:
        The Telegram user id.
    window:
        One of ``"minute"``, ``"hour"``, ``"day"``.
    """
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc)

    if window == "minute":
        bucket = now.strftime("%Y%m%d%H%M")
    elif window == "hour":
        bucket = now.strftime("%Y%m%d%H")
    elif window == "day":
        bucket = now.strftime("%Y%m%d")
    else:
        bucket = now.strftime("%Y%m%d%H%M")

    return f"rl:{user_id}:{window}:{bucket}"