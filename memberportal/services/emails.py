from django.core.exceptions import ImproperlyConfigured
from django.core.mail import EmailMessage, get_connection
from django.template.loader import render_to_string
from django.utils import translation
from django.utils.html import escape
from constance import config
from services.email_backends import InactiveRecipient
from services.email_i18n import ADMIN_EMAIL_LANGUAGE
from smtplib import SMTPRecipientsRefused
import logging
import json

logger = logging.getLogger("emails")

# Email is sent while the request that triggered it waits, and daphne puts no
# time limit on a request, so an email service that stops answering would hold
# the request and its worker thread indefinitely. This bounds each step of
# talking to the service (for SMTP: connecting to each of the server's
# addresses, logging in, sending), not the email as a whole.
EMAIL_TIMEOUT_SECONDS = 30


def _postmark_connection():
    return get_connection(
        "services.email_backends.PostmarkEmailBackend",
        server_token=config.POSTMARK_API_KEY,
        timeout=EMAIL_TIMEOUT_SECONDS,
    )


def _smtp_connection():
    return get_connection(
        "services.email_backends.SMTPEmailBackend",
        host=config.SMTP_HOST,
        port=config.SMTP_PORT,
        username=config.SMTP_USERNAME,
        password=config.SMTP_PASSWORD,
        use_tls=config.SMTP_USE_TLS,
        use_ssl=config.SMTP_USE_SSL,
        timeout=EMAIL_TIMEOUT_SECONDS,
    )


# A connection for each service on the EMAIL_SERVICE dropdown.
CONNECTIONS = {"postmark": _postmark_connection, "smtp": _smtp_connection}


def _connection(service):
    if service not in CONNECTIONS:
        raise ImproperlyConfigured(
            f"EMAIL_SERVICE is {service!r}, which is not one of: "
            + ", ".join(CONNECTIONS)
        )
    return CONNECTIONS[service]()


def send_single_email(
    to_email: object,
    subject: object,
    template_vars: object,
    template_name=None,
    reply_to=None,
    user: object | None = None,
    *,
    language: str,
) -> object:
    # TODO: move to celery

    template_to_use = template_name if template_name else "email_without_button.html"
    logger.debug("Using email template: " + template_to_use)
    logger.debug("Using template vars: " + json.dumps(template_vars))

    if template_vars.get("message"):
        template_vars["message"] = escape(template_vars["message"])
    if template_vars.get("title"):
        template_vars["title"] = escape(template_vars["title"])

    with translation.override(language):
        email_string = render_to_string(
            template_to_use, {"email": template_vars, "config": config}
        )

    service = config.EMAIL_SERVICE
    if service == "postmark" and not config.POSTMARK_API_KEY:
        not_configured = "No postmark API key set, not sending email"
    elif service == "smtp" and not config.SMTP_HOST:
        not_configured = "No SMTP server set, not sending email"
    else:
        not_configured = None
    if not_configured:
        logger.warning(not_configured)
        if user:
            user.log_event(
                "Email NOT sent due to configuration issue: " + subject,
                "email",
                "Email content: " + json.dumps(template_vars),
            )
        return True

    message = EmailMessage(
        subject=subject,
        body=email_string,
        from_email=config.EMAIL_DEFAULT_FROM,
        to=[to_email],
        reply_to=[reply_to or config.EMAIL_DEFAULT_FROM],
    )
    message.content_subtype = "html"
    try:
        message.connection = _connection(service)
        # Django sends nothing, and says so only here, when no recipient has an
        # address.
        if not message.send():
            raise ValueError(f"No recipient address in {to_email!r}")
    except InactiveRecipient:
        if user:
            logger.warning("Email NOT sent because recipient is INACTIVE in postmark")
            user.log_event(
                "Email NOT sent because recipient is INACTIVE in postmark: ",
                "email",
                "Email content: " + json.dumps(template_vars),
            )
        return True
    except SMTPRecipientsRefused as e:
        # Treated like Postmark's inactive recipient: one bad address must not
        # fail the flow that sent to it.
        logger.warning("Email NOT sent because the recipient was refused: " + str(e))
        if user:
            user.log_event(
                "Email NOT sent because the recipient was refused: " + subject,
                "email",
                "Email content: " + json.dumps(template_vars) + " Error: " + str(e),
            )
        return True
    except Exception as e:
        logger.error("Error sending email: " + str(e))
        if user:
            user.log_event(
                "Email NOT sent due to error: " + subject,
                "email",
                "Email content: " + json.dumps(template_vars) + " Error: " + str(e),
            )
        raise

    if user:
        logger.info("Email sent to " + to_email + " with subject: " + subject)
        user.log_event(
            "Sent email with subject: " + subject,
            "email",
            "Email content: " + json.dumps(template_vars),
        )
    return True


def send_email_to_admin(
    subject: object,
    template_vars: object,
    template_name=None,
    reply_to=None,
    user: object | None = None,
) -> object:
    return send_single_email(
        config.EMAIL_ADMIN,
        subject,
        template_vars,
        template_name=template_name,
        reply_to=reply_to,
        user=user,
        language=ADMIN_EMAIL_LANGUAGE,
    )
