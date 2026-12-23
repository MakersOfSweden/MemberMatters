from django.core.mail import EmailMessage, get_connection
from django.template.loader import render_to_string
from django.utils import translation
from django.utils.html import escape
from constance import config
from services.email_backends import InactiveRecipient
from services.email_i18n import ADMIN_EMAIL_LANGUAGE
import logging
import json

logger = logging.getLogger("emails")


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

    if not config.POSTMARK_API_KEY:
        logger.warning("No postmark API key set, not sending email")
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
        message.connection = get_connection(
            "services.email_backends.PostmarkEmailBackend",
            server_token=config.POSTMARK_API_KEY,
        )
        message.send()
    except InactiveRecipient:
        if user:
            logger.warning("Email NOT sent because recipient is INACTIVE in postmark")
            user.log_event(
                "Email NOT sent because recipient is INACTIVE in postmark: ",
                "email",
                "Email content: " + json.dumps(template_vars),
            )
        return True
    except Exception as e:
        logger.error("Error sending email: " + str(e))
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
