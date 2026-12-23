"""How services.emails sends a message.

Postmark is the transport here: the autouse `outbox` fixture records each call
the code makes to the Postmark client, so these tests run against the real
rendering and only the network call is faked. Escaping and language have their
own files, test_email_escaping and test_email_language.
"""

from unittest.mock import patch

import pytest
from postmarker.core import ClientError

from services import email_backends, emails
from services.email_i18n import ENGLISH
from services.emails import send_email_to_admin, send_single_email

pytestmark = pytest.mark.django_db

FROM = '"Makerspace" <from@example.com>'
TO = "member@example.com"


def send(template_vars=None, **kwargs):
    return send_single_email(
        TO, "Subject", template_vars or {}, language=ENGLISH, **kwargs
    )


@pytest.fixture
def postmark_raises(monkeypatch):
    """Make the Postmark client raise ClientError with the given error code."""

    def install(error_code):
        class _RaisingEmails:
            def send(self, **kwargs):
                raise ClientError("refused", error_code=error_code)

        class _RaisingClient:
            def __init__(self, *args, **kwargs):
                self.emails = _RaisingEmails()

        monkeypatch.setattr(email_backends, "PostmarkClient", _RaisingClient)

    return install


def event_descriptions(user):
    return list(
        user.usereventlog_set.order_by("id").values_list("description", flat=True)
    )


@pytest.mark.override_config(EMAIL_DEFAULT_FROM=FROM)
def test_postmark_sends_the_rendered_email_from_the_default_address(outbox):
    assert send({"title": "Title", "message": "Hello there"}) is True

    [sent] = outbox
    assert sent["From"] == FROM
    assert sent["To"] == TO
    assert sent["Subject"] == "Subject"
    assert sent["ReplyTo"] == FROM
    assert "Hello there" in sent["HtmlBody"]


def test_postmark_uses_an_explicit_reply_to(outbox):
    send(reply_to="reply@example.com")

    [sent] = outbox
    assert sent["ReplyTo"] == "reply@example.com"


@pytest.mark.parametrize(
    "template_name, expected",
    [
        (None, "email_without_button.html"),
        ("email_with_button.html", "email_with_button.html"),
    ],
)
def test_template_defaults_to_the_one_without_a_button(template_name, expected):
    with patch.object(
        emails, "render_to_string", wraps=emails.render_to_string
    ) as render:
        send(template_name=template_name)

    assert render.call_args.args[0] == expected


def test_postmark_logs_the_send_against_the_user(member, outbox):
    send(user=member.user)

    assert event_descriptions(member.user) == ["Sent email with subject: Subject"]


@pytest.mark.override_config(POSTMARK_API_KEY="")
def test_without_a_postmark_key_nothing_is_sent(member, outbox):
    assert send(user=member.user) is True

    assert outbox == []
    assert event_descriptions(member.user) == [
        "Email NOT sent due to configuration issue: Subject"
    ]


@pytest.mark.override_config(POSTMARK_API_KEY="")
def test_without_a_postmark_key_or_a_user_nothing_is_sent(outbox):
    assert send() is True

    assert outbox == []


def test_postmark_inactive_recipient_is_not_an_error(member, postmark_raises):
    postmark_raises(406)

    assert send(user=member.user) is True

    assert (
        "Email NOT sent because recipient is INACTIVE in postmark: "
        in event_descriptions(member.user)
    )


def test_postmark_inactive_recipient_is_not_logged_as_sent(member, postmark_raises):
    postmark_raises(406)

    send(user=member.user)

    assert not any(
        event.startswith("Sent email") for event in event_descriptions(member.user)
    )


def test_postmark_inactive_recipient_without_a_user_is_not_an_error(
    postmark_raises,
):
    postmark_raises(406)

    assert send() is True


def test_other_postmark_errors_propagate(postmark_raises):
    postmark_raises(500)

    with pytest.raises(ClientError):
        send()


@pytest.mark.override_config(EMAIL_ADMIN="admin@example.com")
def test_admin_email_goes_to_the_admin_address(outbox):
    send_email_to_admin("Subject", {"message": "Hello"})

    [sent] = outbox
    assert sent["To"] == "admin@example.com"
