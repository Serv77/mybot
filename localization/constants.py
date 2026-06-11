"""
Constants for RUS ELITE SPA Telegram Bot.

Contains all callback data patterns, FSM states, booking statuses,
service categories, and weekday definitions used throughout the bot.
"""

from aiogram.fsm.state import StatesGroup, State


class Categories:
    """Service category identifiers used in callback data and database lookups."""

    SIGNATURE = "signature"
    STANDARD = "standard"
    FACIAL = "facial"
    MOROCCAN_BATH = "moroccan_bath"
    SPECIAL = "special"

    ALL = (SIGNATURE, STANDARD, FACIAL, MOROCCAN_BATH, SPECIAL)


class CallbackPatterns:
    """Callback data patterns for inline keyboard buttons.

    All patterns use a `prefix:key1:value2:...` format to allow
    consistent parsing via `data.split(":")`.
    """

    # Language
    LANG = "lang"

    # Main menu
    MENU_HOME = "menu:home"
    MENU_SERVICES = "menu:services"
    MENU_BOOK = "menu:book"
    MENU_MY_BOOKINGS = "menu:my_bookings"
    MENU_CANCEL_APPOINTMENT = "menu:cancel"
    MENU_PROFILE = "menu:profile"
    MENU_ABOUT = "menu:about"
    MENU_FAQ = "menu:faq"
    MENU_CONTACT = "menu:contact"
    MENU_LOCATION = "menu:location"

    # Services
    SVC_CATEGORY = "svc:cat"          # svc:cat:{category_id}
    SVC_DETAIL = "svc:detail"         # svc:detail:{service_id}
    SVC_BOOK = "svc:book"             # svc:book:{service_id}
    SVC_PAGE = "svc:page"             # svc:page:{page_number}

    # Booking flow
    BOOK_DURATION = "book:duration"   # book:duration:{minutes}
    BOOK_TYPE = "book:type"           # book:type:single|couple
    BOOK_DATE = "book:date"           # book:date:{YYYY-MM-DD}
    BOOK_TIME = "book:time"           # book:time:{HH:MM}
    BOOK_EXPERT = "book:expert"       # book:expert:{expert_id}|any
    BOOK_CONFIRM = "book:confirm"
    BOOK_MODIFY = "book:modify"
    BOOK_CANCEL = "book:cancel"

    # My bookings
    MYBOOK_LIST = "mybook:list"       # mybook:list:{page}
    MYBOOK_DETAIL = "mybook:detail"   # mybook:detail:{booking_id}
    MYBOOK_CANCEL = "mybook:cancel"   # mybook:cancel:{booking_id}
    MYBOOK_CANCEL_CONFIRM = "mybook:cancel_confirm"

    # Profile
    PROF_EDIT_NAME = "prof:edit_name"
    PROF_EDIT_PHONE = "prof:edit_phone"
    PROF_EDIT_EMAIL = "prof:edit_email"
    PROF_CHANGE_LANG = "prof:lang"
    PROF_HISTORY = "prof:history"
    PROF_LOYALTY = "prof:loyalty"

    # Notification toggles
    NOTIF_REMINDERS = "notif:reminders"
    NOTIF_PROMOS = "notif:promos"
    NOTIF_EMAIL = "notif:email"

    # FAQ
    FAQ_CATEGORY = "faq:cat"          # faq:cat:{category_id}
    FAQ_QUESTION = "faq:q"            # faq:q:{question_id}

    # Admin
    ADMIN_PANEL = "admin:panel"
    ADMIN_STATS = "admin:stats"
    ADMIN_USERS = "admin:users"
    ADMIN_APPOINTMENTS = "admin:appointments"
    ADMIN_CONTENT = "admin:content"
    ADMIN_EXPORTS = "admin:exports"
    ADMIN_BROADCAST = "admin:broadcast"
    ADMIN_SETTINGS = "admin:settings"
    ADMIN_CHANGE_PIN = "admin:change_pin"
    ADMIN_USER_DETAIL = "admin:user"  # admin:user:{telegram_id}
    ADMIN_BOOKING_DETAIL = "admin:booking"  # admin:booking:{booking_id}
    ADMIN_EXPORT_USERS = "admin:export_users"
    ADMIN_EXPORT_BOOKINGS = "admin:export_bookings"
    ADMIN_EXPORT_REVENUE = "admin:export_revenue"

    # Admin Content Management
    ADMIN_CONTENT_SERVICES = "admin:content_services"
    ADMIN_CONTENT_FAQS = "admin:content_faqs"
    ADMIN_CONTENT_INFO = "admin:content_info"
    ADMIN_CONTENT_HOURS = "admin:content_hours"

    # Admin Service Management
    ADMIN_SVC_LIST = "admin:svc_list"
    ADMIN_SVC_EDIT = "admin:svc_edit"      # admin:svc_edit:{service_key}
    ADMIN_SVC_TOGGLE = "admin:svc_toggle"  # admin:svc_toggle:{service_key}

    # Admin Working Hours
    ADMIN_HOURS_EDIT = "admin:hours_edit"
    ADMIN_HOURS_SAVE = "admin:hours_save"

    # Admin Center Info
    ADMIN_INFO_EDIT = "admin:info_edit"    # admin:info_edit:{key}

    # Admin Language
    ADMIN_LANG_EN = "admin:lang_en"
    ADMIN_LANG_AR = "admin:lang_ar"

    # Admin Change Password (PIN) with old PIN verification
    ADMIN_PIN_OLD = "admin:pin_old"
    ADMIN_PIN_NEW = "admin:pin_new"

    # Admin Email Templates
    ADMIN_EMAIL_TEMPLATES = "admin:email_templates"
    ADMIN_EMAIL_EDIT = "admin:email_edit"  # admin:email_edit:{template_key}

    # Pagination
    PAGE_NEXT = "page:next"
    PAGE_PREV = "page:prev"

    # Feedback
    FEEDBACK_RATE = "feedback:rate"   # feedback:rate:{1-5}
    FEEDBACK_SUBMIT = "feedback:submit"

    # Generic navigation
    NAV_BACK = "nav:back"
    NAV_HOME = "nav:home"


class States(StatesGroup):
    """FSM (Finite State Machine) states for conversation flow management.

    Organized by functional area. Each state represents a point in the
    conversation where the bot is waiting for user input.
    Uses aiogram StatesGroup so @router.message(States.X) works correctly.
    """

    # ── Onboarding ──────────────────────────────────────────────────────────
    ONBOARD_LANG = State("onboard:lang")
    ONBOARD_NAME = State("onboard:name")
    ONBOARD_PHONE = State("onboard:phone")
    ONBOARD_EMAIL = State("onboard:email")

    # ── Booking Flow ────────────────────────────────────────────────────────
    BOOKING_SERVICE = State("booking:service")
    BOOKING_DURATION = State("booking:duration")
    BOOKING_TYPE = State("booking:type")          # single or couple
    BOOKING_DATE = State("booking:date")
    BOOKING_TIME = State("booking:time")
    BOOKING_EXPERT = State("booking:expert")
    BOOKING_CONFIRM = State("booking:confirm")

    # ── Cancel Booking ──────────────────────────────────────────────────────
    CANCEL_SELECT_BOOKING = State("cancel:select")
    CANCEL_CONFIRM = State("cancel:confirm")
    CANCEL_REASON = State("cancel:reason")

    # ── Profile Editing ─────────────────────────────────────────────────────
    PROF_EDIT_NAME = State("profile:edit_name")
    PROF_EDIT_PHONE = State("profile:edit_phone")
    PROF_EDIT_EMAIL = State("profile:edit_email")

    # ── Feedback ────────────────────────────────────────────────────────────
    FEEDBACK_RATING = State("feedback:rating")
    FEEDBACK_COMMENT = State("feedback:comment")

    # ── Admin ───────────────────────────────────────────────────────────────
    ADMIN_PIN = State("admin:pin")
    ADMIN_BROADCAST_TEXT = State("admin:broadcast_text")
    ADMIN_BROADCAST_CONFIRM = State("admin:broadcast_confirm")
    ADMIN_CHANGE_PIN_OLD = State("admin:change_pin_old")
    ADMIN_CHANGE_PIN_NEW = State("admin:change_pin_new")
    ADMIN_ADD_SERVICE = State("admin:add_service")
    ADMIN_EDIT_SERVICE = State("admin:edit_service")
    ADMIN_DELETE_SERVICE = State("admin:delete_service")
    ADMIN_SET_WORKING_HOURS = State("admin:set_working_hours")
    ADMIN_REPLY_USER = State("admin:reply_user")
    ADMIN_EDIT_CENTER_INFO = State("admin:edit_center_info")
    ADMIN_EDIT_WORKING_HOURS = State("admin:edit_working_hours")
    ADMIN_EDIT_SERVICE_NAME = State("admin:edit_service_name")
    ADMIN_EDIT_SERVICE_DESC = State("admin:edit_service_desc")
    ADMIN_EDIT_SERVICE_PRICE = State("admin:edit_service_price")
    ADMIN_EDIT_SERVICE_DURATION = State("admin:edit_service_duration")
    ADMIN_CHANGE_PIN_VERIFY_OLD = State("admin:pin_verify_old")
    ADMIN_CHANGE_PIN_ENTER_NEW = State("admin:pin_enter_new")
    ADMIN_EDIT_EMAIL_TEMPLATE = State("admin:edit_email_template")


class BookingStatus:
    """Enumeration of possible booking statuses."""

    PENDING = "pending"
    CONFIRMED = "confirmed"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    NO_SHOW = "no_show"

    ALL = (PENDING, CONFIRMED, IN_PROGRESS, COMPLETED, CANCELLED, NO_SHOW)

    # Statuses that allow cancellation
    CANCELLABLE = (PENDING, CONFIRMED)

    # Statuses considered "active"
    ACTIVE = (PENDING, CONFIRMED, IN_PROGRESS)

    # Statuses considered "past"
    PAST = (COMPLETED, CANCELLED, NO_SHOW)


class Weekdays:
    """Weekday names in English and Arabic for both short and full forms.

    Index 0 = Monday, Index 6 = Sunday.
    """

    EN = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
    AR = ("إثنين", "ثلاثاء", "أربعاء", "خميس", "جمعة", "سبت", "أحد")

    EN_FULL = (
        "Monday", "Tuesday", "Wednesday", "Thursday",
        "Friday", "Saturday", "Sunday",
    )
    AR_FULL = (
        "الإثنين", "الثلاثاء", "الأربعاء", "الخميس",
        "الجمعة", "السبت", "الأحد",
    )