"""
RUS ELITE SPA - Professional Telegram Bot
==========================================
Main entry point. Initializes bot, database, services, and all components.

Version: 7.0.0 (Complete Refactor)
"""

import asyncio
import os
import sys
from pathlib import Path

# Add project root to path
project_root = str(Path(__file__).parent.resolve())
sys.path.insert(0, project_root)

# Load .env FIRST before any other imports
from dotenv import load_dotenv

for _env_dir in [project_root, Path.cwd(), Path.home()]:
    _env_file = Path(_env_dir) / ".env"
    if _env_file.exists():
        load_dotenv(_env_file, override=True)
        break
else:
    load_dotenv(override=True)

# Configure logging BEFORE other imports
from loguru import logger

logger.remove()

logger.add(
    sys.stdout,
    format=(
        "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
        "<level>{level: <8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
        "<level>{message}</level>"
    ),
    level=os.getenv("LOG_LEVEL", "INFO"),
)

logger.add(
    "bot.log",
    rotation="10 MB",
    retention="30 days",
    compression="gz",
    format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
    level="DEBUG",
)


async def seed_database():
    """Seed the database with initial data if empty."""
    from database.db_setup import get_session
    from database.models import Service, Expert, FAQ, CenterInfo, AdminSettings, WorkingHours, EmailTemplate
    from config import get_all_services, bot_config
    from sqlalchemy import select

    logger.info("Checking database for seed data...")

    async with get_session() as session:
        # --- Services ---
        result = await session.execute(select(Service))
        if not list(result.scalars().all()):
            logger.info("Seeding services...")
            all_services = get_all_services()
            for key, svc in all_services.items():
                service = Service(
                    service_key=key,
                    category=svc.get("category", "standard"),
                    name_en=svc.get("name_en", key),
                    name_ar=svc.get("name_ar", key),
                    description_en=svc.get("description_en", ""),
                    description_ar=svc.get("description_ar", ""),
                    prices={str(k): v for k, v in svc.get("prices", {}).items()},
                    couple_prices={str(k): v for k, v in svc.get("couple_prices", {}).items()},
                    duration_options=[str(d) for d in svc.get("duration_options", [])],
                    includes_tax=svc.get("includes_tax", False),
                    is_active=True,
                    is_popular=svc.get("is_popular", False),
                )
                session.add(service)
            await session.commit()
            logger.info(f"Seeded {len(all_services)} services")

        # --- Experts ---
        result = await session.execute(select(Expert))
        if not list(result.scalars().all()):
            logger.info("Seeding experts...")
            experts = [
                ("Polina", "بولينا", "Russia", "Signature Massages"),
                ("Mira", "ميرا", "Russia", "Swedish, Hot Stone"),
                ("Adel", "عادل", "Russia", "Sport, Deep Tissue"),
                ("Sofia", "صوفيا", "Tunisia", "Moroccan Bath, Aromatherapy"),
                ("Aria", "آريا", "Ukraine", "Lomi-Lomi, Chocolate"),
                ("Anastasia", "أناستازيا", "Russia", "Signature Massages"),
                ("Heeba", "هيبة", "Morocco", "Moroccan Bath, Facial"),
                ("Yasmine", "ياسمين", "Morocco", "Facial, Honey Massage"),
                ("Maria", "ماريا", "Morocco", "Standard Treatments"),
                ("Aleksa", "ألكسا", "Ukraine", "4 Hands, Sport"),
                ("Adam", "آدم", "Spain", "Sport, Deep Tissue"),
                ("Sara", "سارة", "Morocco", "Aromatherapy, Swedish"),
                ("Bella", "بيلا", "Uzbekistan", "Hot Stone, Chocolate"),
                ("Lilia", "ليليا", "Spain", "Strawberry, Lomi-Lomi"),
                ("Toma", "توما", "Georgia", "Swedish, Aromatherapy"),
                ("Kay", "كاي", "South Korea", "Facial, Standard"),
                ("Sonya", "سونيا", "Ukraine", "Honey, 4 Hands"),
                ("Vika", "فيكا", "Russia", "Thermal Fire, Signature"),
                ("Natali", "ناتالي", "Russia", "VIP Treatment, Royal Bath"),
                ("Daniel", "دانيال", "Russia", "Sport, 6 Hands"),
                ("Darsia", "دارشيا", "Russia", "Signature, Chocolate"),
                ("Ksenia", "كسينيا", "Russia", "Hot Stone, Strawberry"),
            ]
            for i, (name, name_ar, country, specialty) in enumerate(experts):
                # Default schedule: available 10:00-22:00 every day
                schedule = {}
                for day in range(7):
                    schedule[str(day)] = {"start": "10:00", "end": "22:00", "available": True}

                expert = Expert(
                    name=name,
                    name_ar=name_ar,
                    country=country,
                    specialty=specialty,
                    is_active=True,
                    rating=0.0,
                    total_reviews=0,
                    sort_order=i,
                    schedule=schedule,
                )
                session.add(expert)
            await session.commit()
            logger.info(f"Seeded {len(experts)} experts")

        # --- FAQs ---
        result = await session.execute(select(FAQ))
        if not list(result.scalars().all()):
            logger.info("Seeding FAQs...")
            faqs = [
                {
                    "q_en": "What are your working hours?",
                    "q_ar": "ما هي ساعات العمل؟",
                    "a_en": "We are open 7 days a week from 10:00 AM to 12:00 AM (midnight). No appointment needed for walk-ins, but booking ahead is recommended.",
                    "a_ar": "نحن مفتوحون 7 أيام في الأسبوع من الساعة 10:00 صباحاً حتى 12:00 منتصف الليل. لا حاجة لموعد مسبق للزيارات المباشرة، لكن يُنصح بالحجز مسبقاً.",
                },
                {
                    "q_en": "Do I need to book in advance?",
                    "q_ar": "هل يجب الحجز مسبقاً؟",
                    "a_en": "While walk-ins are welcome, we highly recommend booking in advance through this bot to guarantee your preferred time, therapist, and service. Popular time slots fill up quickly, especially on weekends.",
                    "a_ar": "رغم أن الزيارات المباشرة مرحب بها، نوصي بشدة بالحجز مسبقاً عبر هذا البوت لضمان الوقت والمعالج والخدمة المفضلين. المواعيد الشائعة تمتلئ بسرعة خاصة في عطلات نهاية الأسبوع.",
                },
                {
                    "q_en": "What is your cancellation policy?",
                    "q_ar": "ما هي سياسة الإلغاء؟",
                    "a_en": "Free cancellation is available up to 3 hours before your appointment. Cancellations within 3 hours may be subject to a charge. Please contact us directly if you need to cancel last minute.",
                    "a_ar": "الإلغاء مجاني حتى 3 ساعات قبل موعدك. قد يتم تطبيق رسوم على الإلغاء خلال 3 ساعات. يرجى التواصل معنا مباشرة إذا احتجت للإلغاء في اللحظة الأخيرة.",
                },
                {
                    "q_en": "Is there parking available?",
                    "q_ar": "هل هناك موقف سيارات متاح؟",
                    "a_en": "Yes, free parking is available for our clients. The spa is located in Al Barsha 2, with easy access and ample parking space in the building and surrounding area.",
                    "a_ar": "نعم، الموقف مجاني لعملائنا. يقع السبا في البرشاء 2 مع سهولة الوصول ومساحة وقوف واسعة في المبنى والمنطقة المحيطة.",
                },
                {
                    "q_en": "How does the loyalty program work?",
                    "q_ar": "كيف يعمل برنامج الولاء؟",
                    "a_en": "Earn 10 loyalty points for every completed booking. Once you reach 100 points, you'll receive a 10% discount on your next visit. You also earn 5 bonus points for leaving feedback after your appointment!",
                    "a_ar": "احصل على 10 نقاط ولاء لكل حجز مكتمل. عند وصولك إلى 100 نقطة، ستحصل على خصم 10% على زيارتك القادمة. كما تحصل على 5 نقاط إضافية عند ترك تقييم بعد موعدك!",
                },
                {
                    "q_en": "Are your therapists certified?",
                    "q_ar": "هل معالجوكم معتمدون؟",
                    "a_en": "Absolutely! All our therapists are professionally certified with years of experience. Our team includes specialists from Russia, Ukraine, Morocco, Tunisia, Spain, Georgia, South Korea, and more. Each brings unique expertise in various massage and spa techniques.",
                    "a_ar": "بالتأكيد! جميع معالجينا معتمدون مهنياً مع سنوات من الخبرة. يشمل فريقنا متخصصين من روسيا وأوكرانيا والمغرب وتونس وإسبانيا وجورجيا وكوريا الجنوبية والمزيد. كل منهم يجلب خبرة فريدة في تقنيات المساج والسبا المختلفة.",
                },
                {
                    "q_en": "What payment methods do you accept?",
                    "q_ar": "ما طرق الدفع المقبولة؟",
                    "a_en": "We accept cash, all major credit/debit cards (Visa, Mastercard), and bank transfers. Payment is collected at the spa after your session.",
                    "a_ar": "نقبل الدفع نقداً وبجميع بطاقات الائتمان/الخصم الرئيسية (فيزا، ماستركارد) والتحويلات المصرفية. يتم جمع الدفع في السبا بعد جلستك.",
                },
            ]
            for i, faq in enumerate(faqs):
                session.add(FAQ(
                    question_en=faq["q_en"],
                    question_ar=faq["q_ar"],
                    answer_en=faq["a_en"],
                    answer_ar=faq["a_ar"],
                    sort_order=i,
                    is_active=True,
                ))
            await session.commit()
            logger.info(f"Seeded {len(faqs)} FAQs")

        # --- Working Hours ---
        result = await session.execute(select(WorkingHours))
        if not list(result.scalars().all()):
            logger.info("Seeding working hours...")
            for day in range(7):
                session.add(WorkingHours(
                    day_of_week=day,
                    is_working=True,
                    start_time=bot_config.WORKING_HOURS_START,
                    end_time=bot_config.WORKING_HOURS_END,
                ))
            await session.commit()
            logger.info("Seeded 7 working hours entries")

        # --- Center Info ---
        result = await session.execute(select(CenterInfo))
        if not list(result.scalars().all()):
            logger.info("Seeding center info...")
            infos = [
                ("about_en", "RUS ELITE SPA is a premier European spa located in the heart of Al Barsha, Dubai. Our team of expert therapists hail from Russia, Ukraine, Belarus, Poland, Croatia, Slovenia, Lithuania, Morocco, Tunisia, Spain, Uzbekistan, Georgia, and South Korea. We specialize in signature massages, traditional Moroccan baths, luxury facials, and exclusive spa packages designed to help you relax and rejuvenate. Experience the ultimate in relaxation at Dubai's finest European spa."),
                ("about_ar", "روس إيليت سبا هو سبا أوروبي متميز يقع في قلب البرشاء، دبي. فريقنا من المعالجين الخبراء قادمون من روسيا وأوكرانيا وبيلاروس وبولندا وكرواتيا وسلوفينيا وليتوانيا والمغرب وتونس وإسبانيا وأوزبكستان وجورجيا وكوريا الجنوبية. نتخصص في المساجات المميزة والحمامات المغربية التقليدية وعناية الوجه الفاخرة وباقات السبا الحصرية المصممة لمساعدتك على الاسترخاء والتجديد. استمتع بالقمة في الاسترخاء في أرقى سبا أوروبي في دبي."),
                ("working_hours_en", "Open 7 days a week\n10:00 AM - 12:00 AM (Midnight)"),
                ("working_hours_ar", "مفتوح 7 أيام في الأسبوع\n10:00 صباحاً - 12:00 منتصف الليل"),
            ]
            for key, value in infos:
                session.add(CenterInfo(key=key, value_en=value, value_ar=value))
            await session.commit()

        # --- Admin Settings (default PIN) ---
        result = await session.execute(
            select(AdminSettings).where(AdminSettings.key == "admin_pin")
        )
        if not result.scalar_one_or_none():
            session.add(AdminSettings(key="admin_pin", value=bot_config.DEFAULT_ADMIN_PIN))
            await session.commit()
            logger.info("Seeded default admin PIN")

        # --- Email Templates ---
        result = await session.execute(select(EmailTemplate))
        if not list(result.scalars().all()):
            logger.info("Seeding email templates...")
            templates = [
                # Arabic templates
                {"template_key": "welcome_ar_1", "subject_en": "Welcome", "subject_ar": "مرحباً بك", "language": "ar", "category": "welcome", "body_html": '<html><body><h1>مرحباً {name}!</h1><p>أهلاً بك في {spa_name}. نتشرف بخدمتك.</p></body></html>'},
                {"template_key": "welcome_ar_2", "subject_en": "Welcome Bonus", "subject_ar": "هدية الترحيب", "language": "ar", "category": "welcome", "body_html": '<html><body><h1>مرحباً {name}!</h1><p>شكراً لانضمامك إلى {spa_name}. استمتع بخصم 10% على أول حجز!</p></body></html>'},
                {"template_key": "booking_confirm_ar", "subject_en": "Booking Confirmed", "subject_ar": "تأكيد الحجز", "language": "ar", "category": "booking", "body_html": '<html><body><h1>تم تأكيد حجزك</h1><p>مرحباً {name}،</p><p>تم تأكيد حجزك: <strong>{service_name}</strong></p><p>التاريخ: {date}</p><p>الوقت: {time}</p><p>المدة: {duration}</p><p>المعالج: {expert_name}</p><p>السعر: {price}</p><p>رقم الحجز: {booking_id}</p></body></html>'},
                {"template_key": "booking_alt_confirm_ar", "subject_en": "Alternative Booking", "subject_ar": "حجز بديل", "language": "ar", "category": "booking", "body_html": '<html><body><h1>تم تأكيد الحجز البديل</h1><p>مرحباً {name}،</p><p>بسبب عدم توفر الموعد المفضل، تم حجز: <strong>{service_name}</strong></p><p>التاريخ: {date}</p><p>الوقت: {time}</p><p>المدة: {duration}</p><p>المعالج: {expert_name}</p><p>السعر: {price}</p></body></html>'},
                {"template_key": "cancel_ar", "subject_en": "Booking Cancelled", "subject_ar": "إلغاء الحجز", "language": "ar", "category": "cancellation", "body_html": '<html><body><h1>تم إلغاء الحجز</h1><p>مرحباً {name}،</p><p>تم إلغاء حجزك: <strong>{service_name}</strong></p><p>كان الموعد: {date} في {time}</p><p>رقم الحجز: {booking_id}</p><p>يمكنك حجز موعد جديد في أي وقت.</p></body></html>'},
                {"template_key": "reminder_24h_ar", "subject_en": "Reminder", "subject_ar": "تذكير بموعدك", "language": "ar", "category": "reminder", "body_html": '<html><body><h1>تذكير: موعدك بعد 24 ساعة</h1><p>مرحباً {name}،</p><p>نذكرك بموعدك غداً:</p><p><strong>{service_name}</strong></p><p>التاريخ: {date}</p><p>الوقت: {time}</p><p>نراكم قريباً!</p></body></html>'},
                {"template_key": "reminder_3h_ar", "subject_en": "Reminder", "subject_ar": "تذكير بموعدك", "language": "ar", "category": "reminder", "body_html": '<html><body><h1>تذكير: موعدك بعد 3 ساعات!</h1><p>مرحباً {name}،</p><p>موعدك قريب:</p><p><strong>{service_name}</strong></p><p>الوقت: {time}</p><p>نراكم قريباً!</p></body></html>'},
                # English templates
                {"template_key": "welcome_en_1", "subject_en": "Welcome to RUS ELITE SPA!", "subject_ar": "مرحباً", "language": "en", "category": "welcome", "body_html": '<html><body><h1>Welcome {name}!</h1><p>Thank you for joining {spa_name}. We look forward to serving you.</p></body></html>'},
                {"template_key": "welcome_en_2", "subject_en": "Your Welcome Bonus!", "subject_ar": "هدية الترحيب", "language": "en", "category": "welcome", "body_html": '<html><body><h1>Welcome {name}!</h1><p>Thanks for joining {spa_name}. Enjoy 10% off your first booking!</p></body></html>'},
                {"template_key": "booking_confirm_en", "subject_en": "Booking Confirmed", "subject_ar": "تأكيد الحجز", "language": "en", "category": "booking", "body_html": '<html><body><h1>Your Booking is Confirmed</h1><p>Hello {name},</p><p>Your booking has been confirmed: <strong>{service_name}</strong></p><p>Date: {date}</p><p>Time: {time}</p><p>Duration: {duration}</p><p>Therapist: {expert_name}</p><p>Price: {price}</p><p>Booking ID: {booking_id}</p></body></html>'},
                {"template_key": "booking_alt_confirm_en", "subject_en": "Alternative Booking Confirmed", "subject_ar": "حجز بديل", "language": "en", "category": "booking", "body_html": '<html><body><h1>Alternative Booking Confirmed</h1><p>Hello {name},</p><p>Your preferred time was unavailable, so we booked: <strong>{service_name}</strong></p><p>Date: {date}</p><p>Time: {time}</p><p>Duration: {duration}</p><p>Therapist: {expert_name}</p><p>Price: {price}</p></body></html>'},
                {"template_key": "cancel_en", "subject_en": "Booking Cancelled", "subject_ar": "إلغاء الحجز", "language": "en", "category": "cancellation", "body_html": '<html><body><h1>Booking Cancelled</h1><p>Hello {name},</p><p>Your booking has been cancelled: <strong>{service_name}</strong></p><p>Was scheduled: {date} at {time}</p><p>Booking ID: {booking_id}</p><p>You can book a new appointment anytime.</p></body></html>'},
                {"template_key": "reminder_24h_en", "subject_en": "Reminder: Your Appointment Tomorrow", "subject_ar": "تذكير", "language": "en", "category": "reminder", "body_html": '<html><body><h1>Reminder: Your Appointment is Tomorrow</h1><p>Hello {name},</p><p>This is a reminder for your appointment tomorrow:</p><p><strong>{service_name}</strong></p><p>Date: {date}</p><p>Time: {time}</p><p>See you soon!</p></body></html>'},
                {"template_key": "reminder_3h_en", "subject_en": "Reminder: Your Appointment in 3 Hours!", "subject_ar": "تذكير", "language": "en", "category": "reminder", "body_html": '<html><body><h1>Reminder: Your Appointment is in 3 Hours!</h1><p>Hello {name},</p><p>Your appointment is coming up soon:</p><p><strong>{service_name}</strong></p><p>Time: {time}</p><p>See you soon!</p></body></html>'},
            ]
            for tpl in templates:
                session.add(EmailTemplate(**tpl))
            await session.commit()
            logger.info(f"Seeded {len(templates)} email templates")


async def main():
    """Main entry point."""
    logger.info("=" * 60)
    logger.info("RUS ELITE SPA Telegram Bot v7.0 - Starting...")
    logger.info("=" * 60)

    from config import bot_config
    from aiogram import Bot, Dispatcher
    from aiogram.client.default import DefaultBotProperties
    from aiogram.fsm.storage.memory import MemoryStorage
    from database.db_setup import init_db, close_db
    from handlers.client_handlers import router as client_router
    from handlers.admin_handlers import router as admin_router
    from middlewares.middlewares import (
        LoggingMiddleware, LanguageMiddleware,
        RateLimitMiddleware, ErrorHandler
    )
    from services.reminder_service import ReminderService

    # Validate config
    if not bot_config.BOT_TOKEN or bot_config.BOT_TOKEN in ("YOUR_BOT_TOKEN_HERE", ""):
        logger.error("=" * 60)
        logger.error("FATAL: BOT_TOKEN is not configured!")
        logger.error("Please create a .env file in the bot directory with:")
        logger.error("  BOT_TOKEN=your_actual_bot_token_from_botfather")
        logger.error("Get your token from: https://t.me/BotFather")
        logger.error("=" * 60)
        sys.exit(1)

    logger.info(f"Bot Name: {bot_config.BOT_NAME}")
    logger.info(f"Admin IDs: {bot_config.ADMIN_IDS}")
    logger.info(f"Language: {bot_config.DEFAULT_LANGUAGE} | Timezone: {bot_config.TIMEZONE}")

    # Initialize database
    try:
        await init_db()
        logger.info("Database initialized")
    except Exception as e:
        logger.error(f"Database init failed: {e}")
        sys.exit(1)

    # Seed database
    try:
        await seed_database()
    except Exception as e:
        logger.warning(f"Seeding issue (non-fatal): {e}")

    # Initialize bot
    bot = Bot(
        token=bot_config.BOT_TOKEN,
        default=DefaultBotProperties(
            parse_mode="HTML",
            link_preview_is_disabled=True,
        ),
    )

    # Dispatcher
    storage = MemoryStorage()
    dp = Dispatcher(storage=storage)

    # Register middlewares
    dp.update.middleware(ErrorHandler())
    dp.update.middleware(LoggingMiddleware())
    dp.update.middleware(LanguageMiddleware())
    dp.update.middleware(RateLimitMiddleware(
        max_messages=bot_config.RATE_LIMIT_MESSAGES,
        window_seconds=60,
    ))
    dp.callback_query.middleware(ErrorHandler())
    dp.callback_query.middleware(LoggingMiddleware())
    dp.callback_query.middleware(RateLimitMiddleware(
        max_messages=bot_config.RATE_LIMIT_CALLBACKS,
        window_seconds=60,
    ))

    # Register routers (client first, then admin)
    dp.include_router(client_router)
    dp.include_router(admin_router)

    # Reminder service
    reminder_service = ReminderService(bot)
    dp["reminder_service"] = reminder_service

    # Background tasks
    async def reminder_loop():
        """Background task for reminders and feedback requests."""
        await asyncio.sleep(60)  # Wait for bot to fully start
        while True:
            try:
                await reminder_service.check_and_send_reminders()
                await reminder_service.request_feedbacks()
            except Exception as e:
                logger.error(f"Reminder loop error: {e}")
            await asyncio.sleep(900)  # Every 15 minutes

    # Get bot info
    try:
        bot_info = await bot.get_me()
        logger.info(f"Bot: @{bot_info.username} (ID: {bot_info.id})")
    except Exception as e:
        logger.error(f"Failed to connect to Telegram API: {e}")
        logger.error("Please check your BOT_TOKEN in .env file.")
        logger.error("If the token is invalid, create a new one from @BotFather.")
        sys.exit(1)

    logger.info("Bot is running! Press Ctrl+C to stop.")
    logger.info("=" * 60)

    # Start
    reminder_bg = None
    try:
        reminder_bg = asyncio.create_task(reminder_loop())
        await dp.start_polling(
            bot,
            allowed_updates=dp.resolve_used_update_types(),
            close_bot_session=True,
        )
    finally:
        if reminder_bg:
            reminder_bg.cancel()
            try:
                await reminder_bg
            except asyncio.CancelledError:
                pass
        await close_db()
        logger.info("Bot stopped.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Bot stopped by user.")
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        sys.exit(1)