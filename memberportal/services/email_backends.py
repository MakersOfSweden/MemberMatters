"""Django email backends for the services send_single_email can send through.

PostmarkEmailBackend is adapted from the one in PawprintPrototyping's
MemberMatters fork, by rechner.
"""

import logging

from django.core.mail.backends.base import BaseEmailBackend
from postmarker.core import ClientError, PostmarkClient

logger = logging.getLogger("emails")


class InactiveRecipient(Exception):
    """Postmark will not send to this recipient (error 406), usually because
    an earlier email to them bounced or was marked as spam."""


class PostmarkEmailBackend(BaseEmailBackend):
    """Sends Django email messages through Postmark."""

    def __init__(self, server_token=None, fail_silently=False, **kwargs):
        super().__init__(fail_silently=fail_silently, **kwargs)
        self.server_token = server_token

    def send_messages(self, email_messages):
        if not email_messages:
            return 0

        client = PostmarkClient(server_token=self.server_token)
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
