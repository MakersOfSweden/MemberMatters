"""Django email backends for the services send_single_email can send through.

PostmarkEmailBackend is adapted from the one in PawprintPrototyping's
MemberMatters fork, by rechner.
"""

import copy
import logging
from email.utils import getaddresses, quote

from django.core.mail.backends import smtp
from django.core.mail.backends.base import BaseEmailBackend
from postmarker.core import ClientError, PostmarkClient

logger = logging.getLogger("emails")


class InactiveRecipient(Exception):
    """Postmark will not send to this recipient (error 406), usually because
    an earlier email to them bounced or was marked as spam."""


class PostmarkEmailBackend(BaseEmailBackend):
    """Sends Django email messages through Postmark."""

    def __init__(self, server_token=None, timeout=None, fail_silently=False, **kwargs):
        super().__init__(fail_silently=fail_silently, **kwargs)
        self.server_token = server_token
        self.timeout = timeout

    def send_messages(self, email_messages):
        if not email_messages:
            return 0

        client = PostmarkClient(server_token=self.server_token, timeout=self.timeout)
        sent = 0
        for message in email_messages:
            try:
                client.emails.send(**self._payload(message))
            except Exception as error:
                if self.fail_silently:
                    logger.exception("Postmark did not send an email.")
                    continue
                if isinstance(error, ClientError) and error.error_code == 406:
                    raise InactiveRecipient(str(error)) from error
                raise
            sent += 1
        return sent

    @staticmethod
    def _payload(message):
        if message.attachments or message.extra_headers:
            # Nothing sends either today; refuse rather than drop them.
            raise ValueError(
                "PostmarkEmailBackend cannot send attachments or extra headers."
            )
        payload = {
            "From": message.from_email,
            "To": ", ".join(message.to),
            "Subject": message.subject,
        }
        if message.cc:
            payload["Cc"] = ", ".join(message.cc)
        if message.bcc:
            payload["Bcc"] = ", ".join(message.bcc)
        if message.content_subtype == "html":
            payload["HtmlBody"] = message.body
        else:
            payload["TextBody"] = message.body
        for content, mimetype in getattr(message, "alternatives", []):
            if mimetype == "text/html":
                payload["HtmlBody"] = content
        if message.reply_to:
            payload["ReplyTo"] = ", ".join(message.reply_to)
        return payload


class SMTPEmailBackend(smtp.EmailBackend):
    """Django's SMTP backend, accepting what Postmark accepts.

    Postmark is the default service, so the email it is given is what callers
    send; this makes the same email work over SMTP.
    """

    def __init__(self, use_tls=None, use_ssl=None, **kwargs):
        # TLS is on by default, so it is usually still on when an admin turns
        # SSL on, and Django refuses the two together.
        if use_ssl:
            use_tls = False
        super().__init__(use_tls=use_tls, use_ssl=use_ssl, **kwargs)

    def send_messages(self, email_messages):
        return super().send_messages([_for_smtp(m) for m in email_messages])


def _for_smtp(message):
    """A copy of the message with a To and Subject an SMTP server takes."""
    message = copy.copy(message)
    # Postmark takes a comma-separated To, so EMAIL_ADMIN may hold several
    # addresses; Django wants one per item.
    to = [_address(name, addr) for name, addr in getaddresses(message.to) if addr]
    if message.to and not to:
        raise ValueError(f"No recipient address in {message.to!r}")
    message.to = to
    # Subjects can carry member input, such as names, and Django refuses a
    # header with a line break in it.
    message.subject = " ".join(message.subject.splitlines())
    return message


def _address(name, addr):
    # Not email.utils.formataddr, which refuses a non-ASCII address; Django
    # encodes the name and the domain itself.
    return f'"{quote(name)}" <{addr}>' if name else addr
