"""
RUS ELITE SPA - Telegram Bot Configuration
============================================
Professional configuration management. All settings from environment variables.
"""

import os
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Optional

# Safety: ensure .env is loaded before reading env vars
try:
    from dotenv import load_dotenv
    _cfg_dir = Path(__file__).parent.resolve()
    for _p in [_cfg_dir / ".env", Path.cwd() / ".env", Path.home() / ".env"]:
        if _p.exists():
            load_dotenv(_p, override=True)
            break
except ImportError:
    pass


@dataclass
class BotConfig:
    """Main bot configuration - all settings from env vars."""

    def __getattr__(self, name: str):
        """Auto-map lowercase attribute access to UPPERCASE fields.

        Example: bot_config.smtp_host  →  bot_config.SMTP_HOST
        This prevents AttributeError across the entire codebase.
        """
        upper_name = name.upper()
        if upper_name in self.__dataclass_fields__:
            return getattr(self, upper_name)
        raise AttributeError(f"'BotConfig' object has no attribute '{name}'")

    # Telegram Bot Token (REQUIRED)
    BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")

    # Bot Display Name
    BOT_NAME: str = os.getenv("BOT_NAME", "RUS ELITE SPA Bot")

    # Admin Telegram User IDs (comma-separated)
    ADMIN_IDS: List[int] = field(default_factory=lambda: [
        int(x) for x in os.getenv("ADMIN_IDS", "123456789").split(",") if x.strip()
    ])

    # Spa Information
    SPA_NAME: str = os.getenv("SPA_NAME", "RUS ELITE SPA")
    SPA_NAME_AR: str = os.getenv("SPA_NAME_AR", "روس إيليت سبا")
    SPA_ADDRESS: str = os.getenv("SPA_ADDRESS", "Al Barsha 2 Street, Al Barsha 1, Dubai, UAE")
    SPA_ADDRESS_AR: str = os.getenv("SPA_ADDRESS_AR", "شارع البرشاء 2، البرشاء الأولى، دبي، الإمارات")
    SPA_PHONE: str = os.getenv("SPA_PHONE", "+971 58 579 6137")
    SPA_WEBSITE: str = os.getenv("SPA_WEBSITE", "https://ruselitespa.com")
    SPA_INSTAGRAM: str = os.getenv("SPA_INSTAGRAM", "https://instagram.com/ruselitespadubai")
    SPA_LOCATION_LAT: float = float(os.getenv("SPA_LOCATION_LAT", "25.1197"))
    SPA_LOCATION_LON: float = float(os.getenv("SPA_LOCATION_LON", "55.1988"))
    SPA_GOOGLE_MAPS: str = os.getenv("SPA_GOOGLE_MAPS", "https://maps.app.goo.gl/eBAMdxeinABqAKDY6")

    # Working Hours
    WORKING_HOURS_START: str = os.getenv("WORKING_HOURS_START", "10:00")
    WORKING_HOURS_END: str = os.getenv("WORKING_HOURS_END", "00:00")
    WORKING_DAYS: List[str] = field(default_factory=lambda: [
        "Monday", "Tuesday", "Wednesday", "Thursday",
        "Friday", "Saturday", "Sunday"
    ])

    # Booking Settings
    BOOKING_SLOT_DURATION_MINUTES: int = int(os.getenv("BOOKING_SLOT_DURATION_MINUTES", "60"))
    MAX_BOOKINGS_PER_DAY: int = int(os.getenv("MAX_BOOKINGS_PER_DAY", "50"))
    BOOKING_CANCEL_HOURS_BEFORE: int = int(os.getenv("BOOKING_CANCEL_HOURS_BEFORE", "3"))
    MAX_FUTURE_BOOKING_DAYS: int = int(os.getenv("MAX_FUTURE_BOOKING_DAYS", "30"))

    # Database
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///spa_bot.db")

    # Email (SMTP)
    SMTP_HOST: str = os.getenv("SMTP_HOST", "smtp.gmail.com")
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USER: str = os.getenv("SMTP_USER", "")
    SMTP_PASSWORD: str = os.getenv("SMTP_PASSWORD", "")
    SMTP_FROM: str = os.getenv("SMTP_FROM", "")
    SMTP_FROM_NAME: str = os.getenv("SMTP_FROM_NAME", "RUS ELITE SPA")
    SMTP_USE_TLS: bool = os.getenv("SMTP_USE_TLS", "true").lower() in ("true", "1", "yes")

    # Notification Settings
    REMINDER_24H_ENABLED: bool = os.getenv("REMINDER_24H_ENABLED", "true").lower() in ("true", "1", "yes")
    REMINDER_3H_ENABLED: bool = os.getenv("REMINDER_3H_ENABLED", "true").lower() in ("true", "1", "yes")
    FEEDBACK_HOURS_AFTER: int = int(os.getenv("FEEDBACK_HOURS_AFTER", "3"))

    # Referral System
    REFERRAL_BONUS_PERCENT: int = int(os.getenv("REFERRAL_BONUS_PERCENT", "15"))
    REFERRAL_MINIMUM_BOOKINGS: int = int(os.getenv("REFERRAL_MINIMUM_BOOKINGS", "3"))
    FIRST_BOOKING_DISCOUNT_PERCENT: int = int(os.getenv("FIRST_BOOKING_DISCOUNT_PERCENT", "10"))

    # Rate Limits
    RATE_LIMIT_MESSAGES: int = int(os.getenv("RATE_LIMIT_MESSAGES", "30"))
    RATE_LIMIT_CALLBACKS: int = int(os.getenv("RATE_LIMIT_CALLBACKS", "60"))

    # Session timeout
    SESSION_TIMEOUT_SECONDS: int = int(os.getenv("SESSION_TIMEOUT_SECONDS", "1800"))

    # Default Language
    DEFAULT_LANGUAGE: str = os.getenv("DEFAULT_LANGUAGE", "en")
    SUPPORTED_LANGUAGES: List[str] = field(default_factory=lambda: ["en", "ar"])

    # Logging
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    LOG_FILE: str = os.getenv("LOG_FILE", "bot.log")

    # Timezone
    TIMEZONE: str = os.getenv("TIMEZONE", "Asia/Dubai")

    # Admin Security
    DEFAULT_ADMIN_PIN: str = os.getenv("DEFAULT_ADMIN_PIN", "1234")

    # Web App (future)
    WEBAPP_URL: Optional[str] = os.getenv("WEBAPP_URL", None)


# ---------------------------------------------------------------------------
# Service definitions — flat structure
# ---------------------------------------------------------------------------
# Each service dict uses top-level keys (no nested "en"/"ar" blocks) so that
# handler code can iterate with `for s in all_services.values()` and safely
# call `s.get("name_en")` etc.  All duration/price keys are plain integers.

SIGNATURE_MASSAGES = {
    "strawberry": {
        "name_en": "Strawberry Massage",
        "name_ar": "مساج الفراولة",
        "description_en": "A luxurious signature massage using strawberry-infused oils for deep relaxation and skin nourishment.",
        "description_ar": "مساج فاخر باستخدام زيوت الفراولة للراحة العميقة وترطيب البشرة.",
        "duration_options": [60, 90, 120],
        "prices": {60: 620, 90: 667, 120: 755},
        "couple_prices": {60: 1150, 90: 1580},
        "category": "signature",
        "is_popular": True,
        "includes_tax": False,
    },
    "thermal_fire": {
        "name_en": "Thermal Fire / Spirit Healing",
        "name_ar": "مساج الحرارة الروحية",
        "description_en": "An exclusive spirit healing massage using thermal fire techniques for deep muscle therapy and energy restoration.",
        "description_ar": "مساج شفاء روحي حصري باستخدام تقنيات الحرارة للعمق العضلي واستعادة الطاقة.",
        "duration_options": [90],
        "prices": {90: 1070},
        "couple_prices": {},
        "category": "signature",
        "is_popular": True,
        "includes_tax": False,
    },
    "chocolate_cream": {
        "name_en": "Chocolate / Cream Massage",
        "name_ar": "مساج الشوكولاتة / الكريمة",
        "description_en": "Indulge in a rich chocolate or cream massage that nourishes the skin while melting away tension.",
        "description_ar": "استمتع بمساج الشوكولاتة أو الكريمة الغني الذي يغذي البشرة ويزيل التوتر.",
        "duration_options": [60, 90],
        "prices": {60: 490, 90: 660},
        "couple_prices": {60: 1150, 90: 1580},
        "category": "signature",
        "is_popular": False,
        "includes_tax": False,
    },
    "honey": {
        "name_en": "Honey Massage",
        "name_ar": "مساج العسل",
        "description_en": "A sweet escape using natural honey for skin rejuvenation and deep tissue relaxation.",
        "description_ar": "هروب حلو باستخدام العسل الطبيعي لتجديد البشرة والراحة العميقة.",
        "duration_options": [60, 90],
        "prices": {60: 490, 90: 660},
        "couple_prices": {60: 1150, 90: 1580},
        "category": "signature",
        "is_popular": False,
        "includes_tax": False,
    },
    "lomi_lomi": {
        "name_en": "Lomi-Lomi Massage",
        "name_ar": "مساج لومي لومي",
        "description_en": "Traditional Hawaiian Lomi-Lomi massage using long, flowing strokes for total body harmony.",
        "description_ar": "مساج هاواي تقليدي بضربات طويلة ومتدفقة لتناغم الجسم الكامل.",
        "duration_options": [60, 90, 120],
        "prices": {60: 490, 90: 667, 120: 755},
        "couple_prices": {},
        "category": "signature",
        "is_popular": False,
        "includes_tax": False,
    },
}

STANDARD_MASSAGES = {
    "swedish": {
        "name_en": "Swedish Massage",
        "name_ar": "مساج السويدي",
        "description_en": "Classic full-body massage using gentle to firm pressure for stress relief and relaxation.",
        "description_ar": "مساج كلاسيكي للجسم كامل باستخدام ضغط خفيف إلى متوسط لتخفيف التوتر.",
        "duration_options": [60, 90],
        "prices": {60: 445, 90: 624},
        "couple_prices": {60: 1090, 90: 1450},
        "category": "standard",
        "is_popular": True,
        "includes_tax": False,
    },
    "sport": {
        "name_en": "Sport Massage",
        "name_ar": "مساج رياضي",
        "description_en": "Targeted deep tissue massage designed for athletes and active individuals.",
        "description_ar": "مساج عميق للأنسجة مصمم للرياضيين والأشخاص النشطين.",
        "duration_options": [60, 90],
        "prices": {60: 490, 90: 667},
        "couple_prices": {60: 1150, 90: 1580},
        "category": "standard",
        "is_popular": False,
        "includes_tax": False,
    },
    "aromatherapy": {
        "name_en": "Aromatherapy Massage",
        "name_ar": "مساج العلاج بالروائح",
        "description_en": "Relaxing massage with essential oils tailored to your mood and needs.",
        "description_ar": "مساج مريح بزيوت أساسية مخصصة حسب مزاجك واحتياجاتك.",
        "duration_options": [60, 90, 120],
        "prices": {60: 399, 90: 596, 120: 755},
        "couple_prices": {60: 990, 90: 1350},
        "category": "standard",
        "is_popular": True,
        "includes_tax": False,
    },
    "hot_stone": {
        "name_en": "Hot Stone Massage",
        "name_ar": "مساج الأحجار الساخنة",
        "description_en": "Heated basalt stones combined with massage for deep relaxation and pain relief.",
        "description_ar": "أحجار بازلت ساخنة مع مساج للراحة العميقة وتخفيف الألم.",
        "duration_options": [60, 90],
        "prices": {60: 490, 90: 620},
        "couple_prices": {60: 1150, 90: 1580},
        "category": "standard",
        "is_popular": True,
        "includes_tax": False,
    },
    "4_hands": {
        "name_en": "4 Hands Massage",
        "name_ar": "مساج 4 أيدي",
        "description_en": "Two therapists work in perfect synchronization for a uniquely immersive experience.",
        "description_ar": "معالجان يعملان بتزامن مثالي لتجربة غامرة وفريدة.",
        "duration_options": [60, 90],
        "prices": {60: 715, 90: 890},
        "couple_prices": {},
        "category": "standard",
        "is_popular": False,
        "includes_tax": False,
    },
    "6_hands": {
        "name_en": "6 Hands Massage",
        "name_ar": "مساج 6 أيدي",
        "description_en": "Three therapists deliver the ultimate full-body massage experience.",
        "description_ar": "ثلاثة معالجين يقدمون تجربة مساج شاملة للجسم.",
        "duration_options": [60, 90],
        "prices": {60: 1199, 90: 1599},
        "couple_prices": {},
        "category": "standard",
        "is_popular": False,
        "includes_tax": False,
    },
}

FACIALS = {
    "standard_facial": {
        "name_en": "Standard Facial",
        "name_ar": "عناية بالوجه العادية",
        "description_en": "Complete facial treatment including skin cleaning, comedones removal, hydration, and face massage.",
        "description_ar": "عناية بالوجه كاملة تشمل التنظيف وإزالة الرؤوس السوداء والترطيب ومساج الوجه.",
        "duration_options": [60],
        "prices": {60: 850},
        "couple_prices": {},
        "category": "facial",
        "is_popular": False,
        "includes_tax": False,
    },
    "vip_facial": {
        "name_en": "VIP Facial",
        "name_ar": "عناية وجه VIP",
        "description_en": "Premium facial with skin cleaning, comedones removal, hydration, face massage, LED mask, and darsonval.",
        "description_ar": "عناية وجه متميزة تشمل التنظيف وإزالة الرؤوس السوداء والترطيب ومساج الوجه وقناع LED ودارسونفال.",
        "duration_options": [90],
        "prices": {90: 1300},
        "couple_prices": {},
        "category": "facial",
        "is_popular": False,
        "includes_tax": False,
    },
}

MOROCCAN_BATH = {
    "standard_moroccan": {
        "name_en": "Standard Moroccan Bath",
        "name_ar": "حمام مغربي عادي",
        "description_en": "Traditional Moroccan bath experience with exfoliation and deep cleansing.",
        "description_ar": "تجربة حمام مغربي تقليدية مع التقشير والتنظيف العميق.",
        "duration_options": [45, 60],
        "prices": {45: 399, 60: 540},
        "couple_prices": {},
        "category": "moroccan_bath",
        "is_popular": True,
        "includes_tax": False,
    },
    "royal_moroccan": {
        "name_en": "Royal Moroccan Bath",
        "name_ar": "حمام مغربي ملكي",
        "description_en": "Luxurious Moroccan bath with scrub of your choice plus body mask with organic mud.",
        "description_ar": "حمام مغربي فاخر مع مقشر اختيارك وقناع جسم بالطين العضوي.",
        "duration_options": [60],
        "prices": {60: 624},
        "couple_prices": {},
        "category": "moroccan_bath",
        "is_popular": False,
        "includes_tax": False,
    },
}

SPECIAL_DEALS = {
    "vip_treatment": {
        "name_en": "VIP Treatment",
        "name_ar": "علاج VIP",
        "description_en": "Body scrub + 60 min Relaxation Therapy. The ultimate pampering experience.",
        "description_ar": "مقشر جسم + 60 دقيقة علاج استرخاء. تجربة العناية الفائقة.",
        "duration_options": [90],
        "prices": {90: 900},
        "couple_prices": {},
        "category": "special",
        "is_popular": True,
        "includes_tax": True,
    },
    "home_therapy": {
        "name_en": "Home Therapy Service",
        "name_ar": "خدمة العلاج بالمنزل",
        "description_en": "Professional massage therapy delivered to your doorstep.",
        "description_ar": "علاج مساج احترافي يصل إلى باب منزلك.",
        "duration_options": [60],
        "prices": {60: 900},
        "couple_prices": {},
        "category": "special",
        "is_popular": False,
        "includes_tax": True,
    },
    "special_offer": {
        "name_en": "Special Aroma Offer",
        "name_ar": "عرض العلاج بالروائح الخاص",
        "description_en": "60 min Aromatherapy massage at a special discounted price.",
        "description_ar": "60 دقيقة مساج العلاج بالروائح بسعر مخفض خاص.",
        "duration_options": [60],
        "prices": {60: 450},
        "couple_prices": {},
        "category": "special",
        "is_popular": True,
        "includes_tax": True,
    },
    "massage_moroccan_combo": {
        "name_en": "Massage + Moroccan Bath",
        "name_ar": "مساج + حمام مغربي",
        "description_en": "60 min massage + 60 min Moroccan bath with scrub + body mask with organic mud.",
        "description_ar": "60 دقيقة مساج + 60 دقيقة حمام مغربي مع مقشر + قناع جسم بالطين العضوي.",
        "duration_options": [120],
        "prices": {120: 1160},
        "couple_prices": {},
        "category": "special",
        "is_popular": False,
        "includes_tax": False,
    },
    "massage_skin_care": {
        "name_en": "Massage + Skin Care",
        "name_ar": "مساج + عناية بالبشرة",
        "description_en": "30 min body scrub + 30 min body mask + 60 min massage.",
        "description_ar": "30 دقيقة مقشر جسم + 30 دقيقة قناع جسم + 60 دقيقة مساج.",
        "duration_options": [120],
        "prices": {120: 1033},
        "couple_prices": {},
        "category": "special",
        "is_popular": False,
        "includes_tax": False,
    },
    "steam_sauna": {
        "name_en": "Steam Room & Sauna",
        "name_ar": "غرفة البخار والساونا",
        "description_en": "90 min access to steam room and sauna. Complimentary with any massage!",
        "description_ar": "90 دقيقة دخول غرفة البخار والساونا. مجاني مع أي مساج!",
        "duration_options": [90],
        "prices": {90: 169},
        "couple_prices": {},
        "category": "special",
        "is_popular": False,
        "includes_tax": False,
    },
    "early_bird_signature": {
        "name_en": "Early Bird - Signature Massage",
        "name_ar": "عرض الصباح - مساج مميز",
        "description_en": "75 min signature massage at AED 510 instead of AED 620. Valid 11 AM to 3 PM.",
        "description_ar": "75 دقيقة مساج مميز بسعر 510 درهم بدلاً من 620. ساري من 11 صباحاً إلى 3 مساءً.",
        "duration_options": [75],
        "prices": {75: 510},
        "couple_prices": {},
        "category": "special",
        "is_popular": True,
        "includes_tax": False,
    },
    "early_bird_swedish": {
        "name_en": "Early Bird - Swedish Massage",
        "name_ar": "عرض الصباح - مساج سويدي",
        "description_en": "Swedish massage at AED 450 instead of AED 560. Valid 11 AM to 3 PM.",
        "description_ar": "مساج سويدي بسعر 450 درهم بدلاً من 560. ساري من 11 صباحاً إلى 3 مساءً.",
        "duration_options": [60],
        "prices": {60: 450},
        "couple_prices": {},
        "category": "special",
        "is_popular": False,
        "includes_tax": False,
    },
    "early_bird_pool": {
        "name_en": "Early Bird - Pool & Sauna",
        "name_ar": "عرض الصباح - المسبح والساونا",
        "description_en": "90 min massage + Free sauna & swimming pool access. Valid 11 AM to 4 PM.",
        "description_ar": "90 دقيقة مساج + دخول مجاني للساونا والمسبح. ساري من 11 صباحاً إلى 4 مساءً.",
        "duration_options": [90],
        "prices": {90: 590},
        "couple_prices": {},
        "category": "special",
        "is_popular": False,
        "includes_tax": False,
    },
}


# Global config instances
bot_config = BotConfig()


def get_all_services() -> dict:
    """Get all services merged into a single dictionary keyed by service_key.

    Each value is a flat dict with top-level keys:
        name_en, name_ar, description_en, description_ar,
        duration_options (list[int]), prices (dict[int, int]),
        couple_prices (dict[int, int]), category (str),
        is_popular (bool), includes_tax (bool)
    """
    all_services = {}
    all_services.update(SIGNATURE_MASSAGES)
    all_services.update(STANDARD_MASSAGES)
    all_services.update(FACIALS)
    all_services.update(MOROCCAN_BATH)
    all_services.update(SPECIAL_DEALS)
    return all_services


def get_service_price(service_key: str, duration: int, is_couple: bool = False) -> Optional[int]:
    """Get the price for a specific service and duration.

    Args:
        service_key: The service dictionary key (e.g. "swedish").
        duration: Duration in minutes as an integer (e.g. 60, 90, 120).
        is_couple: If True, look up couple_prices instead of prices.

    Returns:
        Price as integer, or None if not found.
    """
    all_services = get_all_services()
    service = all_services.get(service_key)
    if not service:
        return None
    if is_couple:
        return service.get("couple_prices", {}).get(duration)
    return service.get("prices", {}).get(duration)


# Business configuration - easily customizable for different spas/centers
BUSINESS_CONFIG = {
    "spa_name": os.getenv("SPA_NAME", "RUS ELITE SPA"),
    "spa_name_ar": os.getenv("SPA_NAME_AR", "روس إيليت سبا"),
    "address": os.getenv("SPA_ADDRESS", "Al Barsha 2 Street, Al Barsha 1, Dubai, UAE"),
    "address_ar": os.getenv("SPA_ADDRESS_AR", "شارع البرشاء 2، البرشاء الأولى، دبي، الإمارات"),
    "phone": os.getenv("SPA_PHONE", "+971 58 579 6137"),
    "website": os.getenv("SPA_WEBSITE", "https://ruselitespa.com"),
    "instagram": os.getenv("SPA_INSTAGRAM", "https://instagram.com/ruselitespadubai"),
    "location_lat": float(os.getenv("SPA_LOCATION_LAT", "25.1197")),
    "location_lon": float(os.getenv("SPA_LOCATION_LON", "55.1988")),
    "google_maps": os.getenv("SPA_GOOGLE_MAPS", "https://maps.app.goo.gl/eBAMdxeinABqAKDY6"),
    "working_hours_start": os.getenv("WORKING_HOURS_START", "10:00"),
    "working_hours_end": os.getenv("WORKING_HOURS_END", "00:00"),
    "working_days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    "whatsapp": os.getenv("SPA_WHATSAPP", ""),
    "tiktok": os.getenv("SPA_TIKTOK", ""),
    "facebook": os.getenv("SPA_FACEBOOK", ""),
    "snapchat": os.getenv("SPA_SNAPCHAT", ""),
}
