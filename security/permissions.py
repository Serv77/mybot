"""
Role-Based Access Control (RBAC) for RUS ELITE SPA Telegram Bot.

Admins are identified by their ``telegram_id`` being present in
:pydata:`config.bot_config.ADMIN_IDS`.  The system supports three roles
with a hierarchical permission model:

* ``super_admin``  – full access including settings management.
* ``admin``        – all permissions *except* settings management.
* ``user``         – no admin permissions.

Usage with aiogram handlers::

    @router.message(F.text == "/admin")
    @require_admin(Permission.ANALYTICS_VIEW)
    async def admin_analytics(message: Message):
        ...
"""

from __future__ import annotations

import functools
import logging
from typing import TYPE_CHECKING, Any, Callable, Optional

from config import bot_config

if TYPE_CHECKING:
    from aiogram import Bot
    from aiogram.types import Message

    from database.models import User

logger = logging.getLogger(__name__)


# ===================================================================
# Permission constants
# ===================================================================


class Permission:
    """Granular permission identifiers used throughout the admin panel."""

    ADMIN_ACCESS = "admin_access"
    USER_MANAGE = "user_manage"
    APPOINTMENT_MANAGE = "appointment_manage"
    CONTENT_MANAGE = "content_manage"
    EXPORT_DATA = "export_data"
    BROADCAST = "broadcast"
    ANALYTICS_VIEW = "analytics_view"
    SETTINGS_MANAGE = "settings_manage"


# ===================================================================
# Role definitions
# ===================================================================


class Role:
    """Role identifiers with their associated permission sets."""

    SUPER_ADMIN = "super_admin"
    ADMIN = "admin"
    USER = "user"

    PERMISSIONS: dict[str, list[str]] = {
        "super_admin": [
            Permission.ADMIN_ACCESS,
            Permission.USER_MANAGE,
            Permission.APPOINTMENT_MANAGE,
            Permission.CONTENT_MANAGE,
            Permission.EXPORT_DATA,
            Permission.BROADCAST,
            Permission.ANALYTICS_VIEW,
            Permission.SETTINGS_MANAGE,
        ],
        "admin": [
            Permission.ADMIN_ACCESS,
            Permission.USER_MANAGE,
            Permission.APPOINTMENT_MANAGE,
            Permission.CONTENT_MANAGE,
            Permission.EXPORT_DATA,
            Permission.BROADCAST,
            Permission.ANALYTICS_VIEW,
            # NOTE: settings_manage is intentionally excluded for admin
        ],
        "user": [],
    }


# ===================================================================
# Helpers
# ===================================================================


def _get_user_role(user: "User") -> str:
    """Determine the role for a given :class:`User`.

    The logic is:
    1. If the user's ``telegram_id`` is in ``bot_config.ADMIN_IDS`` → ``super_admin``.
    2. Else if the user has ``is_admin`` flag set → ``admin``.
    3. Otherwise → ``user``.
    """
    if user.telegram_id in bot_config.ADMIN_IDS:
        return Role.SUPER_ADMIN

    if getattr(user, "is_admin", False):
        return Role.ADMIN

    return Role.USER


def has_permission(user: "User", permission: str) -> bool:
    """Return *True* if *user* has the requested *permission*.

    Parameters
    ----------
    user:
        A SQLAlchemy :class:`~database.models.User` instance.
    permission:
        One of the constants defined in :class:`Permission`.

    Notes
    -----
    A user whose ``telegram_id`` appears in
    :pydata:`config.bot_config.ADMIN_IDS` is always treated as a
    ``super_admin`` regardless of the ``is_admin`` database flag.
    """
    role = _get_user_role(user)
    return permission in Role.PERMISSIONS.get(role, [])


def is_admin(user: "User") -> bool:
    """Return *True* if *user* has *any* admin-level role."""
    role = _get_user_role(user)
    return role in (Role.SUPER_ADMIN, Role.ADMIN)


# ===================================================================
# Decorator for aiogram handlers
# ===================================================================


def require_admin(permission: str | None = None):
    """Decorator factory that gates an aiogram handler to admins.

    Parameters
    ----------
    permission:
        If provided, the admin must also hold this specific permission.
        If *None*, any admin (``super_admin`` or ``admin``) is allowed.

    Returns
    -------
    Callable
        A decorator suitable for use on aiogram message / callback
        handlers.

    Behaviour
    ---------
    * **Admin** → the original handler is called.
    * **Non-admin** → a warning is logged and the message/callback is
      silently ignored (returns *None*).  No reply is sent so that the
      bot does not leak information about which commands exist.

    The decorator inspects the first positional argument; for message
    handlers this is :class:`~aiogram.types.Message`, for callback query
    handlers this is :class:`~aiogram.types.CallbackQuery`.  The
    ``from_user`` attribute is used to look up the ``telegram_id``.

    .. note::
        This decorator does **not** perform a database lookup on its
        own.  It relies on the handler (or prior middleware) having
        placed a ``User`` object in the ``message.user`` / ``query.user``
        attribute.  Make sure your middleware sets this.
    """

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            # Resolve the aiogram event object from positional args.
            event = args[0] if args else None
            user_obj: Optional["User"] = None

            # aiogram 3.x passes (message,) or (callback_query, ...)
            # The middleware is expected to attach .user attribute.
            if event is not None:
                user_obj = getattr(event, "user", None)

            if user_obj is None:
                # Fallback: try extracting telegram_id from the event's
                # from_user and check against ADMIN_IDS directly.
                from_user = getattr(event, "from_user", None)
                if from_user is not None:
                    tid = from_user.id
                    if tid not in bot_config.ADMIN_IDS:
                        logger.warning(
                            "Non-admin user %s attempted to access "
                            "admin endpoint (no DB user loaded).",
                            tid,
                        )
                        return None
                    # Admin confirmed via config – let through
                    return await func(*args, **kwargs)

                logger.warning(
                    "require_admin: could not determine user from event. "
                    "Handler=%s",
                    func.__name__,
                )
                return None

            # We have a User ORM object
            if not is_admin(user_obj):
                logger.warning(
                    "Non-admin user id=%s telegram_id=%s attempted admin access.",
                    getattr(user_obj, "id", "?"),
                    user_obj.telegram_id,
                )
                return None

            if permission is not None and not has_permission(user_obj, permission):
                logger.warning(
                    "Admin user id=%s telegram_id=%s lacks permission '%s'.",
                    getattr(user_obj, "id", "?"),
                    user_obj.telegram_id,
                    permission,
                )
                return None

            return await func(*args, **kwargs)

        return wrapper

    return decorator