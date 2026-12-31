import json
from collections import OrderedDict

from profile.profile_fields import (
    ALL_MODES,
    HIDDEN,
    IDENTITY_MODES,
    REQUIRED,
    mode_choices,
)

# Languages member emails can be written in. The codes match the frontend's
# locales. Each one other than English needs a catalog under memberportal/locale/.
EMAIL_LANGUAGES = (("en-AU", "English"), ("sv-SE", "Svenska"))

# The services email can be sent through. Each has a backend in
# services.emails.CONNECTIONS.
EMAIL_SERVICES = (("postmark", "Postmark"), ("smtp", "SMTP"))

# The settings each service uses. The settings page shows only those of the
# service chosen in EMAIL_SERVICE.
EMAIL_SERVICE_FIELDS = {
    "postmark": ("POSTMARK_API_KEY",),
    "smtp": (
        "SMTP_HOST",
        "SMTP_PORT",
        "SMTP_USERNAME",
        "SMTP_PASSWORD",
        "SMTP_USE_TLS",
        "SMTP_USE_SSL",
    ),
}

CONSTANCE_ADDITIONAL_FIELDS = {
    # Masked on screen. The value is still sent back unchanged when the page is
    # saved, rather than blanked, and the browser is told not to fill in the
    # admin's own login password.
    "password": [
        "django.forms.fields.CharField",
        {
            "widget": "django.forms.PasswordInput",
            "widget_kwargs": {
                "render_value": True,
                "attrs": {"autocomplete": "new-password"},
            },
            "required": False,
        },
    ],
    "email_language": [
        "django.forms.fields.ChoiceField",
        {"widget": "django.forms.Select", "choices": EMAIL_LANGUAGES},
    ],
    # The PROFILE_FIELD_* settings; the values are explained in
    # profile/profile_fields.py.
    "profile_identity_field_mode": [
        "django.forms.fields.ChoiceField",
        {"widget": "django.forms.Select", "choices": mode_choices(IDENTITY_MODES)},
    ],
    "profile_field_mode": [
        "django.forms.fields.ChoiceField",
        {"widget": "django.forms.Select", "choices": mode_choices(ALL_MODES)},
    ],
    "email_service": [
        "django.forms.fields.ChoiceField",
        {
            "widget": "api_admin_tools.widgets.EmailServiceSelect",
            "widget_kwargs": {
                "attrs": {"data-email-service-fields": json.dumps(EMAIL_SERVICE_FIELDS)}
            },
            "choices": EMAIL_SERVICES,
        },
    ],
}

# Help text shared by the PROFILE_FIELD_* settings.
_IDENTITY_FIELD_MODES_HELP = (
    " Required: members must fill it in and can change it, but not clear it. "
    "Required, only admins edit: members fill it in at signup; after that only "
    "admins can change it."
)
_FIELD_MODES_HELP = (
    " Hidden: not asked for; anything already stored is kept and shown only to "
    "admins. Optional: members may leave it blank and can change it. Optional, "
    "only admins edit: members may fill it in once while it is empty; after "
    "that only admins can change it. Required: members must fill it in and can "
    "change it, but not clear it. Required, only admins edit: members must fill "
    "it in once; after that only admins can change it."
)

CONSTANCE_CONFIG = {
    # General site info
    "SITE_NAME": (
        "MemberMatters Portal",
        "The title shown at the top of the page and as the tab title.",
    ),
    "SITE_OWNER": (
        "MemberMatters",
        "The name of the legal entity/association/club that is running this site.",
    ),
    "SITE_LOCALE_CURRENCY": (
        "en-AU",
        "The locale to use on the frontend JUST FOR CURRENCY. Please check "
        "https://membermatters.org/en/latest/POST_INSTALL_STEPS.html#locale-language-configuration for IMPORTANT considerations "
        "and supported locales before configuring.",
    ),
    "SITE_BANNER": (
        "",
        "A site wide banner that can display useful information. Leave empty to turn off.",
    ),
    # Email config
    "EMAIL_SYSADMIN": (
        "example@example.com",
        "The default sysadmin email that should receive technical errors etc.",
    ),
    "EMAIL_ADMIN": (
        "example@example.com",
        "The default admin email that should receive administrative notifications.",
    ),
    "EMAIL_DEFAULT_FROM": (
        '"MemberMatters Portal" <example@example.org>',
        "The default email that outbound messages are sent from.",
    ),
    "EMAIL_LANGUAGE": (
        "en-AU",
        "The language of emails sent to members. Emails to admins are always in English.",
        "email_language",
    ),
    "SITE_MAIL_ADDRESS": (
        "123 Example St, Nowhere",
        "This address is used in the footer of all emails for anti spam.",
    ),
    # URLs
    "SITE_URL": (
        "https://membermatters.org",
        "The publicly accessible URL of your MemberMatters instance.",
    ),
    "MAIN_SITE_URL": ("https://membermatters.org", "The URL of your main website."),
    "POST_INDUCTION_URL": (
        "https://eventbrite.com.au",
        "The URL members should visit to book in for a site induction after finishing the online induction."
        " (displayed during signup if REQUIRE_ACCESS_CARD == True and MEMBER_CAN_ENTER_ACCESS_CARD == False)",
    ),
    # Logo and favicon
    "SITE_LOGO": (
        "https://brisbanemaker.space/wp-content/uploads/2021/10/BMS-Logo-ONLY.png",
        "Site logo (rectangular)",
    ),
    "SITE_FAVICON": (
        "https://brisbanemaker.space/wp-content/uploads/2021/10/favicon.png",
        "Site favicon (square)",
    ),
    "STATS_CARD_IMAGE": (
        "https://brisbanemaker.space/wp-content/uploads/2021/09/cool-students-studying-with-books-in-classroom-Y2DA4MC.jpg.webp",
        "Image to use for the site statistics card.",
    ),
    "MENU_BACKGROUND": (
        "",
        "[Optional] Image to use as the background in the menu. Leave blank for the default background image.",
    ),
    # Custom theme colors
    "THEME_PRIMARY": ("#278ab0", "Custom primary theme colour"),
    "THEME_TOOLBAR": ("#0461b1", "Custom toolbar theme colour"),
    "THEME_ACCENT": ("#189ab4", "Custom accent theme colour"),
    # Localisation of terminology
    "MEMBERBUCKS_NAME": (
        "Memberbucks",
        "You can customise the name of the built in currency.",
    ),
    "WEBCAM_PAGE_URLS": (
        """[["Example", "https://brisbanemaker.space/wp-content/uploads/2021/10/BMS-Logo-ONLY.png"]]""",
        "A JSON serialised array of URLs to pull webcam images from.",
    ),
    "WELCOME_EMAIL_CARDS": (
        "",
        'A JSON array of cards shown in the welcome email. Each card: {"title": "...", "description": "<p>...</p>", "url": "https://...", "btn_text": "..."}. Leave blank (the default) to use the dashboard\'s Member Resources cards, which are edited in Admin Tools -> Dashboard Cards. Set it to [] for no cards.',
    ),
    "TERMS_ACCEPTANCE_CARDS": (
        "[]",
        'A JSON array of cards shown as a required Terms & Conditions step during signup. Each card: {"icon": "mdi-...", "title": "...", "body_html": "<p>...</p>", "checkbox_text": "..."}. The step is skipped when the array is empty.',
    ),
    # CAPTCHA (bot protection) config
    "ENABLE_CAPTCHA": (
        False,
        "Require a CAPTCHA (Cloudflare Turnstile) on signup, login, and password-reset requests. When off — or when keys are unset — CAPTCHA is skipped, keeping fresh installs and CI working.",
    ),
    "CAPTCHA_SITE_KEY": (
        "",
        "CAPTCHA PUBLIC site key (sent to the browser). Add every hostname your portal answers on to this key's domain list at the provider, or the challenge won't load for your members.",
    ),
    "CAPTCHA_SECRET_KEY": (
        "",
        "CAPTCHA PRIVATE secret key (server-side verification only).",
    ),
    "CAPTCHA_ALLOWED_HOSTNAMES": (
        "",
        "[Optional] Comma-separated hostnames the CAPTCHA token may be solved on (e.g. 'portal.example.org'). When set, a token whose verified hostname isn't listed is rejected, blocking tokens farmed on a clone site that embeds your public site key. Leave empty to skip hostname checking.",
    ),
    # Stripe config
    "ENABLE_STRIPE": (True, "Enable use of Stripe for payments."),
    "STRIPE_PUBLISHABLE_KEY": ("", "Set this to your Stripe PUBLIC API key."),
    "STRIPE_SECRET_KEY": ("", "Set this to your Stripe PRIVATE API key."),
    "STRIPE_WEBHOOK_SECRET": (
        "",
        "Set this to a secret value to verify that a webhook came from Stripe.",
    ),
    "STRIPE_MEMBERBUCKS_TOPUP_OPTIONS": (
        "[1000, 2000, 3000]",
        "This is a JSON array of top-up amounts in cents.",
    ),
    "ENABLE_STRIPE_MEMBERSHIP_PAYMENTS": (
        False,
        "Enable integration with stripe for membership payments.",
    ),
    "ENABLE_NEW_SUBSCRIPTIONS": (
        True,
        "Allow members to start NEW membership subscriptions. Renewals (Stripe "
        "invoice.paid webhook), pending invoices being paid, and "
        "PaymentPlanResume for cancelling members are NOT affected by this "
        "toggle. Use this to pause new signups (e.g. capacity freeze) without "
        "breaking existing members.",
    ),
    "ENABLE_INVOICE_BILLING": (
        False,
        "Enable the 'Pay by Invoice' option during membership signup. "
        "When enabled, members may choose to receive a Stripe invoice by email "
        "instead of paying by card. Membership activation is deferred until the "
        "invoice is paid. REQUIRED Stripe setup: in Billing → Settings → "
        "Subscriptions and emails, configure 'Manage failed payments' to cancel "
        "the subscription after the invoice goes past due. Without this, "
        "members who never pay stay in 'pending' state indefinitely — it is "
        "the customer.subscription.deleted webhook (triggered by Stripe's "
        "auto-cancel) that moves the member back to 'inactive'. MemberMatters "
        "automatically voids the open invoice when that webhook fires, so no "
        "additional invoice-handling configuration is required in Stripe.",
    ),
    "INVOICE_DAYS_UNTIL_DUE": (
        31,
        "Number of days before a Stripe membership invoice is due. "
        "See ENABLE_INVOICE_BILLING for the required Stripe Dashboard setup "
        "that handles what happens once an invoice goes past due.",
    ),
    "INVOICE_BILLING_NOTE": (
        "Supported payment methods are: ",
        "Optional note displayed to members when they select invoice billing during signup. "
        "Use this for additional payment instructions, bank details, or other information. "
        "Leave empty to hide.",
    ),
    "BILLING_AUDIT_ENABLED": (
        True,
        "Run the nightly billing check, which compares every membership "
        "subscription with Stripe and emails EMAIL_ADMIN about any drift. It "
        "only reports: it never changes a member or anything in Stripe. Runs "
        "only when ENABLE_STRIPE_MEMBERSHIP_PAYMENTS is on and needs Celery, "
        "or a cron job running manage.py check_stripe_drift.",
    ),
    "BILLING_AUDIT_MAX_RPS": (
        5,
        "The most Stripe requests per second the billing check may make. "
        "Stripe allows 100 in live mode and 25 in test mode, shared with "
        "everything else the site does.",
    ),
    # ==== Membership Status Card ====
    "ENABLE_MEMBERSHIP_STATUS_CARD": (
        True,
        "Enable the membership status quick card on the dashboard.",
    ),
    # ==== Report Issue Services ====
    "ENABLE_REPORT_ISSUE": (
        True,
        "Enable the report issue feature in the portal.",
    ),
    # Email config
    "REPORT_ISSUE_ENABLE_EMAIL": (
        True,
        "Enable the submit issue to email integration.",
    ),
    # Discord config
    "REPORT_ISSUE_ENABLE_DISCORD": (
        False,
        "Enable the submit issue to Discord integration.",
    ),
    # Vikunja config
    "REPORT_ISSUE_ENABLE_VIKUNJA": (
        False,
        "Enable the submit issue to Vikunja integration.",
    ),
    "VIKUNJA_API_URL": ("", "Set this to your Vikunja instance public URL."),
    "VIKUNJA_API_TOKEN": ("", "Set this to your Vikunja API token."),
    "VIKUNJA_DEFAULT_PROJECT_ID": (
        "",
        "Set this to the ID of your default project to create issues in.",
    ),
    "VIKUNJA_DEFAULT_LABEL_ID": (
        "",
        "[optional] Set this to the ID of your default label if you want new issues to be tagged.",
    ),
    "VIKUNJA_TEAMS": (
        '[{"name": "Members", "oidcID": "members", "description": "The default team for all members.", "isPublic": false}]',
        "A JSON array of Vikunja teams to add users to when they login via SSO. Returned as an OIDC claim with the 'vikunja_teams' scope. Check Vikunja docs for syntax.",
    ),
    # Trello config
    "REPORT_ISSUE_ENABLE_TRELLO": (
        False,
        "Enable the submit issue to trello integration.",
    ),
    "TRELLO_API_KEY": ("", "Set this to your Trello API key."),
    "TRELLO_API_TOKEN": ("", "Set this to your Trello API token."),
    "TRELLO_ID_LIST": (
        "",
        "Set this to the ID of your card list you want issue " "to go to.",
    ),
    # Space API config
    "ENABLE_SPACE_DIRECTORY": (
        False,
        "Turn on the space directory API available at /api/spacedirectory.",
    ),
    "SPACE_DIRECTORY_OPEN": (False, "Sets the open state."),
    "SPACE_DIRECTORY_MESSAGE": (
        "This is the default MemberMatters (membermatters.org) space directory message.",
        "Sets the message.",
    ),
    "SPACE_DIRECTORY_ICON_OPEN": ("", "Sets the icon shown while in the open state."),
    "SPACE_DIRECTORY_ICON_CLOSED": (
        "",
        "Sets the icon shown while in the closed state.",
    ),
    "SPACE_DIRECTORY_LOCATION_ADDRESS": (
        "123 Setme St",
        "Sets the snail mail address.",
    ),
    "SPACE_DIRECTORY_LOCATION_LAT": (0.0, "Sets the latitude."),
    "SPACE_DIRECTORY_LOCATION_LON": (0.0, "Sets the longitude."),
    "SPACE_DIRECTORY_FED_SPACENET": (False, "Sets support for spacenet."),
    "SPACE_DIRECTORY_FED_SPACESAML": (False, "Sets support for spacesaml."),
    "SPACE_DIRECTORY_FED_SPACEPHONE": (False, "Sets support for spacephone."),
    "SPACE_DIRECTORY_CAMS": (
        "[]",
        "A JSON list of strings (URLs) that webcam snapshots of the space can be found.",
    ),
    "SPACE_DIRECTORY_CONTACT_EMAIL": (
        "notset@example.com",
        "Sets the general contact email.",
    ),
    "SPACE_DIRECTORY_CONTACT_TWITTER": ("", "Sets the twitter handle."),
    "SPACE_DIRECTORY_CONTACT_FACEBOOK": ("", "Sets the Facebook page URL."),
    "SPACE_DIRECTORY_CONTACT_PHONE": (
        "",
        "Sets the general contact phone number, include country code with a leading +.",
    ),
    "SPACE_DIRECTORY_PROJECTS": (
        "[]",
        "A JSON list of strings (URLs) to project sites like wikis, GitHub, etc.",
    ),
    "ENABLE_MEMBERBUCKS": (False, "Enable the spacebucks / memberbucks functionality."),
    "MEMBERBUCKS_MAX_TOPUP": ("50", "The maximum topup allowed in dollars."),
    "MEMBERBUCKS_CURRENCY": (
        "aud",
        "The currency to charge cards in - see Stripe documentation.",
    ),
    "ENABLE_THEME_SWIPE": (
        False,
        "Enable playing a member's theme song on a card swipe.",
    ),
    "THEME_SWIPE_URL": (
        "http://10.0.1.50/playmp3.php?nickname={}",
        "The URL to send a GET request to on a swipe if enabled.",
    ),
    "ENABLE_DOOR_BUMP_API": (
        False,
        "Enable an API endpoint that 'bumps' (temporarily unlocks) a door for third party integration.",
    ),
    "ENABLE_DISCORD_INTEGRATION": (
        False,
        "Enable posting a notification to the discord channel on a card swipe.",
    ),
    "DISCORD_DOOR_WEBHOOK": (
        "https://discordapp.com/api/webhooks/<token>",
        "Discord URL to send webhook notifications to.",
    ),
    "DISCORD_INTERLOCK_WEBHOOK": (
        "https://discordapp.com/api/webhooks/<token>",
        "Discord URL to send webhook notifications to.",
    ),
    "DISCORD_MEMBERBUCKS_PURCHASE_WEBHOOK": (
        "https://discordapp.com/api/webhooks/<token>",
        "Discord URL to send webhook notifications to for vending/memberbucks purchases.",
    ),
    "DISCORD_REPORT_ISSUE_WEBHOOK": (
        "https://discordapp.com/api/webhooks/<token>",
        "Discord URL to send webhook notifications to when reporting issues.",
    ),
    "ENABLE_DISCOURSE_SSO_PROTOCOL": (
        False,
        "Enable support for the discourse SSO protocol.",
    ),
    "DISCOURSE_SSO_PROTOCOL_SECRET_KEY": (
        "",
        "Secret key for the discourse SSO protocol (if enabled).",
    ),
    "GOOGLE_ANALYTICS_MEASUREMENT_ID": (
        "",
        "Enter your measurement ID to enable Google analytics. Only the new GA4 measurement IDs are supported. It should look something like G-XXXXXXXXXX.",
    ),
    "SENTRY_DSN_FRONTEND": (
        "https://577dc95136cd402bb273d00f46c2a017@sentry.serv02.binarydigital.com.au/5/",
        "Enter a Sentry DSN to enable sentry logging of frontend errors.",
    ),
    "SENTRY_DSN_BACKEND": (
        "https://8ba460796a9a40d4ac2584e0e8dca59a@sentry.serv02.binarydigital.com.au/4",
        "Enter a Sentry DSN to enable sentry logging of backend errors.",
    ),
    # Email delivery
    "EMAIL_SERVICE": (
        "postmark",
        "The service that sends the portal's email: Postmark, or an SMTP "
        "server of your own. Only the chosen service's settings are shown.",
        "email_service",
    ),
    "POSTMARK_API_KEY": (
        "PLEASE_CHANGE_ME",
        "The API key used to send email with Postmark.",
    ),
    "SMTP_HOST": (
        "smtp.example.com",
        "SMTP server hostname for sending emails.",
    ),
    "SMTP_PORT": (
        587,
        "SMTP server port (usually 587 for TLS or 465 for SSL).",
    ),
    "SMTP_USERNAME": (
        "",
        "Username for SMTP authentication. Leave blank if the server does not "
        "require authentication.",
    ),
    "SMTP_PASSWORD": (
        "",
        "Password for SMTP authentication.",
        "password",
    ),
    "SMTP_USE_TLS": (
        True,
        "Use TLS (STARTTLS) for the SMTP connection, usually on port 587. "
        "Not used when SSL is enabled.",
    ),
    "SMTP_USE_SSL": (
        False,
        "Use implicit SSL for the SMTP connection, usually on port 465. When "
        "enabled, the TLS setting is not used.",
    ),
    # Induction
    "MOODLE_INDUCTION_ENABLED": (
        True,
        "Whether induction is performed via the Moodle platform or not. This setting overrides the Canvas settings below. If both are enabled, Moodle will be used.",
    ),
    "MOODLE_API_BASE_URL": (
        "PLEASE_CHANGE_ME",
        "The base URL for your Moodle instance without trailing slash (ie https://learn.example.com).",
    ),
    "MOODLE_API_TOKEN": (
        "PLEASE_CHANGE_ME",
        "Moodle API token.",
    ),
    "MOODLE_INDUCTION_COURSE_ID": (
        "",
        "Moodle course id for the induction.",
    ),
    "CANVAS_INDUCTION_ENABLED": (
        False,
        "Whether induction is performed via the Canvas platform or not. This setting is overriden by the Moodle settings above. If both are enabled, Moodle will be used.",
    ),
    "CANVAS_API_TOKEN": (
        "PLEASE_CHANGE_ME",
        "Canvas API token.",
    ),
    "CANVAS_INDUCTION_COURSE_ID": (
        "",
        "Canvas course id for the induction.",
    ),
    "INDUCTION_ENROL_LINK": (
        "",
        "The link that a member can use to enrol into an induction.",
    ),
    "MAX_INDUCTION_DAYS": (
        180,
        "The maximum amount of days since a member was last inducted before they have to complete another induction (0 disables re-induction; first-time induction is still required).",
    ),
    "MIN_INDUCTION_SCORE": (
        99,
        "The minimum score to consider an induction as passed (0-100).",
    ),
    "REQUIRE_ACCESS_CARD": (
        True,
        "If an access card is required to be added to a members profile before signup.",
    ),
    "MEMBER_CAN_ENTER_ACCESS_CARD": (
        True,
        "If true, members can enter their own RFID card during signup. If false, they will be prompted to contact an admin (displayed during signup if REQUIRE_ACCESS_CARD == True).",
    ),
    "RFID_NUMERIC_ONLY": (
        False,
        "Only accept RFID tags made of digits (0-9). Turn this on if your door controllers parse tags as numbers (e.g. 26-bit Wiegand). When on, the member profile editor and signup refuse other tags, and any that don't fit (e.g. existing ones, or ones set in the Django admin or a CSV import) are left out of device tag syncs and logged, instead of breaking the sync. Leave off for readers that use hex IDs.",
    ),
    "RFID_MAX_LENGTH": (
        0,
        "The most characters an RFID tag may have, e.g. 8 for 26-bit Wiegand (with RFID_NUMERIC_ONLY) or 14 for 7-byte MIFARE UIDs in hex. The member profile editor and signup refuse longer tags, and any that get in another way are left out of device tag syncs and logged. 0 means no limit beyond the database's 20 characters.",
    ),
    "FORCE_SIGNUP_COMPLETION": (
        True,
        "Redirect new members to the membership plan screen until they finish signing up. "
        "Members who have completed every signup step and are only waiting on their first "
        "invoice payment keep full access to the portal, as do locked accounts and staff. "
        "Has no effect unless ENABLE_STRIPE_MEMBERSHIP_PAYMENTS is on, since the membership "
        "plan screen is what members are redirected to.",
    ),
    "ENABLE_REGISTRATION": (
        True,
        "Allow new user registration. When false, the Register endpoint returns 503 and the registration page shows REGISTRATION_DISABLED_MESSAGE.",
    ),
    "REGISTRATION_DISABLED_MESSAGE": (
        "",
        "Message shown on the registration page (and as a popup from the login page) when ENABLE_REGISTRATION is false.",
    ),
    "PROFILE_FIELD_EMAIL": (
        REQUIRED,
        "How members' email addresses are handled. The email is the login, so it "
        "is always required." + _IDENTITY_FIELD_MODES_HELP,
        "profile_identity_field_mode",
    ),
    "PROFILE_FIELD_NAME": (
        REQUIRED,
        "How members' first and last names are handled. Names are always "
        "required." + _IDENTITY_FIELD_MODES_HELP,
        "profile_identity_field_mode",
    ),
    "PROFILE_FIELD_PHONE": (
        REQUIRED,
        "How members' phone numbers are handled. No SMS is sent while this is "
        "hidden." + _FIELD_MODES_HELP,
        "profile_field_mode",
    ),
    "PROFILE_FIELD_SCREEN_NAME": (
        REQUIRED,
        "How members' screen names (nicknames) are handled. Where there is no "
        "screen name to show, the first and last name are used instead, for "
        "example as the username in Discourse and other services members sign "
        "in to through the portal." + _FIELD_MODES_HELP,
        "profile_field_mode",
    ),
    "PROFILE_FIELD_VEHICLE_PLATE": (
        HIDDEN,
        "How members' vehicle registration plates are handled." + _FIELD_MODES_HELP,
        "profile_field_mode",
    ),
    "PROFILE_FIELD_ADDRESS": (
        HIDDEN,
        "How members' postal addresses are handled. An address has a street, an "
        "optional second line, a postal code, a city and a country."
        + _FIELD_MODES_HELP,
        "profile_field_mode",
    ),
    "PROFILE_DEFAULT_PHONE_REGION": (
        "AU",
        "Default region (ISO-3166 alpha-2 code, e.g. AU or SE) used to interpret phone numbers entered without an international +country-code prefix. Numbers are stored in E.164 format.",
    ),
    "SIGNUP_REQUIRE_PRIVACY_CONSENT": (
        False,
        "Display a checkbox on the signup page requiring the user to consent to the storage of their personal data before registering.",
    ),
    "SIGNUP_PRIVACY_POLICY_URL": (
        "",
        "Optional URL to a privacy policy document. If set, the privacy consent checkbox will link to it. Ignored when SIGNUP_PRIVACY_POLICY_TEXT is also set.",
    ),
    "SIGNUP_PRIVACY_POLICY_TEXT": (
        "",
        "Optional privacy policy text shown to the user in a popup on the signup page. Takes precedence over SIGNUP_PRIVACY_POLICY_URL if both are set. Leave empty to use the URL (or no link at all).",
    ),
    "ENABLE_MEMBERSHIP_APPLICATION_USER_EMAIL": (
        True,
        "Send the 'your membership application has been submitted' email to the user when they finish signup. Note: the admin notification about the new applicant is sent regardless. Disable this if you don't want to promise the unenforced 7-day review window described in that email.",
    ),
    "ENABLE_PROXY_VOTING": (False, "Enables the proxy voting management feature."),
    "ENABLE_WEBCAMS": (
        False,
        "Enables a webcams page in the portal. Configure with the WEBCAM_PAGE_URLS setting.",
    ),
    "ENABLE_PORTAL_SITE_SIGN_IN": (
        False,
        "Enable if you want to allow members to sign into site via the portal.",
    ),
    "ENABLE_PORTAL_MEMBERS_ON_SITE": (
        False,
        "Enable if you want to see the members signed into site on the portal dashboard.",
    ),
    "MAILCHIMP_API_KEY": ("", "Enable Mailchimp sync by specifying an API key."),
    "MAILCHIMP_SERVER": ("", "Required if enabling the Mailchimp integration."),
    "MAILCHIMP_LIST_ID": ("", "Required if enabling the Mailchimp integration."),
    "MAILCHIMP_TAG": ("Member", "Add this tag to all members synced to mailchimp."),
    "TWILIO_ACCOUNT_SID": (
        "",
        "The account SID (not api key SID) to use for the twilio integration.",
    ),
    "TWILIO_AUTH_TOKEN": (
        "",
        "The auth token (not an api token) to use for the twilio integration.",
    ),
    "ENABLE_SLACK_INTEGRATION": (
        False,
        "Enable posting a notification to the slack channel on a card swipe.",
    ),
    "SLACK_DOOR_WEBHOOK": (
        "https://hooks.slack.com/services/T00000000/B00000000/<token>",
        "Slack URL to send webhook notifications to.",
    ),
    "SLACK_INTERLOCK_WEBHOOK": (
        "https://hooks.slack.com/services/T00000000/B00000000/<token>",
        "Slack URL to send webhook notifications to.",
    ),
    "SLACK_MEMBERBUCKS_PURCHASE_WEBHOOK": (
        "https://hooks.slack.com/services/T00000000/B00000000/<token>",
        "Slack URL to send webhook notifications to for vending/memberbucks purchases.",
    ),
    "SLACK_REPORT_ISSUE_WEBHOOK": (
        "https://hooks.slack.com/services/T00000000/B00000000/<token>",
        "Slack URL to send webhook notifications to when reporting issues.",
    ),
    "SMS_ENABLE": (
        False,
        "If SMS functionality should be enabled (please configure below).",
    ),
    "SMS_DEFAULT_COUNTRY_CODE": (
        "+61",
        "The country code to prepend to phone numbers that don't have one.",
    ),
    "SMS_SENDER_ID": (
        "",
        "The sender ID (either a phone number or alpha numeric sender ID you can send from).",
    ),
    "SMS_FOOTER": (
        "From Example Makerspace.",
        "An optional footer to append to all SMS messages (such as 'from xyz org.'",
    ),
    "SMS_MESSAGES": (
        '{"inactive_swipe": "Hi! Your swipe was just declined due to inactive membership. Please contact us if you need assistance.",             "deactivated_access": "Hi! Your site access was just turned off. Please check your email and contact us if you need assistance.",             "activated_access": "Hi! Your site access was just turned on. Please make sure you stay up to date with our policies and rules by visiting our website.",             "locked_out_swipe": "Hi! Your swipe was just declined due to a temporary maintenance lockout. Please contact us if you need assistance."}',
        "The SMS messages to send when a user attempts to swipe with an inactive card.",
    ),
    "METRICS_INTERVAL": (
        3600,
        "The interval in seconds to calculate and store application level metrics data like member count and door swipes.",
    ),
    "ENABLE_STATS_PAGE": (
        True,
        "Enable the stats page that shows member counts and other metrics.",
    ),
    "STATS_MAX_DAYS": (
        365,
        "The maximum number of days to show on the stats page.",
    ),
    "METRICS_API_KEY": (
        "",
        "API key (Api-Key <key>) used by the Celery metrics task to push Prometheus values back to the web server. Create one in Django admin under 'API Keys' and paste the raw key here.",
    ),
    "ENABLE_LAST_SEEN_PAGE": (
        True,
        "Enable the Last Seen page that shows member last seen data.",
    ),
    "ENABLE_RECENT_SWIPES_PAGE": (
        True,
        "Enable the Recent Swipes page for regular members. Admins can always see it.",
    ),
}

CONSTANCE_CONFIG_FIELDSETS = OrderedDict(
    [
        (
            "General",
            (
                "SITE_NAME",
                "SITE_OWNER",
                "SITE_LOCALE_CURRENCY",
                "GOOGLE_ANALYTICS_MEASUREMENT_ID",
                "SITE_BANNER",
                "METRICS_INTERVAL",
            ),
        ),
        (
            "Features",
            (
                "ENABLE_REGISTRATION",
                "REGISTRATION_DISABLED_MESSAGE",
                "ENABLE_WEBCAMS",
                "ENABLE_PROXY_VOTING",
                "ENABLE_MEMBERSHIP_STATUS_CARD",
                "ENABLE_REPORT_ISSUE",
                "ENABLE_STRIPE",
                "ENABLE_STRIPE_MEMBERSHIP_PAYMENTS",
                "ENABLE_NEW_SUBSCRIPTIONS",
                "ENABLE_MEMBERBUCKS",
                "ENABLE_DISCOURSE_SSO_PROTOCOL",
                "ENABLE_DISCORD_INTEGRATION",
                "ENABLE_SLACK_INTEGRATION",
                "ENABLE_SPACE_DIRECTORY",
                "ENABLE_THEME_SWIPE",
                "ENABLE_PORTAL_SITE_SIGN_IN",
                "ENABLE_PORTAL_MEMBERS_ON_SITE",
                "ENABLE_DOOR_BUMP_API",
                "ENABLE_LAST_SEEN_PAGE",
                "ENABLE_RECENT_SWIPES_PAGE",
            ),
        ),
        (
            "CAPTCHA (BOT PROTECTION)",
            (
                "ENABLE_CAPTCHA",
                "CAPTCHA_SITE_KEY",
                "CAPTCHA_SECRET_KEY",
                "CAPTCHA_ALLOWED_HOSTNAMES",
            ),
        ),
        ("Stats Settings", ("ENABLE_STATS_PAGE", "STATS_MAX_DAYS", "METRICS_API_KEY")),
        (
            "Sentry Error Reporting",
            (
                "SENTRY_DSN_FRONTEND",
                "SENTRY_DSN_BACKEND",
            ),
        ),
        (
            "Signup",
            (
                "INDUCTION_ENROL_LINK",
                "MAX_INDUCTION_DAYS",
                "MIN_INDUCTION_SCORE",
                "REQUIRE_ACCESS_CARD",
                "MEMBER_CAN_ENTER_ACCESS_CARD",
                "RFID_NUMERIC_ONLY",
                "RFID_MAX_LENGTH",
                "SIGNUP_REQUIRE_PRIVACY_CONSENT",
                "SIGNUP_PRIVACY_POLICY_URL",
                "SIGNUP_PRIVACY_POLICY_TEXT",
                "TERMS_ACCEPTANCE_CARDS",
                "ENABLE_MEMBERSHIP_APPLICATION_USER_EMAIL",
                "FORCE_SIGNUP_COMPLETION",
            ),
        ),
        (
            "Member Profile",
            (
                "PROFILE_FIELD_EMAIL",
                "PROFILE_FIELD_NAME",
                "PROFILE_FIELD_PHONE",
                "PROFILE_FIELD_SCREEN_NAME",
                "PROFILE_FIELD_VEHICLE_PLATE",
                "PROFILE_FIELD_ADDRESS",
                "PROFILE_DEFAULT_PHONE_REGION",
            ),
        ),
        (
            "Moodle (LMS) Integration",
            (
                "MOODLE_INDUCTION_ENABLED",
                "MOODLE_API_TOKEN",
                "MOODLE_API_BASE_URL",
                "MOODLE_INDUCTION_COURSE_ID",
            ),
        ),
        (
            "Canvas (LMS) Integration",
            (
                "CANVAS_INDUCTION_ENABLED",
                "CANVAS_API_TOKEN",
                "CANVAS_INDUCTION_COURSE_ID",
            ),
        ),
        (
            "Email Delivery",
            (
                "EMAIL_SERVICE",
                "POSTMARK_API_KEY",
                "SMTP_HOST",
                "SMTP_PORT",
                "SMTP_USERNAME",
                "SMTP_PASSWORD",
                "SMTP_USE_TLS",
                "SMTP_USE_SSL",
            ),
        ),
        (
            "Twilio (SMS) Integration",
            (
                "SMS_ENABLE",
                "TWILIO_ACCOUNT_SID",
                "TWILIO_AUTH_TOKEN",
                "TWILIO_AUTH_TOKEN",
                "SMS_DEFAULT_COUNTRY_CODE",
                "SMS_SENDER_ID",
                "SMS_MESSAGES",
                "SMS_FOOTER",
            ),
        ),
        (
            "Stripe (PAYMENT GATEWAY) Integration",
            (
                "STRIPE_PUBLISHABLE_KEY",
                "STRIPE_SECRET_KEY",
                "STRIPE_WEBHOOK_SECRET",
                "STRIPE_MEMBERBUCKS_TOPUP_OPTIONS",
                "MEMBERBUCKS_CURRENCY",
                "ENABLE_INVOICE_BILLING",
                "INVOICE_DAYS_UNTIL_DUE",
                "INVOICE_BILLING_NOTE",
                "BILLING_AUDIT_ENABLED",
                "BILLING_AUDIT_MAX_RPS",
            ),
        ),
        (
            "Report Issue Services",
            (
                "REPORT_ISSUE_ENABLE_EMAIL",
                "REPORT_ISSUE_ENABLE_DISCORD",
                "REPORT_ISSUE_ENABLE_VIKUNJA",
                "REPORT_ISSUE_ENABLE_TRELLO",
            ),
        ),
        (
            "Vikunja Integration",
            (
                "VIKUNJA_TEAMS",
                "VIKUNJA_API_URL",
                "VIKUNJA_API_TOKEN",
                "VIKUNJA_DEFAULT_PROJECT_ID",
                "VIKUNJA_DEFAULT_LABEL_ID",
            ),
        ),
        (
            "Trello Integration",
            (
                "TRELLO_API_KEY",
                "TRELLO_API_TOKEN",
                "TRELLO_ID_LIST",
            ),
        ),
        (
            "Mailchimp (EMAIL MARKETING)",
            (
                "MAILCHIMP_API_KEY",
                "MAILCHIMP_SERVER",
                "MAILCHIMP_LIST_ID",
                "MAILCHIMP_TAG",
            ),
        ),
        ("Theme Swipe Integration", ("THEME_SWIPE_URL",)),
        (
            "Contact Information",
            (
                "EMAIL_SYSADMIN",
                "EMAIL_ADMIN",
                "EMAIL_DEFAULT_FROM",
                "EMAIL_LANGUAGE",
                "SITE_MAIL_ADDRESS",
            ),
        ),
        (
            "Discourse SSO Protocol",
            ("DISCOURSE_SSO_PROTOCOL_SECRET_KEY",),
        ),
        ("URLs", ("SITE_URL", "MAIN_SITE_URL", "POST_INDUCTION_URL")),
        ("Memberbucks", ("MEMBERBUCKS_MAX_TOPUP",)),
        (
            "Images",
            ("SITE_LOGO", "SITE_FAVICON", "STATS_CARD_IMAGE", "MENU_BACKGROUND"),
        ),
        ("Theme", ("THEME_PRIMARY", "THEME_TOOLBAR", "THEME_ACCENT")),
        (
            "Group Localisation",
            (
                "MEMBERBUCKS_NAME",
                "WEBCAM_PAGE_URLS",
                "WELCOME_EMAIL_CARDS",
            ),
        ),
        (
            "Space Directory",
            (
                "SPACE_DIRECTORY_OPEN",
                "SPACE_DIRECTORY_MESSAGE",
                "SPACE_DIRECTORY_ICON_OPEN",
                "SPACE_DIRECTORY_ICON_CLOSED",
                "SPACE_DIRECTORY_LOCATION_ADDRESS",
                "SPACE_DIRECTORY_LOCATION_LAT",
                "SPACE_DIRECTORY_LOCATION_LON",
                "SPACE_DIRECTORY_FED_SPACENET",
                "SPACE_DIRECTORY_FED_SPACESAML",
                "SPACE_DIRECTORY_CAMS",
                "SPACE_DIRECTORY_CONTACT_EMAIL",
                "SPACE_DIRECTORY_FED_SPACEPHONE",
                "SPACE_DIRECTORY_CONTACT_TWITTER",
                "SPACE_DIRECTORY_CONTACT_FACEBOOK",
                "SPACE_DIRECTORY_CONTACT_PHONE",
                "SPACE_DIRECTORY_PROJECTS",
            ),
        ),
        (
            "Discord Integration",
            (
                "DISCORD_DOOR_WEBHOOK",
                "DISCORD_INTERLOCK_WEBHOOK",
                "DISCORD_MEMBERBUCKS_PURCHASE_WEBHOOK",
                "DISCORD_REPORT_ISSUE_WEBHOOK",
            ),
        ),
        (
            "Slack Integration",
            (
                "SLACK_DOOR_WEBHOOK",
                "SLACK_INTERLOCK_WEBHOOK",
                "SLACK_MEMBERBUCKS_PURCHASE_WEBHOOK",
                "SLACK_REPORT_ISSUE_WEBHOOK",
            ),
        ),
    ]
)
