"""
Middlewares for RUS ELITE SPA Bot
Logging, language detection, rate limiting, admin auth.
"""

import time
from typing import Callable, Dict, Any, Awaitable
from aiogram import BaseMiddleware
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import TelegramObject, Message, CallbackQuery
from loguru import logger

from config import bot_config


class LoggingMiddleware(BaseMiddleware):
    """Logs all incoming messages and callbacks with timing."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        start = time.time()

        if isinstance(event, Message):
            user = event.from_user
            logger.debug(
                f"MSG | TG:{user.id} | @{user.username or 'N/A'} | "
                f"{user.first_name} | Text: {(event.text or '')[:80]}"
            )
        elif isinstance(event, CallbackQuery):
            user = event.from_user
            logger.debug(
                f"CB | TG:{user.id} | @{user.username or 'N/A'} | "
                f"Data: {(event.data or 'N/A')[:80]}"
            )

        try:
            result = await handler(event, data)
            elapsed = time.time() - start
            if elapsed > 2.0:
                logger.warning(f"Slow handler: {elapsed:.2f}s")
            else:
                logger.debug(f"Handler completed in {elapsed:.3f}s")
            return result
        except Exception as e:
            elapsed = time.time() - start
            logger.error(f"Handler error ({elapsed:.3f}s): {e}", exc_info=True)
            raise


class LanguageMiddleware(BaseMiddleware):
    """Injects user language preference into handler data."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        user = None
        if isinstance(event, Message) and event.from_user:
            user = event.from_user
        elif isinstance(event, CallbackQuery) and event.from_user:
            user = event.from_user

        if user:
            try:
                from database.db_setup import get_session
                from services.user_service import UserService

                async with get_session() as session:
                    db_user = await UserService.get_by_telegram_id(session, user.id)
                    if db_user:
                        data["user_language"] = db_user.language
                        data["db_user"] = db_user
                        data["is_admin"] = user.id in bot_config.ADMIN_IDS
                    else:
                        data["user_language"] = bot_config.DEFAULT_LANGUAGE
                        data["is_admin"] = user.id in bot_config.ADMIN_IDS
            except Exception as e:
                logger.error(f"LanguageMiddleware error: {e}")
                data["user_language"] = bot_config.DEFAULT_LANGUAGE
                data["is_admin"] = user.id in bot_config.ADMIN_IDS

        return await handler(event, data)


class RateLimitMiddleware(BaseMiddleware):
    """Basic in-memory rate limiting per user."""

    def __init__(self, max_messages: int = 30, window_seconds: int = 60):
        self.max_messages = max_messages
        self.window_seconds = window_seconds
        self._user_messages: Dict[int, list] = {}

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        user = None
        if isinstance(event, Message) and event.from_user:
            user = event.from_user
        elif isinstance(event, CallbackQuery) and event.from_user:
            user = event.from_user

        if not user:
            return await handler(event, data)

        now = time.time()
        uid = user.id

        if uid not in self._user_messages:
            self._user_messages[uid] = []

        self._user_messages[uid] = [
            t for t in self._user_messages[uid] if now - t < self.window_seconds
        ]

        if len(self._user_messages[uid]) >= self.max_messages:
            logger.warning(f"Rate limit exceeded for user {uid}")
            if isinstance(event, Message):
                return
            elif isinstance(event, CallbackQuery):
                await event.answer("Too many requests. Please wait.", show_alert=True)
                return

        self._user_messages[uid].append(now)
        return await handler(event, data)


class ErrorHandler(BaseMiddleware):
    """Centralized error handler that prevents crashes.

    Silently swallows Telegram "message is not modified" errors which
    occur when an edit_text call does not actually change the content.
    All other errors are logged and the user is notified.
    """

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        try:
            return await handler(event, data)
        except TelegramBadRequest as e:
            # Silently ignore "message is not modified" — this is harmless
            if "message is not modified" in str(e).lower():
                logger.debug("Ignored Telegram 'message is not modified'")
                return None
            # Other Telegram API errors — log but don't crash
            logger.warning(f"Telegram API error: {e}")
            try:
                if isinstance(event, CallbackQuery):
                    await event.answer(
                        "An error occurred. Please try again.",
                        show_alert=True
                    )
            except Exception:
                pass
            return None
        except Exception as e:
            logger.error(f"Unhandled error: {e}", exc_info=True)

            # Try to notify user
            try:
                if isinstance(event, CallbackQuery):
                    await event.answer(
                        "An error occurred. Please try again.",
                        show_alert=True
                    )
                elif isinstance(event, Message):
                    from localization import get_templates
                    lang = data.get("user_language", "en")
                    tpl = get_templates(lang)
                    await event.answer(tpl.ERROR_GENERIC.format(
                        phone=bot_config.SPA_PHONE
                    ))
            except Exception:
                pass

            return None