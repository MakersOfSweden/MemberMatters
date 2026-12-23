# Post Installation Steps
Once you have completed the [Getting Started](/docs/GETTING_STARTED.md) instructions, you should complete the following steps to setup and customise your instance of MemberMatters.

## Postmark
The first step is to set up a [Postmark](https://www.postmarkapp.com) account to enable the sending of emails.  Postmark has a free trial (100 emails/mth) which should be more than enough for testing, however we recommend upgrading to a paid tier before use in production.

Currently, a valid Postmark API token is required for MemberMatters to function correctly, unless you send email through your own SMTP server instead (see [Email Delivery](#email-delivery)). Emails are sent on various tasks like sign ups, MemberBucks actions etc. You will receive errors if you try to use these functions without a correctly configured Postmark API key.

Initially when Postmark account is created in "test mode" you can only send emails to the same domain as your Member Matters domain. This domain limitation may create problems if your test account emails use a different domain.  You can add the ability to send from a specific domain to an arbitrary domains by adding a domain "sender signature" in the Postmark account.  Errors in Member Matters caused by Postmark misconfiguration can present themselves as "Sorry, we're having trouble performing that action. Please try again later." or other ambiguous messages.  Check the [Django logs](#logs) for more details on the cause of an error.

Aftert creating the [Postmark](https://www.postmarkapp.com) account see the section [Email Delivery](#email-delivery) to set the Postmark "Server API token" in the Member Matters configuration.

## Logs
The default settings for the Django logs are configured in the Docker *container* in the file /usr/src/app/memberportal/membermatters/settings.py (if you installed as suggested by the  [Getting Started](/docs/GETTING_STARTED.md) instructions). The distributed settings.py places the logs in /usr/src/logs/django.log.  If you run into problems these logs are a good first place to look.

Logs are also available via the command `docker logs membermatters` from the Docker *host*.

## Set up a reverse proxy
MemberMatters is designed to run behind some form of reverse proxy, or at the minimum, an SSL terminating CDN like Cloudflare (not recommended). You *should not ever* run MemberMatters in production without some form of HTTPS. The recommended way is with an nginx reverse proxy as explained below. Unfortunately, reverse proxy configurations are highly dependant on your specific environment, so only general guidance can be given. Please consult your favourite search engine if you have any trouble and only open a GitHub issue if you think you've found a bug or way to improve this documentation.

### Setting up an nginx reverse proxy on Ubuntu
Note that the any updated DNS records for your server will need to have propagated prior to certificate being issued. 
From your Docker *host* command line do the following:
1. You should first install nginx. On Ubuntu, you can install nginx with `sudo apt install nginx`.
2. Configure your nginx instance to proxy traffic through to the MemberMatters docker container on port `8000`.
3. A sample configuration file is included below, but you should configure this to your needs. You should create this file at `/etc/nginx/sites-available/portal.example.com`, where `portal.example.com` is the name of our domain.
```
server {
  server_name example.com;

	location / {
		proxy_set_header Host              $host;
		proxy_set_header X-Real-IP         $remote_addr;
		proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
		proxy_set_header X-Forwarded-Proto $scheme;
		proxy_set_header X-Forwarded-Host  $host;
		proxy_set_header X-Forwarded-Port  $server_port;
        	proxy_set_header Upgrade           $http_upgrade;
        	proxy_set_header Connection        "upgrade";
        
		proxy_redirect off;
		proxy_pass http://localhost:8000;
	}
	listen 80 default_server;
  listen [::]:80 default_server;
}
```
4. Disable the default configuration: `sudo rm /etc/nginx/sites-enabled/default`.
5. Enable your new configuration file by running this command `sudo ln -s /etc/nginx/sites-available/portal.example.com /etc/nginx/sites-enabled/`.
6. Check the configuration that you added is valid by running this command, there should be no errors: `sudo nginx -t`.
7. Restart nginx to apply your new changes with `sudo systemctl restart nginx`.
8. Configure your firewall to allow Nginx.  For servers running UFW - Uncomplicated Firewall, the following command will work after Nginx is installed: `sudo ufw allow "Nginx Full"`
9. Note that this process does not include a configuration for HTTPS. We recommend that you use the Let's Encrypt Certbot tool as it will automatically modify your configuration to enable HTTPS and manage certificates for you. [Click here](https://certbot.eff.org/instructions) Select "Nginx" and your OS and then follow the instructions to install certbot on your system. Once installed, run certbot as per that link and follow the prompts to enable HTTPS for your system.
10. Check that you can access your instance of MemberMatters via HTTPS at the URL that you configured.
11. Set `MM_NUM_PROXIES=2` in your `env.list` and restart the container. The proxy you just configured sits in front of the container's own nginx, so there are now two hops adding an `X-Forwarded-For` entry, and MemberMatters needs the count to identify the real client when rate limiting signup, login and password reset. Add one more for each additional layer, such as Cloudflare. See [Getting Started](GETTING_STARTED.md) for what goes wrong if this is unset or wrong.

## Customisation
The primary way to customise MemberMatters is via the database settings. Once your instance is up and running,
navigate to `https://<instance_url>/admin` and login with an admin account. Then click on "Config" under "Constance".
On this page you'll see a variety of settings. You should customise these settings with your own details.

A summary of the settings is available below. Most settings have a more detailed description and an example of the format required on the settings page itself.

> NOTE: You *must* configure the POSTMARK_API_KEY setting, or choose SMTP and configure its settings, or else you will have problems processing new signups.

### Locale / Language Configuration
MemberMatters has out of the box support for different locales (a combination of language and number/currency/date 
formatting). Currently, only the following locales are supported. If you want to add or improve support for a new locale
then please file an issue, we'd love to help make it available in your language.

MemberMatters will automatically change the language since it auto-detects the locale setting the user's browser is set to, and use that translation if available.
However, as noted below, currencies will use a hardcoded value set by a configuration option.

> NOTE: the `SITE_LOCALE_CURRENCY` option is what determines how the currency is displayed. This is "hardcoded" as a 
> config option to prevent a currency/billing amount being displayed incorrectly. If your locale isn't directly 
> supported, please open an issue or check below as your currency may already be supported under a different locale.o

> NOTE: If you want to set the *server* timezone and language, export `MM_TIME_ZONE=<your area>/<your country>` and 
> `MM_LANGAUGE_CODE=<your-language-code>` before launching the server component.  If you do not set these variables,
> the server logs will default to `Australia/Brisbane` as the timezone and `en-au` as the default language.
 
#### Locale Options
* `en-AU` - full translation available, currency format `$12.50`.
* `en-NZ` - no translation available (fall back to `en-AU`), currency format `$12.50`.
* `en-US` - no translation available (fall back to `en-AU`), currency format `$12.50`.
* `en-GB` - no translation available (fall back to `en-AU`), currency format `£12.50`.
* `en-IE` - no translation available (fall back to `en-AU`), currency format `€12.50`.
* `sv-SE` - full translation available, currency format `kr 12.50`.

### General
  * "SITE_NAME" - Name of the website.
  * "SITE_OWNER" - Name of the organisation running this website.
  * "GOOGLE_ANALYTICS_MEASUREMENT_ID" - Enter your measurement ID to enable Google analytics. Only the new GA4 measurement IDs are supported. It should look something like G-XXXXXXXXXX.

### Signup
  * "ENABLE_REGISTRATION" - master kill-switch for new account creation. When `False`, `POST /api/register/` returns 503 and the registration page shows the disabled message instead of the form. Existing accounts and the login flow are unaffected. Defaults to `True`.
  * "REGISTRATION_DISABLED_MESSAGE" - message shown to members on the registration page (and as a popup if they click "Register Here" on the login page) when `ENABLE_REGISTRATION` is `False`. Use this for an "at capacity" / "scheduled outage" / "membership is invite-only" message without needing a deploy.
  * "INDUCTION_ENROL_LINK" - URL to enrol in the Canvas LMS induction course.
  * "INDUCTION_COURSE_ID" - ID of the Canvas LMS induction course (usually found in the course URL on the settings page).
  * "MAX_INDUCTION_DAYS" -  Maximum number of days since they were inducted before they require another induction. Set 
    to `0` to disable induction requirement.
  * "MIN_INDUCTION_SCORE" - The minimum score considered a "pass" for the induction course.
  * "REQUIRE_ACCESS_CARD" - Require the member to have an RFID access card assigned before completing signup. Set to
    `False` to skip the access card step entirely.
  * "MEMBER_CAN_ENTER_ACCESS_CARD" - Allow members to enter their own RFID card number during signup. Set to `False`
    to require an admin to assign the card (members will see a "Contact Us" button instead). Only applies if
    "REQUIRE_ACCESS_CARD" is `True`.
  * "RFID_NUMERIC_ONLY" - When `True`, RFID tags may only contain the digits 0-9. Turn this on if your door
    controllers read tags as numbers (e.g. 26-bit Wiegand); leave it `False` for readers that report hex IDs. The
    admin member profile editor and the signup access card step refuse other tags. Tags that got in another way
    (set before the setting was turned on, or through the Django admin or a CSV import) are left out of the tag
    lists sent to doors and interlocks, with a warning in the log that names the profile ids.
  * "RFID_MAX_LENGTH" - The most characters an RFID tag may have, e.g. `8` for 26-bit Wiegand (together with
    `RFID_NUMERIC_ONLY`) or `14` for 7-byte MIFARE UIDs in hex. Longer tags are refused and left out of syncs in
    the same way. `0` (the default) means no limit beyond the database's 20 characters.
  * "PROFILE_FIELD_VEHICLE_PLATE" (under "Member Profile") - Whether the portal collects members' vehicle registration
    plate, and who can change it. The other "PROFILE_FIELD_*" settings do the same for email, name, phone and screen
    name.
  * "SIGNUP_REQUIRE_PRIVACY_CONSENT" - When `True`, the signup page shows a checkbox that the user must tick before
    registering, confirming that they consent to their personal data being stored. Useful for GDPR / privacy-law
    compliance.
  * "SIGNUP_PRIVACY_POLICY_URL" - Optional URL to an external privacy policy document. If set (and
    `SIGNUP_PRIVACY_POLICY_TEXT` is empty), the consent checkbox label includes a link that opens the policy in a
    new tab. Leave empty for no link.
  * "SIGNUP_PRIVACY_POLICY_TEXT" - Optional privacy policy text shown inline in a popup on the signup page. If set,
    this takes precedence over `SIGNUP_PRIVACY_POLICY_URL` — the consent checkbox label shows a link that opens a
    dialog displaying this text (line breaks are preserved). Use this if you'd rather keep the policy in
    MemberMatters than link out to a separate document.

### CAPTCHA (Bot Protection)
Adds a [Cloudflare Turnstile](https://www.cloudflare.com/products/turnstile/) challenge to signup, login and
"forgot password" requests. Rate limiting alone only stops a crude script, because it counts per address and a
distributed bot stays under the cap. Turnstile is free; create a widget in the Cloudflare dashboard under "Turnstile"
to get your keys.

  * "ENABLE_CAPTCHA" - turn the challenge on. Nothing happens until this is `True` **and** both keys below are set, so
    an install with no keys behaves exactly as before. Defaults to `False`.
  * "CAPTCHA_SITE_KEY" - the public site key, sent to the browser.
  * "CAPTCHA_SECRET_KEY" - the private secret key, used only for server-side verification. Treat it like a password.
  * "CAPTCHA_ALLOWED_HOSTNAMES" - optional comma-separated list of hostnames a challenge may be solved on, e.g.
    `portal.example.org`. Your site key is public, so without this someone can embed it on their own page and farm
    valid tokens.

Add every hostname your portal answers on to the widget's domain list in the Cloudflare dashboard, or the challenge
won't load for your members.

Some things to know before you turn this on:

  * **Kiosks should be signed in with an RFID card.** Kiosk card readers are unaffected, but the password form on a
    kiosk built as a desktop app can't run the challenge at all.
  * **If Cloudflare is unreachable, signup, login and password resets stop working** — a challenge that can't be
    verified is treated as failed. Members who are already signed in stay signed in, and the Django admin login at
    `/admin` is never challenged, so you can always get in and switch "ENABLE_CAPTCHA" back off. Failures are recorded
    in the log as "captcha" entries.
  * **Anything that isn't a browser breaks**, including monitoring checks and scripts that post to `/api/register/`,
    `/api/login/`, `/api/token/obtain/` or `/api/password/reset/`.

### Canvas Integration
  * "CANVAS_API_TOKEN" - the API token for the Canvas LMS integration.

### Email Delivery
MemberMatters sends email through [Postmark](#postmark) by default, or through any SMTP server, such as your email provider's. The settings page shows only the settings of the service you choose.
* "EMAIL_SERVICE" - "Postmark" (the default) or "SMTP".
* "POSTMARK_API_KEY" - the "Server API token" from your [Postmark](#postmark) account. NOTE: required for basic MemberMatters functionality when sending through Postmark.
* "SMTP_HOST" and "SMTP_PORT" - the SMTP server and port, usually 587 with TLS or 465 with SSL. With no server set, email is not sent, as with no Postmark key.
* "SMTP_USERNAME" and "SMTP_PASSWORD" - the login for the SMTP server. Leave the user blank if the server needs no login.
* "SMTP_USE_TLS" - use TLS (STARTTLS), usually on port 587.
* "SMTP_USE_SSL" - use implicit SSL, usually on port 465. When it is on, "SMTP_USE_TLS" is not used.

Email is sent while the member's request waits, so if the email service stops answering, that request waits and then fails: each step of talking to Postmark or the SMTP server, such as connecting or sending, gives up after 30 seconds. The error is in the [Django logs](#logs), and in the member's event log when the email was to a member.

### Twilio (SMS) Integration
* `SMS_ENABLE` - Enables sending of SMS messages on some events. See below for a current list of events.
* `TWILIO_ACCOUNT_SID` - The **account SID** (_not api key SID_) to use for the twilio integration.
* `TWILIO_AUTH_TOKEN` - The **auth token** (_not an api token_) to use for the twilio integration.
* `SMS_DEFAULT_COUNTRY_CODE` - If the user's number does not start with a `+`, this default country code will be 
  prepended to it. This allows support for international numbers, while allowing local users to skip specifying one. 
* `SMS_SENDER_ID` - The sender ID (either a phone number or alpha numeric sender ID). Some countries
  support an "alpha numeric" send ID such as a business name. See [this page](https://support.twilio.com/hc/en-us/articles/223133967-Change-the-From-number-or-Sender-ID-for-Sending-SMS-Messages) for more info.
* `SMS_MESSAGES` - The SMS templates / messages to use.
* `SMS_FOOTER` - An optional footer to append to all SMS messages (such as 'from xyz org.'). Please make sure your
  organisation is identifiable and check the laws around this in your jurisdiction!

#### List of SMS events currently supported
You cannot currently enable specific events, you either get "all or nothing".
* Swipe Access Enabled
* Swipe Access Disabled
* Swipe Attempt (e.g. swiped at a door) Denied

### Contact Information
  * "EMAIL_SYSADMIN" - email address used for sysadmin related notifications.
  * "EMAIL_ADMIN" - email address used for general notifcations.
  * "EMAIL_DEFAULT_FROM" - default "from" address that emails from MM will be sent as. NOTE: must be authenticated / approved in Postmark to use, or accepted as a sender by your SMTP server.
  * "SITE_MAIL_ADDRESS" - the physical address of the organisation for inclusion in the email footer to comply with anti spam requirements.

### Discourse SSO Protocol
  * "ENABLE_DISCOURSE_SSO_PROTOCOL" - enable the SSO Discoure protocol.
  * "DISCOURSE_SSO_PROTOCOL_SECRET_KEY" - secret key for the SSO Discourse protocol.

### URLs
  * "SITE_URL" - publicly accessible URL this instance of MM is available on.
  * "MAIN_SITE_URL" - the main website of the organisation.
  * "POST_INDUCTION_URL" - where to send members after they've completed the online induction (typically used to book appointment to collect swipe card).

### Memberbucks
  * "MEMBERBUCKS_MAX_TOPUP" - a hard limit on the maxmimum amount a member can add in one go to their MemberBucks account.
  * "MEMBERBUCKS_CURRENCY" - the currency to use when processing MemberBucks top ups.

### Images
  * "SITE_LOGO" - a link to a logo for use around the site.
  * "SITE_FAVICON" - a link to a square favicon style logo for use around the site.
  * "STATS_CARD_IMAGE" - a link to an image used as the background on the dashboard's statistics card.

### Group Localisation
  * "MEMBERBUCKS_NAME" - [Deprecated]
  * "GROUP_NAME" - [Deprecated]
  * "ADMIN_NAME" - [Deprecated]
  * "WEBCAM_PAGE_URLS" - a JSON array of URLs to be used as the source for each webcam on the webcams page.
    * You should use an array of arrays like to specify the webcam snapshot title & locations like so: 
  ```
    [
    ["Main Room", "https://example.com/mainroom.jpg"],
    ["Digital Fabrication", "https://example.com/digifab.jpg"],
    ]
```
  * "WELCOME_EMAIL_CARDS" - a JSON array of cards to be used in the welcome email (see below for more info).

### "Stripe Integration"
  * "STRIPE_PUBLISHABLE_KEY" - the publishable Stripe key.
  * "STRIPE_SECRET_KEY" - the secret Stripe key. You should create a restricted key - see info below on what permissions you need.
  * "STRIPE_WEBHOOK_SECRET" - the webhook secret to authenticate webhook requests are really from Stripe. Point the Stripe webhook endpoint at `/api/billing/stripe-webhook/` and select these events: `invoice.paid`, `invoice.payment_failed`, `customer.subscription.updated` and `customer.subscription.deleted`. The endpoint must use a supported API version, see [Webhook endpoint API version](#webhook-endpoint-api-version). Every endpoint has its own secret, so change this when you replace the endpoint. With the wrong secret, MemberMatters rejects every event, and the deliveries show as failed in the Stripe dashboard.
  * "ENABLE_STRIPE_MEMBERSHIP_PAYMENTS" - enable the "Membership Plan" menu page on the front end so members can sign up with the Stripe billing integration. NOTE: make sure you configure these first from the "Admin Tools" > "Membership Plans" page.
  * "ENABLE_NEW_SUBSCRIPTIONS" - allow members without an existing subscription to start a new one. When `False`, `POST /api/billing/signup/<plan>/` returns 503 and the membership-plan page shows a "new subscriptions closed" banner. **Renewals (Stripe `invoice.paid` webhook), pending invoices being paid, and `PaymentPlanResume` for cancelling members are NOT affected** — existing members keep working normally. Use this for capacity freezes / scheduled outages without breaking renewals. Defaults to `True`.
  * "STRIPE_MEMBERBUCKS_TOPUP_OPTIONS" - the options a member can see when on the MemberBucks top up page (in cents).
  * "ENABLE_INVOICE_BILLING" - enable the "Pay by Invoice" option during membership signup so members can receive a Stripe invoice instead of paying by card. See the [Pay by Invoice setup](#pay-by-invoice-setup) section below — there is required Stripe Dashboard configuration, without which members can get stuck in the `pending` state indefinitely.
  * "INVOICE_DAYS_UNTIL_DUE" - number of days before a Stripe invoice for invoice-billed membership becomes due.
  * "INVOICE_BILLING_NOTE" - optional free-text note shown to members when they pick invoice billing (e.g. bank transfer details).
  * "BILLING_AUDIT_ENABLED" - run the nightly check that compares membership subscriptions with Stripe. See [Billing integrity check](#billing-integrity-check). Defaults to `True`.
  * "BILLING_AUDIT_MAX_RPS" - the most Stripe requests per second that check may make. Defaults to `5`.

#### Stripe Restricted Secret Key Permissions
The following permissions are needed for all Member Matters payment features to work correctly.

* Product - Write
* Prices - Write
* Subscriptions - Write
* Customers - Write
* Setup Intents - Write
* PaymentMethods - Write
* Payment Intents - Write
* Invoices - Write (required for "Pay by Invoice" billing)
* Webhook Endpoints - Read (lets the billing integrity check confirm the webhook endpoint)
* Events - Read (lets the billing integrity check find events Stripe couldn't deliver)

Without the last two, the billing integrity check skips those two checks and runs the rest.

#### Webhook endpoint API version

Stripe sends webhook events in the API version set on the webhook endpoint when it was created, and it can't be changed afterwards. MemberMatters only accepts events from Stripe's **clover** and **dahlia** releases, the versions ending in `.clover` (from 2025-09-30) or `.dahlia` (from 2026-03-25). It rejects events in any other version: Stripe shows the delivery as failed, the event is not processed, and MemberMatters logs an error and emails `EMAIL_ADMIN` about it, at most once a day per version.

The endpoint's page in the Stripe dashboard shows its API version. To create an endpoint in a version of your choice, use Stripe's API with a secret key that may create webhook endpoints, such as your account's standard secret key:

```bash
curl https://api.stripe.com/v1/webhook_endpoints \
  -u "sk_live_...:" \
  -d url="https://portal.example.org/api/billing/stripe-webhook/" \
  -d "enabled_events[]=invoice.paid" \
  -d "enabled_events[]=invoice.payment_failed" \
  -d "enabled_events[]=customer.subscription.updated" \
  -d "enabled_events[]=customer.subscription.deleted" \
  -d api_version=2025-09-30.clover
```

Use your own address in `url`. The response includes the endpoint's signing secret (`"secret": "whsec_..."`), which Stripe only shows this once: put it in `STRIPE_WEBHOOK_SECRET`.

MemberMatters sends its own requests to Stripe in API version `STRIPE_API_VERSION`, set in `settings.py`, whatever version the endpoint or your Stripe account uses.

#### Pay by Invoice setup

When `ENABLE_INVOICE_BILLING` is on, members can choose to receive a Stripe invoice by email instead of paying with a card at signup. Their membership is created in a `pending` state and is only activated once the invoice is paid — either by the member (via Stripe's hosted invoice page) or by an admin out-of-band (via the "Pending Invoices" admin screen, which calls Stripe's `paid_out_of_band` flow). The same screen lists each renewal invoice for invoice-billed members who are already active, so a renewal paid by bank transfer or cash is recorded the same way.

Invoice billing relies on these Stripe webhook events:
* `invoice.paid` → MemberMatters activates the member, or records their renewal.
* `customer.subscription.updated` → when an invoice is still unpaid at its due date, Stripe marks the subscription `past_due` and MemberMatters emails the member a reminder. The reminder says that a bank transfer or cash payment may not have been registered yet, and asks the member to make sure they have paid. No Stripe Automation is needed.
* `customer.subscription.deleted` → MemberMatters marks the member `inactive` and clears the subscription.

**Required Stripe Dashboard configuration** (Billing → Settings → Subscriptions and emails → *Manage failed payments*):

After the invoice goes past due, configure Stripe to **cancel the subscription**. Pick a timeframe that matches your space's tolerance (e.g. 60 days). This is what fires `customer.subscription.deleted` and tells MemberMatters to drop the member back to `inactive`. Without this, members who never pay will stay in `pending` state indefinitely — there's no server-side fallback in MemberMatters that deletes the subscription itself.

You do **not** need to configure "Mark invoice as uncollectible" or any other invoice-handling option in Stripe. When MemberMatters receives `customer.subscription.deleted`, it voids any invoices still open against that subscription so nothing lingers in the customer's Stripe portal.

When testing this locally, make sure the `stripe listen` command in the backend README includes `customer.subscription.updated` and `customer.subscription.deleted` (it does by default) so overdue reminders and subscription cancellations are forwarded to your dev server.

#### Billing integrity check

Every night at 03:15 in the site's time zone (`MM_TIME_ZONE`), MemberMatters compares each membership subscription with Stripe and lists every disagreement under Admin Tools → Billing Integrity. It only reports: it never changes a member or anything in Stripe. Fix an issue in Stripe or on the member, and the next run resolves it.

It runs when `ENABLE_STRIPE_MEMBERSHIP_PAYMENTS` and `BILLING_AUDIT_ENABLED` are on and `STRIPE_SECRET_KEY` is set. It looks for:

* subscriptions that ended, were cancelled or changed in Stripe without MemberMatters hearing about it, usually because a webhook was missed;
* live subscriptions in Stripe that no member tracks, which may bill someone twice or for nothing;
* plans whose Stripe price is missing, archived or differs from the plan;
* a webhook endpoint for this site that is missing, disabled or lacks one of the four events listed under `STRIPE_WEBHOOK_SECRET`, and members' billing events Stripe couldn't deliver in the last 7 days. Stripe only says whether an event reached every webhook endpoint on the account, so a failed delivery to another endpoint counts too.

Each issue shows what MemberMatters and Stripe each say, the likely cause and what to do next. A member's issues also show on their Billing tab, with a button to re-check just that member. Only one check runs at a time, so a re-check or "Run now" is refused while another check is running.

**Email.** `EMAIL_ADMIN` gets one email when a run finds critical issues it hasn't reported before, a summary after the very first run, and one email when runs start failing and another when they work again. Every Monday at 08:15 a digest lists the open warnings and critical issues. Acknowledging an issue on the page stops the emails about it. Members are never emailed.

**Stripe requests.** A run lists subscriptions 100 at a time, so it makes about one request per 100 members plus one per plan. Before recording a critical issue it fetches that member's subscription once more, so a change made while it ran isn't reported as one. It makes at most `BILLING_AUDIT_MAX_RPS` requests a second, backs off when Stripe asks it to, and stops at 1,000.

**Without Celery.** The check runs on the Celery worker and beat. If you don't run them, run it daily from cron instead, for example at 03:15:

```bash
15 3 * * * docker exec membermatters python3 manage.py check_stripe_drift
```

Under docker compose, use `docker compose exec mm-webapp` in place of `docker exec membermatters`. `--member <user ID>` checks one member, `--dry-run` prints what it finds without recording or emailing it, and `--no-email` records it without emailing.

**Monitoring.** A task can't report that it didn't run, so the portal's Prometheus metrics include the time of the last complete run. Alert when it's more than 36 hours old:

```
time() - mm_billing_integrity_last_complete_timestamp_seconds > 129600
```

`mm_billing_integrity_open_issues`, labelled by `severity` and `source`, counts the open issues nobody has acknowledged.

### Trello Integration
  * "ENABLE_TRELLO_INTEGRATION" - [Deprecated]
  * "TRELLO_API_KEY" - [Deprecated]
  * "TRELLO_API_TOKEN" - [Deprecated]
  * "TRELLO_ID_LIST" - [Deprecated]

### Space Directory
  * "ENABLE_SPACE_DIRECTORY" - enable a [space directory compliant API](https://spaceapi.io). The various configuration options in this section should be self explanatory, however there is also an [API Endpoint](/docs/SPACEDIRECTORY) to update certain fields.

### Theme Swipe Integration
  * "THEME_SWIPE_URL" - a URL to hit on each door/interlock swipe that can trigger a theme song played over your intercom system, or something else.
  * "ENABLE_THEME_SWIPE" - enable the theme song swipe webhook.

### Stats Settings
  * "ENABLE_STATS_PAGE" - enables the in-portal stats page for non-admins. Admins can always view it.
  * "STATS_MAX_DAYS" - the maximum window (in days) of historical metrics shown on the stats page.
  * "METRICS_API_KEY" - **required for Prometheus scraping**. The Celery `calculate_metrics` task computes
    metric values in a worker process and then POSTs to `/api/update-prom-metrics/` so the values land in the
    web server's Prometheus registry (where `/metrics` is scraped from). That endpoint requires admin or
    API-key authentication, so the task needs a key:
    1. Open Django admin (`/admin`) and log in as a superuser.
    2. Under **API Key Permissions → API Keys**, click **Add API Key**, give it a name like
       `metrics-task`, and save. Copy the raw key shown once on the next page (you cannot retrieve it
       again — it is only displayed at creation time).
    3. In Constance, paste the raw key into `METRICS_API_KEY` and save.

    If `METRICS_API_KEY` is empty, the metrics rows are still written to the database (so the in-portal
    stats page works), but the Celery task will skip the Prometheus push and log a warning.

### Members Settings
  * "ENABLE_LAST_SEEN_PAGE" - shows the last seen listing on members pages when enabled

### Door Bump API
  * "ENABLE_DOOR_BUMP_API" - Enable an API endpoint that 'bumps' (temporarily unlocks) a door for third party integration.
  * "DOOR_BUMP_API_KEY" - The API key used to authenticate requests to the door bump API endpoint. MUST be set or the endpoint is automatically disabled.

To use the door bump API, you can send a `POST` request in the format below:
With Authorization header:
```
Authorization: Bearer <DOOR_BUMP_API_KEY>
...
POST /api/access/doors/DOOR_ID/bump/
```

With Query parameter:
```
POST /api/access/doors/DOOR_ID/bump/?secret=DOOR_BUMP_API_KEY
```

Where `DOOR_ID` is the ID of the door you wish to bump (can be found in the URL of the door's admin page). The request 
must be authenticated with an `Authorization` header set to the value of `DOOR_BUMP_API_KEY` or as a query parameter 
as above (NOT recommended for security).

### Discord Integration
  * "ENABLE_DISCORD_INTEGRATION" - enable the post to Discord channel feature when an interlock or door swipe is recorded.
  * "DISCORD_DOOR_WEBHOOK" - URL for the door webhook.
  * "DISCORD_INTERLOCK_WEBHOOK" - URL for the interlock webhook.
  * "DISCORD_MEMBERBUCKS_PURCHASE_WEBHOOK" - URL for the vending/product purchase webhook.

### Dashboard and Welcome Email Cards

The "Member Resources" cards on the dashboard are managed from "Admin Tools" > "Dashboard Cards". Each card has a
title, an icon, a description and any number of buttons, each opening a website or a page of the portal. Cards can be
reordered, and switched off without deleting them. We recommend 6 cards as a maximum. Icons are
[Material Design Icons](https://pictogrammers.com/library/mdi/) names with an `mdi-` prefix, such as `mdi-calendar`.

The setting called "WELCOME_EMAIL_CARDS" controls the content in the welcome email each user receives when they are
converted to a member. It is configured with a JSON array of cards, and we recommend 4 as a maximum. Each card has a
title, a description (a few formatting tags such as `<p>`, `<b>` and `<a>` are allowed), and a button with a URL. It is
blank by default, which uses the dashboard's Member Resources cards instead, each with a button for its first website
link. Set it to `[]` to send the welcome email without cards.

An example with 2 cards is below:

```json
[
  {
    "title": "Brisbane Makerspace Wiki",
    "description": "Our wiki is like the rule book for BMS. It contains all the information about our tools, processes and other helpful tips.",
    "url": "https://bms.wiki",
    "btn_text": "Read Wiki"
  },
  {
    "title": "Discord Server",
    "description": "Connect with other BMS members to share your skills, knowledge and projects.",
    "url": "https://s.bms.wiki/discord",
    "btn_text": "Join Discord"
  }
]
```
