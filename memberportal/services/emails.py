from django.core.mail import EmailMessage, get_connection
from django.template.loader import render_to_string
from django.utils import translation
from django.utils.html import escape
from constance import config
from postmarker.core import PostmarkClient, ClientError
from services.email_i18n import ADMIN_EMAIL_LANGUAGE
from email.utils import formataddr, getaddresses
from smtplib import SMTPRecipientsRefused
import logging
import json

logger = logging.getLogger("emails")

# Email is sent while the request that triggered it waits, and daphne puts no
# time limit on a request, so an SMTP server that stops answering would hold the
# request and its worker thread indefinitely. This bounds each step of talking
# to the server (connecting to each of its addresses, logging in, sending), not
# the email as a whole.
SMTP_TIMEOUT_SECONDS = 30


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

    if config.EMAIL_USE_SMTP_BACKEND:
        _send_with_smtp(to_email, subject, email_string, reply_to, user, template_vars)
    elif config.POSTMARK_API_KEY:
        postmark = PostmarkClient(server_token=config.POSTMARK_API_KEY)
        try:
            postmark.emails.send(
                From=config.EMAIL_DEFAULT_FROM,
                To=to_email,
                Subject=subject,
                HtmlBody=email_string,
                ReplyTo=reply_to or config.EMAIL_DEFAULT_FROM,
            )
        except ClientError as e:
            code = e.error_code

            if code == 406:
                if user:
                    logger.warning(
                        f"Email NOT sent because recipient is INACTIVE in postmark"
                    )
                    user.log_event(
                        "Email NOT sent because recipient is INACTIVE in postmark: ",
                        "email",
                        "Email content: " + json.dumps(template_vars),
                    )
            else:
                logger.error("Error sending email: " + str(e))
                raise e

        if user:
            logger.info("Email sent to " + to_email + " with subject: " + subject)
            user.log_event(
                "Sent email with subject: " + subject,
                "email",
                "Email content: " + json.dumps(template_vars),
            )
    else:
        logger.warning("No postmark API key set, not sending email")
        if user:
            user.log_event(
                "Email NOT sent due to configuration issue: " + subject,
                "email",
                "Email content: " + json.dumps(template_vars),
            )
    return True


def _send_with_smtp(to_email, subject, html_body, reply_to, user, template_vars):
    try:
        # Postmark takes a comma-separated To, so EMAIL_ADMIN may hold several
        # addresses; Django wants one per list item.
        recipients = [formataddr(pair) for pair in getaddresses([to_email]) if pair[1]]
        if not recipients:
            raise ValueError(f"No recipient address in {to_email!r}")

        # get_connection() rather than the SMTP backend class, so EMAIL_BACKEND
        # still decides the backend: production leaves it unset, which is SMTP,
        # and the test settings point it at locmem.
        connection = get_connection(
            host=config.EMAIL_HOST,
            port=config.EMAIL_PORT,
            username=config.EMAIL_HOST_USER,
            password=config.EMAIL_HOST_PASSWORD,
            # TLS is on by default, so it is usually still on when an admin
            # turns SSL on, and Django refuses the two together.
            use_tls=config.EMAIL_USE_TLS and not config.EMAIL_USE_SSL,
            use_ssl=config.EMAIL_USE_SSL,
            timeout=SMTP_TIMEOUT_SECONDS,
        )
        message = EmailMessage(
            # Subjects can carry member input, such as names, and Django
            # refuses a header with a line break in it.
            subject=" ".join(subject.splitlines()),
            body=html_body,
            from_email=config.EMAIL_DEFAULT_FROM,
            to=recipients,
            reply_to=[reply_to or config.EMAIL_DEFAULT_FROM],
            connection=connection,
        )
        message.content_subtype = "html"
        message.send()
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
        return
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
