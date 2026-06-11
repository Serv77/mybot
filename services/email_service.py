"""
Email service for RUS ELITE SPA Telegram Bot.

Sends transactional emails (welcome, booking confirmation, cancellation)
using ``aiosmtplib`` with HTML templates loaded from the ``emails/``
directory via ``aiofiles``, or from the database ``EmailTemplate`` table.
"""

from __future__ import annotations

import os
from email.message import EmailMessage
from pathlib import Path
from typing import Optional

import aiofiles
import aiosmtplib
from loguru import logger
from sqlalchemy import select

from config import bot_config

# Base directory for email HTML templates (relative to project root)
_TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "emails"


class EmailService:
    """Async email sender backed by ``aiosmtplib``."""

    def __init__(self) -> None:
        self.host: str = bot_config.SMTP_HOST
        self.port: int = bot_config.SMTP_PORT
        self.user: str = bot_config.SMTP_USER
        self.password: str = bot_config.SMTP_PASSWORD
        self.from_addr: str = bot_config.SMTP_FROM
        self.from_name: str = bot_config.SMTP_FROM_NAME
        self.use_tls: bool = bot_config.SMTP_USE_TLS

    # ------------------------------------------------------------------
    # Core send
    # ------------------------------------------------------------------

    async def send_email(
        self, to_email: str, subject: str, html_body: str
    ) -> bool:
        """Send an HTML email.  Returns *True* on success, *False* on failure."""
        if not self.user or not self.password:
            logger.warning("SMTP credentials not configured – email skipped")
            return False

        msg = EmailMessage()
        msg["From"] = f"{self.from_name} <{self.from_addr}>"
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.set_content(html_body, subtype="html", charset="utf-8")

        try:
            await aiosmtplib.send(
                msg,
                hostname=self.host,
                port=self.port,
                username=self.user,
                password=self.password,
                start_tls=self.use_tls,
                timeout=15,
            )
            logger.info("Email sent to {}", to_email)
            return True
        except aiosmtplib.SMTPAuthenticationError as exc:
            logger.warning(
                "SMTP auth failed for {}: {} — "
                "If using Gmail, ensure you are using an App Password (not your regular password). "
                "See: https://support.google.com/accounts/answer/185833",
                to_email, exc,
            )
            return False
        except aiosmtplib.SMTPException as exc:
            logger.warning("SMTP error sending email to {}: {}", to_email, exc)
            return False
        except Exception as exc:
            logger.warning("Unexpected error sending email to {}: {}", to_email, exc)
            return False

    # ------------------------------------------------------------------
    # Template loader
    # ------------------------------------------------------------------

    async def _load_template(self, template_name: str) -> str:
        """Read an HTML template file from the ``emails/`` directory."""
        path = _TEMPLATES_DIR / template_name
        try:
            async with aiofiles.open(path, mode="r", encoding="utf-8") as f:
                content = await f.read()
            return content
        except FileNotFoundError:
            logger.error("Email template not found: {}", path)
            raise
        except Exception as exc:
            logger.error("Error reading email template {}: {}", path, exc)
            raise

    # ------------------------------------------------------------------
    # Welcome email
    # ------------------------------------------------------------------

    async def send_welcome(
        self, user, language: str = "en"
    ) -> bool:
        """Send a welcome email to a newly registered user.

        Replaces ``{name}`` and ``{spa_name}`` in the template.
        """
        if not user.email:
            logger.debug("User id={} has no email – welcome email skipped", user.id)
            return False

        try:
            template_file = f"welcome_{language}.html"
            html = await self._load_template(template_file)
        except Exception:
            # Fallback to English if language template is missing
            try:
                html = await self._load_template("welcome_en.html")
            except Exception:
                return False

        spa_name = bot_config.SPA_NAME if language == "en" else bot_config.SPA_NAME_AR
        html = html.replace("{name}", user.full_name or "Guest")
        html = html.replace("{spa_name}", spa_name)

        subject = (
            f"Welcome to {bot_config.SPA_NAME}!"
            if language == "en"
            else f"مرحباً بك في {bot_config.SPA_NAME_AR}!"
        )

        return await self.send_email(user.email, subject, html)

    # ------------------------------------------------------------------
    # Booking confirmation email
    # ------------------------------------------------------------------

    async def send_booking_confirmation(
        self,
        user,
        booking,
        service,
        expert_name: str,
        language: str = "en",
    ) -> bool:
        """Send a booking-confirmation email.

        Replaces ``{name}``, ``{booking_id}``, ``{service_name}``,
        ``{date}``, ``{time}``, ``{duration}``, ``{expert_name}``,
        and ``{price}`` in the template.
        """
        if not user.email:
            logger.debug("User id={} has no email – booking email skipped", user.id)
            return False

        try:
            template_file = f"booking_{language}.html"
            html = await self._load_template(template_file)
        except Exception:
            try:
                html = await self._load_template("booking_en.html")
            except Exception:
                return False

        # Format service name based on language
        svc_name = service.name_ar if language == "ar" and service.name_ar else service.name_en

        # Format date
        date_str = booking.booking_date.strftime(
            "%d %b %Y" if language == "en" else "%Y/%m/%d"
        )

        # Format time
        time_str = booking.booking_time.strftime("%I:%M %p" if language == "en" else "%H:%M")

        # Format duration
        duration_str = f"{booking.duration} min"

        # Format price
        price_str = f"AED {booking.price:,.0f}"

        html = html.replace("{name}", user.full_name or "Guest")
        html = html.replace("{booking_id}", booking.booking_ref)
        html = html.replace("{service_name}", svc_name)
        html = html.replace("{date}", date_str)
        html = html.replace("{time}", time_str)
        html = html.replace("{duration}", duration_str)
        html = html.replace("{expert_name}", expert_name)
        html = html.replace("{price}", price_str)

        subject = (
            f"Booking Confirmed – {booking.booking_ref}"
            if language == "en"
            else f"تأكيد الحجز – {booking.booking_ref}"
        )

        return await self.send_email(user.email, subject, html)

    # ------------------------------------------------------------------
    # Cancellation confirmation email
    # ------------------------------------------------------------------

    async def send_cancellation_confirmation(
        self,
        user,
        booking,
        service,
        language: str = "en",
    ) -> bool:
        """Send a cancellation-confirmation email.

        Replaces ``{name}``, ``{booking_id}``, ``{service_name}``,
        ``{date}``, ``{time}``, and ``{expert_name}`` in the template.
        """
        if not user.email:
            logger.debug("User id={} has no email – cancel email skipped", user.id)
            return False

        try:
            template_file = f"cancel_{language}.html"
            html = await self._load_template(template_file)
        except Exception:
            try:
                html = await self._load_template("cancel_en.html")
            except Exception:
                return False

        # Format service name
        svc_name = service.name_ar if language == "ar" and service.name_ar else service.name_en

        # Format date
        date_str = booking.booking_date.strftime(
            "%d %b %Y" if language == "en" else "%Y/%m/%d"
        )

        # Format time
        time_str = booking.booking_time.strftime("%I:%M %p" if language == "en" else "%H:%M")

        # Expert name
        expert_name = "N/A"
        if booking.expert:
            expert_name = (
                booking.expert.name_ar
                if language == "ar" and booking.expert.name_ar
                else booking.expert.name
            )

        html = html.replace("{name}", user.full_name or "Guest")
        html = html.replace("{booking_id}", booking.booking_ref)
        html = html.replace("{service_name}", svc_name)
        html = html.replace("{date}", date_str)
        html = html.replace("{time}", time_str)
        html = html.replace("{expert_name}", expert_name)

        subject = (
            f"Booking Cancelled – {booking.booking_ref}"
            if language == "en"
            else f"تم إلغاء الحجز – {booking.booking_ref}"
        )

        return await self.send_email(user.email, subject, html)

    # ------------------------------------------------------------------
    # Database template support
    # ------------------------------------------------------------------

    async def send_templated_email(
        self, template_key: str, to_email: str, replacements: dict, language: str = "en"
    ) -> bool:
        """Send email using a database template.

        Args:
            template_key: The template key (e.g. "booking_confirm_en")
            to_email: Recipient email
            replacements: Dict of {placeholder: value} to replace in template
            language: Language code

        Falls back to file-based templates if DB template not found.
        """
        # Try DB template first
        from database.db_setup import get_session
        from database.models import EmailTemplate
        async with get_session() as session:
            result = await session.execute(
                select(EmailTemplate).where(
                    EmailTemplate.template_key == template_key,
                    EmailTemplate.is_active == True
                )
            )
            template = result.scalar_one_or_none()

        if template:
            html = template.body_html
            subject = template.subject_en if language == "en" else (template.subject_ar or template.subject_en)
            for key, value in replacements.items():
                html = html.replace(f"{{{key}}}", str(value))
            return await self.send_email(to_email, subject, html)

        # Fallback to existing file-based methods
        return False

    async def send_reminder_24h(self, user, booking, service, language: str = "en") -> bool:
        """Send 24-hour reminder email."""
        if not user.email:
            return False
        replacements = {
            "name": user.full_name or "Guest",
            "service_name": service.name_ar if language == "ar" else service.name_en,
            "date": booking.booking_date.strftime("%Y/%m/%d" if language == "ar" else "%d %b %Y"),
            "time": booking.booking_time.strftime("%H:%M" if language == "ar" else "%I:%M %p"),
            "booking_id": booking.booking_ref,
        }
        template_key = f"reminder_24h_{language}"
        return await self.send_templated_email(template_key, user.email, replacements, language)

    async def send_reminder_3h(self, user, booking, service, language: str = "en") -> bool:
        """Send 3-hour reminder email."""
        if not user.email:
            return False
        replacements = {
            "name": user.full_name or "Guest",
            "service_name": service.name_ar if language == "ar" else service.name_en,
            "time": booking.booking_time.strftime("%H:%M" if language == "ar" else "%I:%M %p"),
            "booking_id": booking.booking_ref,
        }
        template_key = f"reminder_3h_{language}"
        return await self.send_templated_email(template_key, user.email, replacements, language)

    async def send_welcome_templated(self, user, language: str = "en") -> bool:
        """Send welcome email using DB template (template 1)."""
        if not user.email:
            return False
        spa_name = bot_config.SPA_NAME_AR if language == "ar" else bot_config.SPA_NAME
        replacements = {"name": user.full_name or "Guest", "spa_name": spa_name}
        template_key = f"welcome_{language}_1"
        result = await self.send_templated_email(template_key, user.email, replacements, language)
        if not result:
            # Fallback to file-based
            return await self.send_welcome(user, language)
        return result

    async def send_alternative_booking(
        self, user, booking, service, expert_name, language="en"
    ) -> bool:
        """Send alternative booking confirmation email."""
        if not user.email:
            return False
        replacements = {
            "name": user.full_name or "Guest",
            "service_name": service.name_ar if language == "ar" else service.name_en,
            "date": booking.booking_date.strftime("%Y/%m/%d" if language == "ar" else "%d %b %Y"),
            "time": booking.booking_time.strftime("%H:%M" if language == "ar" else "%I:%M %p"),
            "duration": f"{booking.duration} min",
            "expert_name": expert_name,
            "price": f"AED {booking.price:,.0f}",
            "booking_id": booking.booking_ref,
        }
        template_key = f"booking_alt_confirm_{language}"
        return await self.send_templated_email(template_key, user.email, replacements, language)