"""
Admin-facing keyboard builders for the RUS ELITE SPA Telegram Bot.

All methods return ``InlineKeyboardMarkup``.  Callback data patterns
follow the ``admin:`` prefix convention defined in
:mod:`localization.constants.CallbackPatterns`.

Every callback_data value produced here has a matching handler in
``handlers/admin_handlers.py``.
"""

from __future__ import annotations

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder

from localization import get_templates
from localization.constants import CallbackPatterns


class AdminKeyboards:
    """Builds every admin-panel keyboard used by the RUS ELITE SPA bot.

    Parameters
    ----------
    lang:
        Language code (``"en"`` or ``"ar"``).  Defaults to ``"en"``.
    """

    def __init__(self, lang: str = "en") -> None:
        self.lang = lang
        self.tpl = get_templates(lang)

    # ------------------------------------------------------------------
    # Admin Panel (root)
    # ------------------------------------------------------------------

    def admin_panel(self) -> InlineKeyboardMarkup:
        """Top-level admin panel: 10 action buttons (2 cols) + Back.

        Layout::

            [📊 Statistics        ] [👥 Users            ]
            [📋 Appointments      ] [📝 Content Mgmt     ]
            [📥 Exports           ] [📢 Broadcast        ]
            [⚙️ Settings          ] [🔑 Change PIN       ]
            [🌐 Language          ] [📧 Email Templates  ]
            [↩️ Back to Menu      ]
        """
        builder = InlineKeyboardBuilder()
        builder.button(
            text=self.tpl.BTN_ADMIN_STATS,
            callback_data=CallbackPatterns.ADMIN_STATS,
        )
        builder.button(
            text=self.tpl.BTN_ADMIN_USERS,
            callback_data=CallbackPatterns.ADMIN_USERS,
        )
        builder.button(
            text=self.tpl.BTN_ADMIN_APPOINTMENTS,
            callback_data=CallbackPatterns.ADMIN_APPOINTMENTS,
        )
        builder.button(
            text=self.tpl.BTN_ADMIN_CONTENT,
            callback_data=CallbackPatterns.ADMIN_CONTENT,
        )
        builder.button(
            text=self.tpl.BTN_ADMIN_EXPORTS,
            callback_data=CallbackPatterns.ADMIN_EXPORTS,
        )
        builder.button(
            text=self.tpl.BTN_ADMIN_BROADCAST,
            callback_data=CallbackPatterns.ADMIN_BROADCAST,
        )
        builder.button(
            text=self.tpl.BTN_ADMIN_SETTINGS,
            callback_data=CallbackPatterns.ADMIN_SETTINGS,
        )
        builder.button(
            text=self.tpl.BTN_ADMIN_CHANGE_PIN,
            callback_data=CallbackPatterns.ADMIN_CHANGE_PIN,
        )
        builder.button(
            text="🌐 Language",
            callback_data="admin:language",
        )
        builder.button(
            text="📧 Email Templates",
            callback_data=CallbackPatterns.ADMIN_EMAIL_TEMPLATES,
        )
        builder.button(
            text=self.tpl.BTN_ADMIN_BACK,
            callback_data=CallbackPatterns.ADMIN_PANEL,
        )
        builder.adjust(2, 2, 2, 2, 2, 1)
        return builder.as_markup()

    # ------------------------------------------------------------------
    # Analytics / Statistics
    # ------------------------------------------------------------------

    def analytics_menu(self) -> InlineKeyboardMarkup:
        """Time-range selection for analytics + Back.

        Layout::

            [📊 This Week       ] [📊 This Month      ]
            [📊 All Time        ]
            [↩️ Back to Panel   ]
        """
        builder = InlineKeyboardBuilder()
        builder.button(
            text="📊 This Week",
            callback_data="admin:stats:week",
        )
        builder.button(
            text="📊 This Month",
            callback_data="admin:stats:month",
        )
        builder.button(
            text="📊 All Time",
            callback_data="admin:stats:all",
        )
        builder.button(
            text=self.tpl.BTN_ADMIN_BACK,
            callback_data=CallbackPatterns.ADMIN_PANEL,
        )
        builder.adjust(2, 1, 1)
        return builder.as_markup()

    # ------------------------------------------------------------------
    # User Management
    # ------------------------------------------------------------------

    def user_actions(
        self,
        user_id: int | str,
        telegram_id: int,
    ) -> InlineKeyboardMarkup:
        """Action buttons for a specific user + Back.

        Parameters
        ----------
        user_id:
            Internal database ID of the user.
        telegram_id:
            The user's Telegram ID (used in callback data for
            reliable lookups).

        Layout::

            [✏️ Edit Name       ] [✏️ Edit Phone      ]
            [🔄 Toggle Active  ] [🗑️ Delete User     ]
            [📋 View Bookings  ]
            [↩️ Back to Users   ]
        """
        builder = InlineKeyboardBuilder()
        builder.button(
            text="✏️ Edit Name",
            callback_data=f"admin:user_edit_name:{telegram_id}",
        )
        builder.button(
            text="✏️ Edit Phone",
            callback_data=f"admin:user_edit_phone:{telegram_id}",
        )
        builder.button(
            text="🔄 Toggle Active",
            callback_data=f"admin:user_toggle:{telegram_id}",
        )
        builder.button(
            text="🗑️ Delete User",
            callback_data=f"admin:user_delete:{telegram_id}",
        )
        builder.button(
            text="📋 View Bookings",
            callback_data=f"admin:user_bookings:{telegram_id}",
        )
        builder.button(
            text="↩️ Back to Users",
            callback_data=CallbackPatterns.ADMIN_USERS,
        )
        builder.adjust(2, 2, 1, 1)
        return builder.as_markup()

    def search_users_button(self) -> InlineKeyboardMarkup:
        """Single *Search Users* button to append above the user list.

        Returns a markup with one button whose callback is
        ``admin:users_search``.  Intended to be combined with the
        user-list rows built inline in the handler.
        """
        builder = InlineKeyboardBuilder()
        builder.button(
            text="🔍 Search Users",
            callback_data="admin:users_search",
        )
        return builder.as_markup()

    def users_pagination(self) -> InlineKeyboardMarkup:
        """Pagination row for the user list.

        Returns a single-row markup with a *Next Page* button whose
        callback is ``admin:users_next_page``.
        """
        builder = InlineKeyboardBuilder()
        builder.button(
            text="➡️ Next Page",
            callback_data="admin:users_next_page",
        )
        return builder.as_markup()

    # ------------------------------------------------------------------
    # Booking Management
    # ------------------------------------------------------------------

    def booking_actions_admin(
        self,
        booking_ref: str,
        status: str,
    ) -> InlineKeyboardMarkup:
        """Admin action buttons for a specific booking + Back.

        Parameters
        ----------
        booking_ref:
            The booking reference / ID.
        status:
            Current booking status (used to decide which status-change
            actions are available).

        Layout (example for pending)::

            [👁️ View Details    ]
            [✅ Confirm          ]
            [🔄 Start            ]
            [✔️ Complete         ]
            [❌ Cancel           ]
            [📅 Reschedule       ]
            [↩️ Back to Panel    ]
        """
        builder = InlineKeyboardBuilder()

        # View details
        builder.button(
            text="👁️ View Details",
            callback_data=f"admin:bk:{booking_ref}",
        )

        # Status-change buttons — only show transitions that make sense
        if status == "pending":
            builder.button(
                text="✅ Confirm",
                callback_data=f"admin:bk_status:{booking_ref}:confirmed",
            )
        if status in ("pending", "confirmed"):
            builder.button(
                text="🔄 Start",
                callback_data=f"admin:bk_status:{booking_ref}:in_progress",
            )
        if status in ("pending", "confirmed", "in_progress"):
            builder.button(
                text="✔️ Complete",
                callback_data=f"admin:bk_status:{booking_ref}:completed",
            )
            builder.button(
                text="❌ Cancel",
                callback_data=f"admin:bk_status:{booking_ref}:cancelled",
            )
        if status == "in_progress":
            builder.button(
                text="👻 No Show",
                callback_data=f"admin:bk_status:{booking_ref}:no_show",
            )

        # Reschedule
        builder.button(
            text="📅 Reschedule",
            callback_data=f"admin:bk_reschedule:{booking_ref}",
        )

        # Back
        builder.button(
            text=self.tpl.BTN_ADMIN_BACK,
            callback_data=CallbackPatterns.ADMIN_APPOINTMENTS,
        )

        # All buttons in a single column for clarity
        return builder.as_markup()

    # ------------------------------------------------------------------
    # Content Management
    # ------------------------------------------------------------------

    def content_menu(self) -> InlineKeyboardMarkup:
        """Content management sub-menu + Back.

        Layout::

            [💆 Services        ] [❓ FAQs           ]
            [🏛️ Center Info     ] [🕐 Working Hours  ]
            [↩️ Back to Panel   ]
        """
        builder = InlineKeyboardBuilder()
        builder.button(
            text="💆 Services",
            callback_data=CallbackPatterns.ADMIN_CONTENT_SERVICES,
        )
        builder.button(
            text="❓ FAQs",
            callback_data=CallbackPatterns.ADMIN_CONTENT_FAQS,
        )
        builder.button(
            text="🏛️ Center Info",
            callback_data=CallbackPatterns.ADMIN_CONTENT_INFO,
        )
        builder.button(
            text="🕐 Working Hours",
            callback_data=CallbackPatterns.ADMIN_CONTENT_HOURS,
        )
        builder.button(
            text=self.tpl.BTN_ADMIN_BACK,
            callback_data=CallbackPatterns.ADMIN_PANEL,
        )
        builder.adjust(2, 2, 1)
        return builder.as_markup()

    # ------------------------------------------------------------------
    # Services Management
    # ------------------------------------------------------------------

    def services_management(
        self,
        services_list: list[dict],
    ) -> InlineKeyboardMarkup:
        """List services with edit/toggle buttons.

        Parameters
        ----------
        services_list:
            A list of dicts, each containing at least ``key`` (str),
            ``name`` (str), and ``is_active`` (bool).

        Layout (per service)::

            [Edit: {name}      ] [Toggle: {name}    ]
            ...
            [↩️ Back to Content ]
            [↩️ Back to Panel   ]
        """
        builder = InlineKeyboardBuilder()

        for svc in services_list:
            name = svc.get("name", svc.get("key", "Unknown"))
            key = svc.get("key", "")
            active = svc.get("is_active", True)
            toggle_label = "🟢 Active" if active else "🔴 Inactive"

            builder.button(
                text=f"✏️ {name}",
                callback_data=f"admin:svc_edit:{key}",
            )
            builder.button(
                text=toggle_label,
                callback_data=f"admin:svc_toggle:{key}",
            )

        builder.button(
            text="↩️ Back to Content",
            callback_data=CallbackPatterns.ADMIN_CONTENT,
        )
        builder.button(
            text="↩️ Back to Panel",
            callback_data=CallbackPatterns.ADMIN_PANEL,
        )

        # 2-column layout for services, 1-col for navigation
        n_services = len(services_list) * 2
        if n_services > 0:
            builder.adjust(*([2] * len(services_list) + [1, 1]))
        else:
            builder.adjust(1, 1)

        return builder.as_markup()

    def service_edit_menu(
        self,
        service_key: str,
        service_data: dict,
    ) -> InlineKeyboardMarkup:
        """Edit options for a single service.

        Parameters
        ----------
        service_key:
            The unique service key / identifier.
        service_data:
            A dict with service details (``name``, ``price``,
            ``duration``, etc.) used only for informational
            display — all editing happens via FSM text input.

        Layout::

            [✏️ Edit Name       ]
            [✏️ Edit Description]
            [✏️ Edit Price      ]
            [✏️ Edit Duration   ]
            [🔄 Toggle Active   ]
            [↩️ Back to Services]
            [↩️ Back to Panel   ]
        """
        name = service_data.get("name", service_key)
        builder = InlineKeyboardBuilder()
        builder.button(
            text=f"✏️ Edit Name ({name})",
            callback_data=f"admin:svc_edit:{service_key}",
        )
        builder.button(
            text=f"✏️ Edit Description",
            callback_data=f"admin:svc_edit:{service_key}",
        )
        builder.button(
            text=f"✏️ Edit Price",
            callback_data=f"admin:svc_edit:{service_key}",
        )
        builder.button(
            text=f"✏️ Edit Duration",
            callback_data=f"admin:svc_edit:{service_key}",
        )
        builder.button(
            text="🔄 Toggle Active",
            callback_data=f"admin:svc_toggle:{service_key}",
        )
        builder.button(
            text="↩️ Back to Services",
            callback_data=CallbackPatterns.ADMIN_CONTENT_SERVICES,
        )
        builder.button(
            text="↩️ Back to Panel",
            callback_data=CallbackPatterns.ADMIN_PANEL,
        )
        builder.adjust(1, 1, 1, 1, 1, 1, 1)
        return builder.as_markup()

    # ------------------------------------------------------------------
    # FAQs Management
    # ------------------------------------------------------------------

    def faq_management(
        self,
        faqs: list[dict],
    ) -> InlineKeyboardMarkup:
        """List FAQs with delete capability + Add button + Back.

        Parameters
        ----------
        faqs:
            A list of dicts, each containing at least ``id`` (int|str)
            and ``question_en`` (str).

        Layout::

            [❌ {question preview}  ]
            ...
            [➕ Add New FAQ         ]
            [↩️ Back to Content     ]
            [↩️ Back to Panel       ]
        """
        builder = InlineKeyboardBuilder()

        for faq in faqs:
            q_id = faq.get("id", "")
            question = faq.get("question_en", faq.get("question", "Unknown"))
            # Truncate long questions for the button label
            label = question[:40] + "..." if len(question) > 40 else question
            builder.button(
                text=f"❌ {label}",
                callback_data=f"admin:faq_delete:{q_id}",
            )

        builder.button(
            text="➕ Add New FAQ",
            callback_data="admin:faq_add",
        )
        builder.button(
            text="↩️ Back to Content",
            callback_data=CallbackPatterns.ADMIN_CONTENT,
        )
        builder.button(
            text="↩️ Back to Panel",
            callback_data=CallbackPatterns.ADMIN_PANEL,
        )

        n = len(faqs)
        if n > 0:
            builder.adjust(*([1] * n + [1, 1]))
        else:
            builder.adjust(1, 1)

        return builder.as_markup()

    # ------------------------------------------------------------------
    # Center Info Management
    # ------------------------------------------------------------------

    def center_info_menu(
        self,
        info_items: list[dict],
    ) -> InlineKeyboardMarkup:
        """Show editable center info fields.

        Parameters
        ----------
        info_items:
            A list of dicts, each containing at least ``key`` (str)
            and ``label`` (str).

        Layout::

            [✏️ {label}            ]
            ...
            [↩️ Back to Content    ]
            [↩️ Back to Panel      ]
        """
        builder = InlineKeyboardBuilder()

        for item in info_items:
            key = item.get("key", "")
            label = item.get("label", key)
            builder.button(
                text=f"✏️ {label}",
                callback_data=f"admin:info_edit:{key}",
            )

        builder.button(
            text="↩️ Back to Content",
            callback_data=CallbackPatterns.ADMIN_CONTENT,
        )
        builder.button(
            text="↩️ Back to Panel",
            callback_data=CallbackPatterns.ADMIN_PANEL,
        )

        n = len(info_items)
        if n > 0:
            builder.adjust(*([1] * n + [1, 1]))
        else:
            builder.adjust(1, 1)

        return builder.as_markup()

    # ------------------------------------------------------------------
    # Working Hours Management
    # ------------------------------------------------------------------

    def working_hours_display(
        self,
        hours_list: list[dict],
    ) -> InlineKeyboardMarkup:
        """Show working hours with an edit button.

        Parameters
        ----------
        hours_list:
            A list of dicts, each containing at least ``day`` (str),
            ``open`` (str), and ``close`` (str).

        Layout::

            [✏️ Edit Working Hours ]
            [↩️ Back to Content    ]
            [↩️ Back to Panel      ]

        The actual hours text is rendered in the message body; this
        keyboard only provides the action buttons.
        """
        builder = InlineKeyboardBuilder()
        builder.button(
            text="✏️ Edit Working Hours",
            callback_data=CallbackPatterns.ADMIN_HOURS_EDIT,
        )
        builder.button(
            text="↩️ Back to Content",
            callback_data=CallbackPatterns.ADMIN_CONTENT,
        )
        builder.button(
            text="↩️ Back to Panel",
            callback_data=CallbackPatterns.ADMIN_PANEL,
        )
        builder.adjust(1, 1, 1)
        return builder.as_markup()

    # ------------------------------------------------------------------
    # Language Menu
    # ------------------------------------------------------------------

    def language_menu(self) -> InlineKeyboardMarkup:
        """Language selection for the admin panel.

        Layout::

            [English 🇬🇧          ] [العربية 🇦🇪       ]
            [↩️ Back to Panel     ]
        """
        builder = InlineKeyboardBuilder()
        builder.button(
            text="English 🇬🇧",
            callback_data=CallbackPatterns.ADMIN_LANG_EN,
        )
        builder.button(
            text="العربية 🇦🇪",
            callback_data=CallbackPatterns.ADMIN_LANG_AR,
        )
        builder.button(
            text=self.tpl.BTN_ADMIN_BACK,
            callback_data=CallbackPatterns.ADMIN_PANEL,
        )
        builder.adjust(2, 1)
        return builder.as_markup()

    # ------------------------------------------------------------------
    # Email Templates Management
    # ------------------------------------------------------------------

    def email_templates_list(
        self,
        templates: list[dict],
    ) -> InlineKeyboardMarkup:
        """List email templates with edit buttons + Back.

        Parameters
        ----------
        templates:
            A list of dicts, each containing at least ``key`` (str)
            and ``name`` (str).

        Layout::

            [✏️ {template name}    ]
            ...
            [↩️ Back to Panel      ]
        """
        builder = InlineKeyboardBuilder()

        for tmpl in templates:
            key = tmpl.get("key", "")
            name = tmpl.get("name", key)
            builder.button(
                text=f"✏️ {name}",
                callback_data=f"admin:email_edit:{key}",
            )

        builder.button(
            text=self.tpl.BTN_ADMIN_BACK,
            callback_data=CallbackPatterns.ADMIN_PANEL,
        )

        n = len(templates)
        if n > 0:
            builder.adjust(*([1] * n + [1]))
        else:
            builder.adjust(1)

        return builder.as_markup()

    # ------------------------------------------------------------------
    # Exports
    # ------------------------------------------------------------------

    def export_menu(self) -> InlineKeyboardMarkup:
        """Export sub-menu (3 CSV options) + Back.

        Layout::

            [👥 Users CSV       ] [📋 Appointments CSV]
            [📊 Report CSV      ]
            [↩️ Back to Panel   ]
        """
        builder = InlineKeyboardBuilder()
        builder.button(
            text="👥 Users CSV",
            callback_data=CallbackPatterns.ADMIN_EXPORT_USERS,
        )
        builder.button(
            text="📋 Appointments CSV",
            callback_data=CallbackPatterns.ADMIN_EXPORT_BOOKINGS,
        )
        builder.button(
            text="📊 Report CSV",
            callback_data=CallbackPatterns.ADMIN_EXPORT_REVENUE,
        )
        builder.button(
            text=self.tpl.BTN_ADMIN_BACK,
            callback_data=CallbackPatterns.ADMIN_PANEL,
        )
        builder.adjust(2, 1, 1)
        return builder.as_markup()

    # ------------------------------------------------------------------
    # PIN Management
    # ------------------------------------------------------------------

    def pin_setup(self) -> InlineKeyboardMarkup:
        """PIN change screen — shows old PIN verification button + Back.

        The flow is: enter old PIN → verify → enter new PIN → save.
        """
        builder = InlineKeyboardBuilder()
        builder.button(
            text="🔑 Enter Old PIN",
            callback_data=CallbackPatterns.ADMIN_PIN_OLD,
        )
        builder.button(
            text=self.tpl.BTN_BACK,
            callback_data=CallbackPatterns.ADMIN_PANEL,
        )
        builder.adjust(1, 1)
        return builder.as_markup()

    def pin_new_entry(self) -> InlineKeyboardMarkup:
        """Shown after old PIN is verified — enter new PIN + Back.

        The callback ``admin:pin_new`` is consumed by the handler to
        re-prompt for the new PIN if needed.
        """
        builder = InlineKeyboardBuilder()
        builder.button(
            text="🔑 Enter New PIN",
            callback_data=CallbackPatterns.ADMIN_PIN_NEW,
        )
        builder.button(
            text=self.tpl.BTN_BACK,
            callback_data=CallbackPatterns.ADMIN_PANEL,
        )
        builder.adjust(1, 1)
        return builder.as_markup()

    # ------------------------------------------------------------------
    # Confirmation Dialogs
    # ------------------------------------------------------------------

    def confirm_action(
        self,
        yes_data: str,
        no_data: str,
    ) -> InlineKeyboardMarkup:
        """Generic Yes / No confirmation.

        Parameters
        ----------
        yes_data:
            Callback data fired when the admin taps *Yes*.
        no_data:
            Callback data fired when the admin taps *No*.
        """
        builder = InlineKeyboardBuilder()
        builder.button(text=self.tpl.BTN_YES, callback_data=yes_data)
        builder.button(text=self.tpl.BTN_NO, callback_data=no_data)
        builder.adjust(2)
        return builder.as_markup()

    # ------------------------------------------------------------------
    # Navigation Helpers
    # ------------------------------------------------------------------

    def back_to_panel(self) -> InlineKeyboardMarkup:
        """Single *Back to Admin Panel* button."""
        builder = InlineKeyboardBuilder()
        builder.button(
            text=self.tpl.BTN_ADMIN_BACK,
            callback_data=CallbackPatterns.ADMIN_PANEL,
        )
        return builder.as_markup()