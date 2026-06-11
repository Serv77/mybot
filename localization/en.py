class EnglishMessages:
    """All English text templates for RUS ELITE SPA Telegram Bot."""

    # =========================================================================
    # Onboarding
    # =========================================================================
    ONBOARD_WELCOME = (
        "Welcome to RUS ELITE SPA! 🌟\n\n"
        "We're delighted to have you here. To provide you with the best "
        "personalized experience, let's set up your profile quickly."
    )
    ONBOARD_SELECT_LANG = (
        "🌐 Select Your Language\n\n"
        "Please choose your preferred language to continue:"
    )
    ONBOARD_ASK_NAME = (
        "📝 Step 1 of 3: Your Name\n\n"
        "Please enter your full name so we can personalize your experience."
    )
    ONBOARD_ASK_PHONE = (
        "📱 Step 2 of 3: Phone Number\n\n"
        "Please share your phone number so we can send you booking "
        "confirmations and reminders.\n\n"
        "You can use the button below to share it automatically."
    )
    ONBOARD_ASK_EMAIL = (
        "✉️ Step 3 of 3: Email Address\n\n"
        "Please provide your email address to receive booking receipts "
        "and special offers."
    )
    ONBOARD_INVALID_NAME = (
        "⚠️ Invalid Name\n\n"
        "Please enter a valid name (at least 2 characters, letters and spaces only)."
    )
    ONBOARD_INVALID_PHONE = (
        "⚠️ Invalid Phone Number\n\n"
        "Please provide a valid phone number. You can use the button below "
        "to share it automatically."
    )
    ONBOARD_INVALID_EMAIL = (
        "⚠️ Invalid Email Address\n\n"
        "Please enter a valid email address (e.g., name@example.com)."
    )
    ONBOARD_COMPLETE = (
        "🎉 Profile Setup Complete!\n\n"
        "Welcome, {name}! Your profile has been created successfully.\n\n"
        "You're all set to explore our services and book your first appointment. "
        "Enjoy the RUS ELITE SPA experience!"
    )

    # =========================================================================
    # Main Menu
    # =========================================================================
    MAIN_MENU = (
        "Hello, {name}! 👋\n\n"
        "Welcome to RUS ELITE SPA — your sanctuary of luxury and relaxation.\n\n"
        "How can we assist you today?"
    )
    WELCOME = (
        "🌟 Welcome to RUS ELITE SPA 🌟\n\n"
        "Your premium wellness destination in the heart of the city. "
        "Experience world-class treatments, expert therapists, and "
        "an atmosphere of pure tranquility.\n\n"
        "How may we serve you today?"
    )
    WELCOME_BACK = (
        "Welcome back, {name}! 😊\n\n"
        "It's great to see you again at RUS ELITE SPA.\n\n"
        "What would you like to do today?"
    )

    # =========================================================================
    # Buttons
    # =========================================================================
    BTN_SERVICES = "💆 Services & Prices"
    BTN_BOOK_NOW = "📅 Book Appointment"
    BTN_MY_BOOKINGS = "📋 My Appointments"
    BTN_MY_PROFILE = "👤 My Profile"
    BTN_SERVICES_PRICES = "💎 Services & Prices"
    BTN_ABOUT = "🏛️ About Center"
    BTN_FAQ = "❓ FAQ"
    BTN_CONTACT_US = "📞 Contact Us"
    BTN_CHANGE_LANGUAGE = "🌐 العربية"
    BTN_BACK = "↩️ Back"
    BTN_CANCEL = "❌ Cancel"
    BTN_CONFIRM = "✅ Confirm"
    BTN_YES = "✅ Yes"
    BTN_NO = "❌ No"
    BTN_HOME = "🏠 Home"
    BTN_NEXT = "▶️ Next"
    BTN_PREV = "◀️ Previous"

    # =========================================================================
    # Services
    # =========================================================================
    SERVICES_CHOOSE_CATEGORY = (
        "💆 Choose a Service Category\n\n"
        "Browse our carefully curated collection of premium spa treatments. "
        "Select a category below to explore our services:"
    )
    BTN_CAT_SIGNATURE = "✨ Signature Treatments"
    BTN_CAT_STANDARD = "💆 Standard Services"
    BTN_CAT_FACIAL = "🌸 Facial & Skincare"
    BTN_CAT_MOROCCAN_BATH = "🧖 Moroccan Bath"
    BTN_CAT_SPECIAL = "🎁 Special Packages"

    SERVICE_DETAIL = (
        "✨ {service_name}\n\n"
        "{description}\n\n"
        "💰 Pricing:\n"
        "{price_list}"
    )
    SERVICE_POPULAR = "🔥 Popular Choice"
    SERVICE_INCLUDES_TAX = "(Prices include 15% VAT)"
    SERVICE_EXCLUDES_TAX = "(Prices exclude 15% VAT)"
    SERVICE_COUPLE_INFO = "💑 Couple's Option Available — Double the relaxation with your loved one!"
    BTN_BOOK_THIS_SERVICE = "📅 Book This Service"

    # =========================================================================
    # Booking
    # =========================================================================
    BOOKING_TITLE = (
        "📅 Book Your Appointment\n\n"
        "Let's schedule your perfect spa experience. Follow the steps below."
    )
    BOOKING_SELECT_DURATION = (
        "⏱️ Select Duration\n\n"
        "How long would you like your session to be?"
    )
    BOOKING_IS_COUPLE = (
        "💑 Booking Type\n\n"
        "Is this a single or couple's session?"
    )
    BTN_SINGLE = "👤 Single Session"
    BTN_COUPLE = "💑 Couple's Session"

    BOOKING_SELECT_DATE = (
        "📆 Select Date\n\n"
        "Choose your preferred date for the appointment."
    )
    BOOKING_SELECT_TIME = (
        "🕐 Select Time\n\n"
        "Choose your preferred time slot."
    )
    BOOKING_SELECT_EXPERT = (
        "👩‍⚕️ Select Your Therapist\n\n"
        "Would you like to choose a specific therapist, or should we "
        "assign the best available one?"
    )
    BTN_ANY_EXPERT = "🔀 Any Available Expert"
    BTN_CHOOSE_EXPERT = "👩‍⚕️ Choose Specific Expert"

    BOOKING_SUMMARY = (
        "📋 Booking Summary\n\n"
        "🔹 Service: {service_name}\n"
        "🔹 Duration: {duration}\n"
        "🔹 Type: {booking_type}\n"
        "🔹 Date: {date}\n"
        "🔹 Time: {time}\n"
        "🔹 Therapist: {expert}\n"
        "🔹 Estimated Price: {price}\n\n"
        "Please review the details above. Would you like to confirm this booking?"
    )
    BOOKING_CONFIRM_PROMPT = (
        "Are you sure you want to confirm this appointment?"
    )
    BTN_CONFIRM_BOOKING = "✅ Confirm Booking"
    BTN_MODIFY_BOOKING = "✏️ Modify Booking"

    BOOKING_SUCCESS = (
        "✅ Booking Confirmed!\n\n"
        "📋 Booking ID: <code>{ref}</code>\n"
        "💎 Service: {service}\n"
        "📅 Date: {date}\n"
        "⏰ Time: {time}\n"
        "⏱️ Duration: {duration}\n"
        "👩‍⚕️ Therapist: {expert}\n"
        "💰 Price: {price}\n\n"
        "You will receive a confirmation email shortly.\n\n"
        "Thank you for choosing {spa_name}!"
    )
    BOOKING_CANCELLED = (
        "✅ Appointment Cancelled\n\n"
        "Your appointment (ID: {booking_id}) has been successfully cancelled.\n\n"
        "If you change your mind, feel free to book a new appointment anytime."
    )
    BOOKING_CANNOT_CANCEL = (
        "⚠️ Cannot Cancel Appointment\n\n"
        "This appointment cannot be cancelled. It may be too close to the "
        "scheduled time or already in progress.\n\n"
        "Please contact us directly for assistance: {contact_info}"
    )

    DOUBLE_BOOKING_ERROR = (
        "⚠️ Booking Conflict\n\n"
        "You already have an appointment scheduled for this date and time. "
        "Please choose a different time slot or cancel your existing booking first."
    )
    SLOT_UNAVAILABLE_ERROR = (
        "⚠️ Slot Unavailable\n\n"
        "Sorry, this time slot is no longer available. It may have been "
        "booked by another customer. Please select a different time."
    )
    OUTSIDE_HOURS_ERROR = (
        "⚠️ Outside Operating Hours\n\n"
        "The selected time is outside our operating hours.\n\n"
        "📍 Working Hours:\n"
        "Monday – Thursday: 10:00 AM – 10:00 PM\n"
        "Friday – Saturday: 10:00 AM – 12:00 AM\n"
        "Sunday: 2:00 PM – 10:00 PM\n\n"
        "Please choose a time within these hours."
    )

    # =========================================================================
    # My Bookings
    # =========================================================================
    MY_BOOKINGS_TITLE = (
        "📋 My Appointments\n\n"
        "Here's a list of your upcoming and recent appointments:"
    )
    NO_BOOKINGS = (
        "📭 No Appointments Found\n\n"
        "You don't have any appointments scheduled. "
        "Would you like to book one now?"
    )
    BOOKING_ITEM = (
        "📌 Booking #{booking_id}\n"
        "🔹 Service: {service_name}\n"
        "🔹 Date: {date}\n"
        "🔹 Time: {time}\n"
        "🔹 Status: {status}"
    )
    BTN_CANCEL_BOOKING = "❌ Cancel This Booking"
    BTN_VIEW_DETAILS = "👁️ View Details"

    STATUS_PENDING = "⏳ Pending"
    STATUS_CONFIRMED = "✅ Confirmed"
    STATUS_IN_PROGRESS = "🔄 In Progress"
    STATUS_COMPLETED = " ✔️ Completed"
    STATUS_CANCELLED = "❌ Cancelled"

    # =========================================================================
    # Profile
    # =========================================================================
    PROFILE_TITLE = (
        "👤 My Profile\n\n"
        "Here's your profile information:"
    )
    PROFILE_INFO = (
        "👤 {name}\n\n"
        "📱 Phone: {phone}\n"
        "✉️ Email: {email}\n"
        "🌐 Language: {language}\n"
        "🗓️ Total Visits: {visits}\n"
        "🔗 Referral Code: {referral_code}\n"
        "📅 Member Since: {member_since}"
    )
    BTN_EDIT_NAME = "✏️ Edit Name"
    BTN_EDIT_PHONE = "✏️ Edit Phone"
    BTN_EDIT_EMAIL = "✏️ Edit Email"
    BTN_CHANGE_LANG = "🌐 Change Language"
    BTN_MY_HISTORY = "📜 Visit History"
    BTN_REFERRAL = "🎁 Referral Program"

    PROFILE_UPDATED = (
        "✅ Profile Updated\n\n"
        "Your profile has been updated successfully!"
    )
    # === Referral System ===
    REFERRAL_TITLE = (
        "🎁 Referral Program\n\n"
        "Share your experience with friends and get 15% off your next booking!\n\n"
        "How it works:\n"
        "1. Invite a friend to visit RUS ELITE SPA\n"
        "2. When your friend completes 3 bookings, you get an automatic discount\n"
        "3. Your friend also gets 10% off their first booking\n\n"
        "🔗 Your referral code:\n{referral_code}"
    )
    REFERRAL_STATS = (
        "🎁 Referral Statistics\n\n"
        "👥 Friends Referred: {referrals_count}\n"
        "✅ Active Friends (3+ bookings): {active_referrals}\n"
        "🎉 Discounts Earned: {discounts_earned}\n"
        "💰 Total Saved: {total_saved} AED"
    )
    FIRST_BOOKING_DISCOUNT = (
        "🎁 Welcome! You have 10% off your first booking!\n\n"
        "This is a welcome gift from your friend who referred you.\n"
        "Enjoy the RUS ELITE SPA experience!"
    )

    NOTIFICATION_STATUS = (
        "🔔 Notification Preferences\n\n"
        "Manage how you'd like to receive notifications from us:"
    )
    BTN_TOGGLE_REMINDERS = "⏰ Booking Reminders: {status}"
    BTN_TOGGLE_EMAIL = "📧 Email Notifications: {status}"

    # =========================================================================
    # About Center
    # =========================================================================
    ABOUT_TITLE = (
        "🏛️ About {spa_name}"
    )
    ABOUT_TEXT = (
        "🏛️ About RUS ELITE SPA\n\n"
        "RUS ELITE SPA is a premier luxury wellness center dedicated to "
        "providing an unparalleled spa experience. Nestled in the heart of "
        "the city, our center combines elegant ambiance with world-class "
        "treatments to rejuvenate your body, mind, and soul.\n\n"
        "🌟 Our Mission\n"
        "To deliver exceptional wellness services that exceed expectations, "
        "using only the finest products and techniques from around the world.\n\n"
        "👩‍⚕️ Our Team\n"
        "Our team of certified therapists and wellness experts bring years "
        "of international experience, ensuring every visit is a transformative "
        "journey of relaxation and renewal.\n\n"
        "🏆 What Sets Us Apart\n"
        "• Premium organic and imported products\n"
        "• Highly trained and certified therapists\n"
        "• Luxurious private treatment rooms\n"
        "• Couple-friendly facilities\n"
        "• Complimentary refreshments\n"
        "• Convenient online booking\n\n"
        "📍 Working Hours:\n"
        "Monday – Thursday: 10:00 AM – 10:00 PM\n"
        "Friday – Saturday: 10:00 AM – 12:00 AM\n"
        "Sunday: 2:00 PM – 10:00 PM\n\n"
        "We invite you to discover the art of relaxation at RUS ELITE SPA."
    )

    # =========================================================================
    # FAQ
    # =========================================================================
    FAQ_TITLE = (
        "❓ Frequently Asked Questions\n\n"
        "Find answers to the most common questions about our services and policies."
    )
    BTN_FAQ_BACK = "↩️ Back to FAQ"
    FAQ_CATEGORIES = (
        "📋 FAQ Categories\n\n"
        "Choose a topic to browse related questions:"
    )

    # =========================================================================
    # Contact
    # =========================================================================
    CONTACT_INFO = (
        "📞 Contact RUS ELITE SPA\n\n"
        "📍 Address: {address}\n"
        "📱 Phone: {phone}\n"
        "💬 WhatsApp: {whatsapp}\n"
        "🌐 Website: {website}\n\n"
        "⏰ Working Hours:\n"
        "{working_hours}\n\n"
        "We'd love to hear from you! Choose an option below to reach us."
    )
    BTN_CALL_US = "📞 Call Us"
    BTN_WHATSAPP = "💬 WhatsApp"
    BTN_GET_DIRECTIONS = "📍 Get Directions"
    BTN_VISIT_WEBSITE = "🌐 Visit Website"

    # =========================================================================
    # Reminders
    # =========================================================================
    REMINDER_24H = (
        "⏰ Appointment Reminder (24 Hours)\n\n"
        "Hi {name}! This is a friendly reminder that you have an appointment "
        "at RUS ELITE SPA tomorrow.\n\n"
        "🔹 Service: {service_name}\n"
        "🔹 Date: {date}\n"
        "🔹 Time: {time}\n"
        "🔹 Therapist: {expert}\n\n"
        "If you need to reschedule, please cancel at least 3 hours in advance.\n"
        "See you soon! 🌟"
    )
    REMINDER_3H = (
        "🔔 Appointment Reminder (3 Hours)\n\n"
        "Hi {name}! Your appointment at RUS ELITE SPA is in 3 hours.\n\n"
        "🔹 Service: {service_name}\n"
        "🔹 Time: {time}\n"
        "🔹 Booking ID: {booking_id}\n\n"
        "We're looking forward to welcoming you! 🌟"
    )

    # =========================================================================
    # Email confirmation messages
    # =========================================================================
    EMAIL_SENT_CONFIRMATION = (
        "📧 Confirmation Email Sent\n\n"
        "A detailed booking confirmation has been sent to your email address. "
        "Please check your inbox (and spam folder) for the confirmation."
    )

    # =========================================================================
    # Feedback
    # =========================================================================
    FEEDBACK_REQUEST = (
        "💬 Share Your Experience\n\n"
        "Hi {name}! How was your recent visit to RUS ELITE SPA?\n\n"
        "Your feedback helps us improve and continue delivering exceptional service. "
        "Please rate your experience from 1 to 5 stars and leave a comment."
    )
    FEEDBACK_THANKYOU = (
        "🙏 Thank You for Your Feedback!\n\n"
        "We truly appreciate you taking the time to share your experience. "
        "Your feedback is invaluable in helping us provide the best possible service.\n\n"
        "We hope to see you again soon at RUS ELITE SPA! 🌟"
    )

    # =========================================================================
    # Errors
    # =========================================================================
    ERROR_GENERIC = (
        "⚠️ Something Went Wrong\n\n"
        "An unexpected error occurred. Please try again later.\n\n"
        "If the problem persists, please contact our support team."
    )
    ERROR_SERVICE_UNAVAILABLE = (
        "⚠️ Service Unavailable\n\n"
        "The requested service is currently unavailable. "
        "Please check back later or contact us for alternatives."
    )
    ERROR_SLOT_UNAVAILABLE = (
        "⚠️ Time Slot Unavailable\n\n"
        "This time slot has already been booked. "
        "Please select a different time."
    )
    ERROR_INVALID_INPUT = (
        "⚠️ Invalid Input\n\n"
        "The information you provided is not valid. Please check and try again."
    )
    ERROR_BOOKING_NOT_FOUND = (
        "⚠️ Booking Not Found\n\n"
        "We couldn't find the booking you're looking for. "
        "It may have been cancelled or the ID is incorrect."
    )
    ERROR_ADMIN_ONLY = (
        "🔒 Access Denied\n\n"
        "This feature is reserved for administrators only."
    )

    # =========================================================================
    # Admin
    # =========================================================================
    ADMIN_ENTER_PIN = (
        "🔒 Admin Access\n\n"
        "Please enter the admin PIN to continue."
    )
    ADMIN_INVALID_PIN = (
        "❌ Invalid PIN\n\n"
        "The PIN you entered is incorrect. Please try again."
    )
    ADMIN_PIN_CHANGED = "✅ PIN has been changed successfully!"
    ADMIN_PANEL_TITLE = (
        "🔧 Admin Panel\n\n"
        "Welcome to the RUS ELITE SPA administration panel.\n\n"
        "Select an option below to manage the bot."
    )
    BTN_ADMIN_STATS = "📊 Statistics"
    BTN_ADMIN_USERS = "👥 Users"
    BTN_ADMIN_APPOINTMENTS = "📋 Appointments"
    BTN_ADMIN_CONTENT = "📝 Content Management"
    BTN_ADMIN_EXPORTS = "📥 Exports"
    BTN_ADMIN_BROADCAST = "📢 Broadcast Message"
    BTN_ADMIN_SETTINGS = "⚙️ Settings"
    BTN_ADMIN_CHANGE_PIN = "🔑 Change PIN"
    BTN_ADMIN_BACK = "↩️ Back to Menu"

    ADMIN_STATS = (
        "📊 Bot Statistics\n\n"
        "👥 Total Users: {total_users}\n"
        "📈 Active Users (30d): {active_users}\n"
        "📋 Total Bookings: {total_bookings}\n"
        "📅 Today's Bookings: {today_bookings}\n"
        "💰 Revenue (30d): {revenue}\n"
        "⭐ Avg Rating: {avg_rating}\n"
        "🆕 New Users (30d): {new_users}\n"
        "❌ Cancellations (30d): {cancellations}"
    )
    ADMIN_USER_DETAIL = (
        "👤 User Details\n\n"
        "🔹 Name: {name}\n"
        "🔹 Telegram ID: {telegram_id}\n"
        "🔹 Username: @{username}\n"
        "🔹 Phone: {phone}\n"
        "🔹 Email: {email}\n"
        "🔹 Language: {language}\n"
        "🔹 Total Bookings: {total_bookings}\n"
        "🔹 Total Spent: {total_spent}\n"
        "🔹 Referral Code: {referral_code}\n"
        "🔹 Last Visit: {last_visit}\n"
        "🔹 Joined: {joined_at}"
    )
    ADMIN_BOOKING_DETAIL = (
        "📋 Booking Details\n\n"
        "🔹 Booking ID: {booking_id}\n"
        "🔹 Customer: {customer_name}\n"
        "🔹 Service: {service_name}\n"
        "🔹 Date: {date}\n"
        "🔹 Time: {time}\n"
        "🔹 Duration: {duration}\n"
        "🔹 Type: {booking_type}\n"
        "🔹 Therapist: {expert}\n"
        "🔹 Price: {price}\n"
        "🔹 Status: {status}\n"
        "🔹 Created At: {created_at}\n"
        "🔹 Notes: {notes}"
    )

    # =========================================================================
    # Time Slots
    # =========================================================================
    TIME_SLOTS_TITLE = (
        "🕐 Available Time Slots\n\n"
        "Select a time slot for {date}:"
    )
    NO_SLOTS_AVAILABLE = (
        "⚠️ No Slots Available\n\n"
        "There are no available time slots for the selected date. "
        "Please choose a different date."
    )

    # =========================================================================
    # Location
    # =========================================================================
    BTN_OUR_LOCATION = "📍 Our Location"
    LOCATION_TITLE = "📍 Our Location"
    LOCATION_ADDRESS = "Address: {address}"
    LOCATION_PHONE = "Phone: {phone}"
    LOCATION_WEBSITE = "Website: {website}"
    LOCATION_GOOGLE_MAPS = "🗺️ Open in Google Maps"
    LOCATION_HOURS = "Working Hours: {hours}"

    # =========================================================================
    # Cancellation
    # =========================================================================
    BOOKING_CANCELLED_SUCCESS = (
        "✅ Your booking has been cancelled successfully.\n\n"
        "Booking ID: {ref}\n"
        "Service: {service}\n"
        "Date: {date}\n"
        "Time: {time}\n\n"
        "You can book a new appointment anytime."
    )
    CANCEL_CONFIRM_TEXT = (
        "⚠️ Are you sure you want to cancel this appointment?\n\n"
        "{service}\n"
        "📅 {date} at {time}\n\n"
        "This action cannot be undone."
    )

    # =========================================================================
    # No Available Slots
    # =========================================================================
    NO_AVAILABLE_SLOTS = (
        "⚠️ No time slots available for the selected date.\n\n"
        "Please try a different date."
    )

    # =========================================================================
    # Admin PIN Change Flow
    # =========================================================================
    ADMIN_PIN_OLD_REQUEST = (
        "🔒 Change PIN\n\n"
        "Please enter your CURRENT PIN first:"
    )
    ADMIN_PIN_OLD_INCORRECT = (
        "❌ Incorrect current PIN.\n\n"
        "The PIN you entered doesn't match. Please try again."
    )
    ADMIN_PIN_NEW_REQUEST = (
        "✅ Current PIN verified.\n\n"
        "Please enter your NEW 4-digit PIN:"
    )

    # =========================================================================
    # Admin Content Management
    # =========================================================================
    ADMIN_CONTENT_TITLE = (
        "📝 Content Management\n\n"
        "Select what you want to manage:"
    )
    ADMIN_SERVICES_TITLE = (
        "💆 Services Management\n\n"
        "Select a service to edit:"
    )
    ADMIN_CENTER_INFO_TITLE = (
        "🏛️ Center Information\n\n"
        "Select a field to edit:"
    )
    ADMIN_WORKING_HOURS_TITLE = (
        "🕐 Working Hours\n\n"
        "Current schedule:"
    )
    BTN_ADMIN_EMAIL_TEMPLATES = "📧 Email Templates"
    ADMIN_EMAIL_TEMPLATES_TITLE = (
        "📧 Email Templates\n\n"
        "Select a template to edit:"
    )
    BTN_ADMIN_LANGUAGE = "🌐 Language"
    ADMIN_LANGUAGE_CHANGED = "✅ Admin panel language changed."