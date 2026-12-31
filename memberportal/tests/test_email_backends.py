"""The Django email backends send_single_email sends through.

These talk to a fake Postmark client directly, so they cover what reaches
Postmark for any Django email message, not only the ones send_single_email
builds; test_emails covers those end to end.
"""

import pytest
from django.core.mail import EmailMessage, EmailMultiAlternatives
from postmarker.core import ClientError

from services import email_backends
from services.email_backends import InactiveRecipient, PostmarkEmailBackend


class FakePostmark:
    """Stands in for PostmarkClient: records the token and each send.

    Set ``errors`` to a list of exceptions to raise, in send order; None sends.
    """

    def __init__(self):
        self.tokens = []
        self.timeouts = []
        self.sent = []
        self.errors = []
        fake = self

        class _Emails:
            def send(self, **payload):
                error = fake.errors.pop(0) if fake.errors else None
                if error is not None:
                    raise error
                fake.sent.append(payload)

        class _Client:
            def __init__(self, server_token=None, timeout=None):
                fake.tokens.append(server_token)
                fake.timeouts.append(timeout)
                self.emails = _Emails()

        self.client_class = _Client


@pytest.fixture
def postmark(monkeypatch):
    fake = FakePostmark()
    monkeypatch.setattr(email_backends, "PostmarkClient", fake.client_class)
    return fake


def html_message(**kwargs):
    message = EmailMessage(
        subject="Subject",
        body="<p>Hello</p>",
        from_email="from@example.com",
        to=["a@example.com"],
        **kwargs,
    )
    message.content_subtype = "html"
    return message


def test_postmark_sends_an_html_message_with_the_server_token(postmark):
    backend = PostmarkEmailBackend(server_token="token")

    assert backend.send_messages([html_message(reply_to=["r@example.com"])]) == 1

    assert postmark.tokens == ["token"]
    assert postmark.sent == [
        {
            "From": "from@example.com",
            "To": "a@example.com",
            "Subject": "Subject",
            "HtmlBody": "<p>Hello</p>",
            "ReplyTo": "r@example.com",
        }
    ]


def test_postmark_sends_plain_text_cc_bcc_and_the_html_alternative(postmark):
    message = EmailMultiAlternatives(
        subject="Subject",
        body="Hello",
        from_email="from@example.com",
        to=["a@example.com", "b@example.com"],
        cc=["c@example.com"],
        bcc=["d@example.com", "e@example.com"],
    )
    message.attach_alternative("<p>Hello</p>", "text/html")
    # Postmark takes a text and an HTML body, and nothing else.
    message.attach_alternative("BEGIN:VCALENDAR", "text/calendar")

    PostmarkEmailBackend(server_token="token").send_messages([message])

    assert postmark.sent == [
        {
            "From": "from@example.com",
            "To": "a@example.com, b@example.com",
            "Cc": "c@example.com",
            "Bcc": "d@example.com, e@example.com",
            "Subject": "Subject",
            "TextBody": "Hello",
            "HtmlBody": "<p>Hello</p>",
        }
    ]


def test_postmark_sends_nothing_for_no_messages(postmark):
    assert PostmarkEmailBackend(server_token="token").send_messages([]) == 0

    assert postmark.tokens == []


def test_postmark_inactive_recipient_raises_its_own_error(postmark):
    postmark.errors = [ClientError("inactive", error_code=406)]

    with pytest.raises(InactiveRecipient):
        PostmarkEmailBackend(server_token="token").send_messages([html_message()])


def test_postmark_other_errors_propagate(postmark):
    postmark.errors = [ClientError("server error", error_code=500)]

    with pytest.raises(ClientError):
        PostmarkEmailBackend(server_token="token").send_messages([html_message()])


def test_postmark_failing_silently_counts_only_what_was_sent(postmark):
    postmark.errors = [ClientError("inactive", error_code=406), RuntimeError, None]
    backend = PostmarkEmailBackend(server_token="token", fail_silently=True)

    sent = backend.send_messages([html_message(), html_message(), html_message()])

    assert sent == 1
    assert len(postmark.sent) == 1


@pytest.mark.parametrize(
    "extra",
    [
        {"attachments": [("notes.txt", "Hello", "text/plain")]},
        {"headers": {"List-Unsubscribe": "<https://example.com/unsubscribe>"}},
    ],
    ids=["attachment", "header"],
)
def test_postmark_refuses_what_it_would_otherwise_drop(postmark, extra):
    with pytest.raises(ValueError, match="cannot send"):
        PostmarkEmailBackend(server_token="token").send_messages(
            [html_message(**extra)]
        )

    assert postmark.sent == []


def test_postmark_gives_up_after_the_timeout_it_is_given(postmark):
    PostmarkEmailBackend(server_token="token", timeout=7).send_messages(
        [html_message()]
    )

    assert postmark.timeouts == [7]
