# Major changes and updates in this fork.

## Billing / Stripe hardening & invoicing

- **Stripe API versions**: requests use API version 2025-09-30.clover
  (`STRIPE_API_VERSION`, stripe-python 14.4), and webhook events are only
  accepted in the clover and dahlia releases (`STRIPE_WEBHOOK_API_MAJORS`).
  Other versions are rejected with a 400, an error in the log and Sentry, and
  an email to the admin. Existing installs must move their webhook endpoint to
  a supported version first (docs/UPGRADING.md). New subscriptions are still
  created in classic billing mode, which clover no longer defaults to.
- New **"Pay by Invoice"** billing method (`ENABLE_INVOICE_BILLING`, due-days,
  notes) plus a **Pending Invoices** admin screen with mark-as-paid.
- Extensive webhook hardening: idempotency, race/lock-contention fixes, scoping
  webhooks to the member's own subscription, unique `stripe_customer_id`.
- `ENABLE_NEW_SUBSCRIPTIONS` kill-switch; payment-plan **descriptions**, "year"
  interval, and interval-casing fixes.
- **Invoice renewals**: renewal payments are recorded and confirmed by email,
  renewal invoices can be marked paid in Pending Invoices, and overdue invoices
  trigger a member reminder (existing installs must add the
  `customer.subscription.updated` webhook event). Untracked-subscription and
  locked-member payments alert an admin; billing emails reworded.

## Billing integrity check

- A nightly check compares every membership subscription with Stripe and
  records each disagreement as an issue: subscriptions ended or changed in
  Stripe without a webhook, live subscriptions no member tracks, plan prices
  that differ from Stripe, and a missing or incomplete webhook endpoint. It
  only reports; it never changes a member or anything in Stripe.
- **Billing Integrity** admin screen with acknowledge, run now and filters; a
  member's issues also show on their Billing tab, with a re-check button.
- `EMAIL_ADMIN` gets new critical issues, a first-run summary, failure and
  recovery notices and a weekly digest. New settings `BILLING_AUDIT_ENABLED`
  and `BILLING_AUDIT_MAX_RPS` (5 requests a second by default). Installs
  without Celery can run `manage.py check_stripe_drift` from cron, and
  Prometheus gauges report staleness and open issues.

## Membership signup & lifecycle rework

- New derived `signupStage` field on `/api/profile/`; frontend screens
  (`MembershipStatusCard`, `MembershipPlan`, dashboard) all collapse onto it.
- Backend consolidated: `Profile.complete_signup()` / `complete_cancel()` replace
  the old `MakeMember` path.
- New **Terms & Conditions** step and **privacy-policy consent** checkbox in signup
  (`SIGNUP_REQUIRE_PRIVACY_CONSENT`, `TERMS_ACCEPTANCE_CARDS`, `terms_accepted_at`).
- `FORCE_SIGNUP_COMPLETION` redirects unfinished members; new admin **Signup
  Progress** and **Signup Preview** screens.
- Admin **Members** and **Signup Progress** are now two tabs of one page, with a
  shared search, a list/card view toggle (remembered per device), CSV and
  email-list export on both, and per-step filters on Signup Progress (e.g. copy
  the emails of everyone who has paid but not been inducted).

## Admin ManageMember overhaul

- The monolithic `ManageMember.vue` (~1,700 lines) split into per-tab components:
  **Access / Billing / Logs / Profile** tabs.
- "Three orthogonal buttons" model for member state; standalone **state-lock**
  control (`state_locked`), **Toggle Access** (`admin_disabled_access`), **Cancel
  Membership** endpoint, and an "ensure Stripe customer" tool.
- `state_locked` now freezes state outright, admin overrides included, until
  an explicit unlock. Any non-active member can be locked, including a pending
  invoice signup. "Make Member" is disabled while a member is locked.

## Configuration moves from constance to Admin Tools

- Settings edited as raw values under Constance → Config in the Django admin
  are moving to their own editors in **Admin Tools**. Dashboard Cards is the
  first; more will follow.
- **Dashboard Cards**: the Member Resources cards on the dashboard move from
  the hand-written `HOME_PAGE_CARDS` JSON setting to a `DashboardCard` model,
  edited under Admin Tools → Dashboard Cards: on/off switch, reordering, a
  rich-text description, buttons to a website or a portal page, and a live
  preview. Existing cards are imported on upgrade.
- Card icons must be Material Design Icons names, descriptions keep only the
  HTML tags the API allows, and links may be paths on the portal itself. A
  button is hidden when it leads to a switched-off feature, to Logout, or to a
  page the member's state can't open.
- The welcome email now includes the enabled dashboard cards unless
  `WELCOME_EMAIL_CARDS` is set; its default changed from `[]` to blank.

## Email translations

- Every email is sent in an explicit language. Member emails follow the new
  `EMAIL_LANGUAGE` setting (`en-AU`, the default, or `sv-SE`); admin,
  memberbucks purchase and meeting proxy emails stay English, and
  `MM_LANGUAGE_CODE` doesn't affect emails.
- The email templates and the account, membership, signup payment and billing
  emails (invoice paid, payment failed, overdue reminder, cancellation and
  resume, card added) are translated into Swedish with Django's gettext
  catalogs. Overdue reminders keep the amount and show it localised, and email
  messages are escaped exactly once.
- The Docker image compiles the catalogs, and CI fails when a changed English
  text has no reviewed Swedish translation, so members get English rather than
  outdated Swedish.

## CAPTCHA (Cloudflare Turnstile)

- Register, login, `/api/token/obtain/` and password-reset requests are gated
  behind Turnstile (`ENABLE_CAPTCHA`, `CAPTCHA_SITE_KEY`, `CAPTCHA_SECRET_KEY`,
  `CAPTCHA_ALLOWED_HOSTNAMES`). No-op when off or unconfigured; fails closed
  when on. The SSO login path is gated too.
- New `services/captcha.py` verify helper with a short timeout and optional
  hostname binding; reusable `CaptchaWidget.vue` with retry on script-load
  failure.
- Login and token endpoints are now throttled (`MM_THROTTLE_LOGIN`,
  `MM_THROTTLE_TOKEN_OBTAIN`) and members see a rate-limit message. Operator
  docs cover setup and setting `MM_NUM_PROXIES` correctly.

## Django 5.2 LTS upgrade

- **Django 3.2 → 5.2 LTS**, by way of 4.2, with the libraries that follow it:
  Django REST framework 3.18, Channels 4 with daphne 4.2 and channels_redis 4.3,
  django-constance 4.3, django-import-export 4.4, django-oidc-provider 0.9, and
  newer celery-beat, celery-results, cors-headers, prometheus, pwned-passwords,
  simplejwt and api-key releases. django-csp (never configured),
  django-picklefield and pytz are removed.
- **Settings storage**: constance 4 keeps the Django-admin settings in a new
  table and as JSON instead of pickle. The migrations copy every saved value,
  delete empty ones so they fall back to their defaults, and import the old
  `HOME_PAGE_CARDS` into Dashboard Cards in whichever order they run. The
  project's own constance backend, a workaround for a constance bug, is gone.
- **Databases**: Django 5.2 needs PostgreSQL 14, MySQL 8.0.11 or MariaDB 10.5.
  UUID columns stay `char(32)` on MySQL and MariaDB (`Char32UUIDField`), so
  existing rows keep matching; migrations convert the native `uuid` columns a
  fresh MariaDB 10.7+ install would get.
- **CSRF Origin check**: since Django 4, every change sent with a session has
  to come from the portal's own address, so a reverse proxy must forward `Host`
  and `X-Forwarded-Proto`. The container's nginx forwards non-standard ports and
  drops `:443` and `:80`. The frontend dev server's origins are trusted in
  development only.
- **New `docs/UPGRADING.md`**: backing up, keeping the previous image and going
  back, plus a check for each change that can affect an existing install: the
  required `MM_SECRET_KEY` and `MM_ALLOWED_HOSTS`, OIDC signing keys, lowercase
  Redis TLS options, database versions, proxy headers and Cloudflare.
- **Tests**: websocket tests for door, interlock and memberbucks devices (also
  on channels_redis), OIDC sign-in, CSRF origins, member import and export, and
  a migration test that upgrades a database shaped like v3.8.0.

## Test suites & CI

- **Backend pytest suite** (`memberportal/pytest.ini`, `requirements-dev.txt`,
  shared fixtures/factories) covering the signup/cancel state machines,
  `can_signup`, `state_locked`, the Stripe webhook, pending invoices and CAPTCHA.
  CI runs it on SQLite and Postgres.
- **Frontend vitest** setup with a PR workflow.
- CI also fails on formatting: Black pinned to the version in
  `requirements.txt`, and ESLint/Prettier including fixable errors.

## Member profile fields

- Each basic profile field has a `PROFILE_FIELD_*` setting under Member
  Profile: email, name, phone, screen name, vehicle plate and a new postal
  address. The choices are hidden, optional, optional with only admins
  editing, required, and required with only admins editing; email and name
  are always required. They replace `MEMBER_CAN_EDIT_BASIC_DETAILS`,
  `MEMBER_CAN_EDIT_EMAIL`, `REQUIRE_SCREEN_NAME`,
  `COLLECT_VEHICLE_REGISTRATION_PLATE` and the hardcoded phone requirement,
  and a migration carries existing values over.
- The server applies the settings to signup, the member's own edit and the
  admin edit alike (`profile/profile_fields.py`, `profile/profile_changes.py`).
  A member may fill in an "only admins edit" field once, while it is empty.
  Admins can't leave a required field blank.
- Hidden fields keep their stored data, shown only to admins. Members,
  Discourse, OIDC and the Discord purchase posts don't get them, and no SMS is
  sent while the phone is hidden. Where there is no screen name to show, the
  first and last name stand in.
- The address is one JSON column using Stripe's part names (`line1`, `line2`,
  `postal_code`, `city`, `country`).
- After a profile edit, the member's Stripe customer gets the new email, name,
  phone and address, but only where Stripe still has what the portal had
  before. A detail changed in Stripe directly is left alone and emailed to the
  admin, as is an update that Stripe fails. New customers are created from the
  same fields.
- The signup, profile and admin forms render their fields with one
  `ProfileFields.vue` component.
- The admin "Send SMS" item is no longer disabled for members who have a
  phone number, and the email-export toggle has its own endpoint instead of
  re-saving the profile form.

# Smaller edits

- **Phone numbers → E.164**: client-side validation/formatting via
  `libphonenumber-js`, stored as E.164, parsed against a configurable
  `PROFILE_DEFAULT_PHONE_REGION`, plus a `backfill_phone_e164` management command.
- **Account/auth hardening**: unique `screen_name` constraint, case-insensitive
  email, atomic user writes, throttling on Register/ResetPassword, atomic
  verify-email token, `ENABLE_REGISTRATION` kill-switch.
- **Password change runs the password validators**: like signup and reset, a
  new password goes through `AUTH_PASSWORD_VALIDATORS`, and the form lists the
  rules a rejected one breaks, with the same error keys as signup.
- **Configurability**: new toggles to hide/disable features — recent-swipes page,
  last-seen page, report-issue card, member-entered access cards. The profile
  field settings are described under Member profile fields.
- **UX polish**: responsive dashboard/quick-card grids, mobile-friendly metrics
  charts, profile form switched from auto-save to explicit submit, per-route
  `allowedStates` route guards.
- **RFID collisions name the holder**: giving a member a tag another member
  already holds now tells the admin who holds it, as they type and on save,
  instead of reporting a screen-name clash. Member-facing card entry stays
  anonymous.
- **RFID format rules**: optional `RFID_NUMERIC_ONLY` and `RFID_MAX_LENGTH`
  (both off by default) refuse tags that door controllers can't parse, e.g.
  26-bit Wiegand, in the admin profile editor and at signup. Tags that already
  break them are left out of device syncs and logged, instead of breaking the
  sync.
- **Stats charts keep each point on its date**: when a state is missing from
  the early snapshots (e.g. no active subscriptions until months in), its
  points no longer slide left onto the first dates, which made the line seem
  to stop partway. Dates where a state wasn't counted show a gap.
- **Fuzzy admin member search**: accent/case/punctuation-insensitive,
  typo-tolerant, any word order, also matches member id and phone. Adds a clear
  button and Ctrl/Cmd+F shortcut; the members list now defaults to all states.
- **Ctrl/Cmd+F on other list pages**: the shortcut now focuses the table
  search on every list and admin page that has one (devices, tiers and plans,
  a member's billing and log tabs, kiosks, last seen, recent swipes, meetings,
  Member Bucks, proxies, signup progress), with the member list's rules. A
  dialog over a list takes the shortcut while it is open.
- **Skip Signup** on the plan page now asks for confirmation, stating that the
  person will not be a member.
- **Route guard fix**: a failed profile fetch now redirects instead of hanging
  navigation.
- **Signup steps**: members accept the terms first, before choosing a tier or
  paying. Both signup steppers are built from one list of steps instead of
  hard-coded step numbers, and after payment the stepper skips the steps that
  are already done.
- **API dates in ISO 8601 UTC**: every point in time the API sends is one
  format, shown in the viewer's time zone. Before, it mixed US-ordered strings
  without a zone, server-local `%x %X` and Unix seconds. Fixes admin times off
  by the UTC offset, email verification links expiring early, and meetings
  moving on every edit.
- **Dates in the viewer's language**: dates follow the app's language (the
  browser's, when the app has a translation for it; otherwise en-AU, like the
  text) instead of fixed en-AU patterns, so Swedish users see "24 sep 2026
  10:15" and US users "Sep 24, 2026 10:15 AM". The dayjs locale for that
  language is lazy-loaded at boot.
- **Staff can't import or export users** in the Django admin any more. Before,
  they could download every member's email and RFID, and import a row giving
  themselves the admin flag; both now need the User model permissions, which in
  practice means superusers.
- **Memberbucks and member tools**: device purchase emails send the whole
  message, and recent swipes and transactions fetch only the newest rows from
  the database instead of loading every row.
- **Docker templates**: docker-compose and CapRover set `MM_SECRET_KEY` and
  `MM_ALLOWED_HOSTS` on the web app, worker and beat (compose reads them from
  `membermatters.env`), compose no longer publishes Postgres on the host, and it
  sets `MM_NUM_PROXIES`.
- **i18n & infra**: expanded Swedish (sv-SE) and en-AU translations; Docker image
  builds retargeted to the fork; Docker base image moved off EOL bullseye to
  trixie, and development standardised on Python 3.12.
