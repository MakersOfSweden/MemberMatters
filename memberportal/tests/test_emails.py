"""How services.emails sends a message.

Postmark is the default transport: the autouse `outbox` fixture records each
call the code makes to the Postmark client, so these tests run against the real
rendering and only the network call is faked. Escaping and language have their
own files, test_email_escaping and test_email_language.

SMTP is the opt-in transport, behind EMAIL_USE_SMTP_BACKEND. It goes through
Django's mail framework, which settings_test points at the locmem backend, so
pytest-django's `mailoutbox` holds what it sent.
"""

from smtplib import SMTPRecipientsRefused
from unittest.mock import patch

import pytest
from constance import config
from constance.test import override_config
from django.conf import global_settings
from django.core.mail.backends import locmem
from django.core.mail.message import sanitize_address
from postmarker.core import ClientError

from conftest import NetworkAccessInTestError
from membermatters import settings as production_settings
from services import emails
from services.email_i18n import ENGLISH
from services.emails import send_email_to_admin, send_single_email

pytestmark = pytest.mark.django_db

SWEDISH_SIGN_OFF = "Vänliga hälsningar,"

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

        monkeypatch.setattr(emails, "PostmarkClient", _RaisingClient)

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


# SMTP


@pytest.fixture
def smtp():
    with override_config(EMAIL_USE_SMTP_BACKEND=True):
        yield


@pytest.fixture
def real_smtp_backend(settings):
    """Use the mail backend production gets: Django's default, SMTP.

    The test settings pin EMAIL_BACKEND to locmem. `_no_network` stops the
    connection before it leaves the machine, and its error names the host it
    was for.
    """
    assert not hasattr(production_settings, "EMAIL_BACKEND")
    settings.EMAIL_BACKEND = global_settings.EMAIL_BACKEND


def test_smtp_is_off_by_default(outbox, mailoutbox):
    assert config.EMAIL_USE_SMTP_BACKEND is False

    send()

    assert len(outbox) == 1
    assert mailoutbox == []


@pytest.mark.override_config(EMAIL_DEFAULT_FROM=FROM, POSTMARK_API_KEY="")
def test_smtp_sends_the_rendered_email_without_postmark(smtp, outbox, mailoutbox):
    assert send({"title": "Title", "message": "Hello there"}) is True

    assert outbox == []
    [sent] = mailoutbox
    assert sent.from_email == FROM
    assert sent.to == [TO]
    assert sent.subject == "Subject"
    assert sent.reply_to == [FROM]
    assert sent.content_subtype == "html"
    assert "Hello there" in sent.body


def test_smtp_uses_an_explicit_reply_to(smtp, mailoutbox):
    send(reply_to="reply@example.com")

    [sent] = mailoutbox
    assert sent.reply_to == ["reply@example.com"]


@pytest.mark.parametrize("language", [ENGLISH, "sv-SE"])
def test_smtp_sends_the_same_html_postmark_would(outbox, mailoutbox, language):
    def send_in_language():
        # A fresh dict each time: sending escapes the title and message in place.
        send_single_email(
            TO,
            "Subject",
            {"title": "O'Brien & <co>", "message": "Hello"},
            language=language,
        )

    send_in_language()
    with override_config(EMAIL_USE_SMTP_BACKEND=True):
        send_in_language()

    [postmark] = outbox
    [smtp] = mailoutbox
    assert smtp.body == postmark["HtmlBody"]
    assert (SWEDISH_SIGN_OFF in smtp.body) == (language == "sv-SE")


@pytest.mark.override_config(
    EMAIL_HOST="smtp.example.com",
    EMAIL_PORT=2525,
    EMAIL_HOST_USER="smtp-user",
    EMAIL_HOST_PASSWORD="smtp-pass",
    EMAIL_USE_TLS=False,
    EMAIL_USE_SSL=True,
)
def test_smtp_connects_with_the_configured_settings(smtp, mailoutbox):
    with patch.object(
        emails, "get_connection", wraps=emails.get_connection
    ) as get_connection:
        send()

    get_connection.assert_called_once_with(
        host="smtp.example.com",
        port=2525,
        username="smtp-user",
        password="smtp-pass",
        use_tls=False,
        use_ssl=True,
        timeout=emails.SMTP_TIMEOUT_SECONDS,
    )
    assert len(mailoutbox) == 1


def test_smtp_logs_the_send_against_the_user(smtp, member, mailoutbox):
    send(user=member.user)

    assert event_descriptions(member.user) == ["Sent email with subject: Subject"]


@pytest.mark.override_config(EMAIL_ADMIN="admin@example.com")
def test_smtp_sends_admin_email_to_the_admin_address(smtp, mailoutbox):
    send_email_to_admin("Subject", {"message": "Hello"})

    [sent] = mailoutbox
    assert sent.to == ["admin@example.com"]


def test_smtp_sends_member_emails(smtp, member, mailoutbox):
    member.user.email_password_reset("https://example.com/reset")

    [sent] = mailoutbox
    assert sent.to == [member.user.email]
    assert "https://example.com/reset" in sent.body


@pytest.mark.override_config(EMAIL_HOST="smtp.example.com")
def test_smtp_reaches_the_configured_host_in_production(smtp, real_smtp_backend):
    with pytest.raises(NetworkAccessInTestError, match="smtp.example.com"):
        send()


@pytest.mark.override_config(EMAIL_HOST="smtp.example.com")
def test_smtp_failure_is_logged_against_the_user_and_propagates(
    smtp, real_smtp_backend, member
):
    with pytest.raises(NetworkAccessInTestError):
        send(user=member.user)

    [event] = member.user.usereventlog_set.all()
    assert event.description == "Email NOT sent due to error: Subject"
    assert "smtp.example.com" in event.data


@pytest.fixture
def smtp_refuses_recipient(monkeypatch):
    """Make the mail backend refuse the recipient, as a server does at RCPT."""

    def refuse(self, messages):
        raise SMTPRecipientsRefused({TO: (550, b"5.1.1 No such user")})

    monkeypatch.setattr(locmem.EmailBackend, "send_messages", refuse)


def test_smtp_refused_recipient_is_not_an_error(smtp, member, smtp_refuses_recipient):
    # As Postmark's inactive recipient is: one bad address must not fail the
    # flow that sent to it, such as a Stripe webhook.
    assert send(user=member.user) is True

    [event] = member.user.usereventlog_set.all()
    assert event.description == (
        "Email NOT sent because the recipient was refused: Subject"
    )
    assert "No such user" in event.data


def test_smtp_refused_recipient_without_a_user_is_not_an_error(
    smtp, smtp_refuses_recipient
):
    assert send() is True


@pytest.mark.parametrize(
    "use_tls, use_ssl, connects_with",
    [
        (True, False, (True, False)),
        (False, True, (False, True)),
        (False, False, (False, False)),
        # TLS is on by default, so an admin who turns SSL on for port 465 has
        # usually left TLS on too.
        (True, True, (False, True)),
    ],
)
def test_smtp_ssl_takes_precedence_over_tls(
    smtp, mailoutbox, use_tls, use_ssl, connects_with
):
    with override_config(EMAIL_USE_TLS=use_tls, EMAIL_USE_SSL=use_ssl):
        with patch.object(
            emails, "get_connection", wraps=emails.get_connection
        ) as get_connection:
            send()

    kwargs = get_connection.call_args.kwargs
    assert (kwargs["use_tls"], kwargs["use_ssl"]) == connects_with


@pytest.mark.override_config(
    EMAIL_HOST="smtp.example.com", EMAIL_USE_TLS=True, EMAIL_USE_SSL=True
)
def test_smtp_with_tls_and_ssl_both_on_still_connects(smtp, real_smtp_backend):
    # Django's SMTP backend refuses the pair with a ValueError before it
    # connects, so reaching the network means it was not given both.
    with pytest.raises(NetworkAccessInTestError, match="smtp.example.com"):
        send()


@pytest.mark.parametrize(
    "to_email, expected",
    [
        ("a@example.com, b@example.com", ["a@example.com", "b@example.com"]),
        ('"Doe, Jane" <jane@example.com>', ['"Doe, Jane" <jane@example.com>']),
    ],
)
def test_smtp_sends_to_each_address_in_the_recipient(
    smtp, mailoutbox, to_email, expected
):
    # Postmark takes a comma-separated To, so EMAIL_ADMIN may hold several.
    send_single_email(to_email, "Subject", {}, language=ENGLISH)

    [sent] = mailoutbox
    assert sent.to == expected
    # The SMTP backend does this to each recipient, and fails on a list.
    for recipient in sent.recipients():
        sanitize_address(recipient, "utf-8")


@pytest.mark.parametrize("to_email", ["", "member@example.com,"])
def test_smtp_refuses_a_recipient_with_no_address(smtp, member, mailoutbox, to_email):
    with pytest.raises(ValueError, match="recipient"):
        send_single_email(to_email, "Subject", {}, user=member.user, language=ENGLISH)

    assert mailoutbox == []
    assert event_descriptions(member.user) == ["Email NOT sent due to error: Subject"]


def test_smtp_puts_a_multi_line_subject_on_one_line(smtp, mailoutbox):
    # Subjects can carry member input, such as names, and an email header
    # cannot hold a line break.
    send_single_email(TO, "Proxy from Jane\r\nDoe", {}, language=ENGLISH)

    [sent] = mailoutbox
    assert sent.subject == "Proxy from Jane Doe"
