"""How services.emails sends a message.

Postmark is the default email service: the autouse `outbox` fixture records
each call the code makes to the Postmark client, so these tests run against the
real rendering and only the network call is faked. Escaping and language have
their own files, test_email_escaping and test_email_language.

SMTP is the other service, chosen with EMAIL_SERVICE. The `smtp_server` fixture
stands in for the server, behind Django's real SMTP backend.
"""

from types import SimpleNamespace
from unittest.mock import patch

import pytest
from constance import config
from constance.test import override_config
from django.core.exceptions import ImproperlyConfigured
from django.core.mail import EmailMessage
from postmarker.core import ClientError

from membermatters.constance_config import EMAIL_SERVICES
from services import email_backends, emails
from services.email_i18n import ENGLISH
from services.emails import send_email_to_admin, send_single_email

pytestmark = pytest.mark.django_db

FROM = '"Makerspace" <from@example.com>'
TO = "member@example.com"
SWEDISH_SIGN_OFF = "Vänliga hälsningar,"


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


def test_postmark_failure_is_logged_against_the_user(member, postmark_raises):
    postmark_raises(500)

    with pytest.raises(ClientError):
        send(user=member.user)

    [event] = member.user.usereventlog_set.all()
    assert event.description == "Email NOT sent due to error: Subject"
    assert "refused" in event.data


def test_an_email_with_no_recipient_is_an_error(member, outbox):
    # Django would otherwise skip it silently, and it would be logged as sent.
    with pytest.raises(ValueError, match="recipient"):
        send_single_email("", "Subject", {}, user=member.user, language=ENGLISH)

    assert outbox == []
    assert event_descriptions(member.user) == ["Email NOT sent due to error: Subject"]


def test_postmark_gives_up_after_the_email_timeout(monkeypatch):
    clients = []

    class _Client:
        def __init__(self, **kwargs):
            clients.append(kwargs)
            self.emails = SimpleNamespace(send=lambda **payload: None)

    monkeypatch.setattr(email_backends, "PostmarkClient", _Client)

    send()

    [client] = clients
    assert client["timeout"] == emails.EMAIL_TIMEOUT_SECONDS


# Choosing the email service


def test_the_email_service_is_postmark_by_default(outbox, smtp_server):
    assert config.EMAIL_SERVICE == "postmark"

    send()

    assert len(outbox) == 1
    assert smtp_server.sent == []


def test_every_email_service_on_the_dropdown_can_send():
    assert [service for service, _label in EMAIL_SERVICES] == list(emails.CONNECTIONS)


@pytest.mark.override_config(EMAIL_SERVICE="carrier-pigeon")
def test_an_unknown_email_service_is_an_error(member, outbox):
    with pytest.raises(ImproperlyConfigured, match="carrier-pigeon"):
        send(user=member.user)

    assert outbox == []
    [event] = member.user.usereventlog_set.all()
    assert event.description == "Email NOT sent due to error: Subject"


# SMTP


@pytest.fixture
def smtp(smtp_server):
    with override_config(EMAIL_SERVICE="smtp"):
        yield smtp_server


def address(header):
    [parsed] = header.addresses
    return parsed.display_name, parsed.addr_spec


def sent_body(sent):
    return sent.message.get_content().replace("\r\n", "\n")


@pytest.mark.override_config(EMAIL_DEFAULT_FROM=FROM, POSTMARK_API_KEY="")
def test_smtp_sends_the_rendered_email_without_postmark(smtp, outbox):
    assert send({"title": "Title", "message": "Hello there"}) is True

    assert outbox == []
    [sent] = smtp.sent
    assert sent.envelope_to == [TO]
    assert address(sent.message["From"]) == ("Makerspace", "from@example.com")
    assert sent.message["To"] == TO
    assert sent.message["Subject"] == "Subject"
    assert address(sent.message["Reply-To"]) == ("Makerspace", "from@example.com")
    assert sent.message.get_content_type() == "text/html"
    assert "Hello there" in sent_body(sent)


def test_smtp_uses_an_explicit_reply_to(smtp):
    send(reply_to="reply@example.com")

    [sent] = smtp.sent
    assert sent.message["Reply-To"] == "reply@example.com"


@pytest.mark.parametrize("language", [ENGLISH, "sv-SE"])
def test_smtp_sends_the_same_html_postmark_would(smtp_server, outbox, language):
    def send_in_language():
        # A fresh dict each time: sending escapes the title and message in place.
        send_single_email(
            TO,
            "Subject",
            {"title": "O'Brien & <co>", "message": "Hello"},
            language=language,
        )

    send_in_language()
    with override_config(EMAIL_SERVICE="smtp"):
        send_in_language()

    [postmark] = outbox
    [smtp] = smtp_server.sent
    assert sent_body(smtp) == postmark["HtmlBody"].replace("\r\n", "\n")
    assert (SWEDISH_SIGN_OFF in sent_body(smtp)) == (language == "sv-SE")


@pytest.mark.override_config(
    SMTP_HOST="smtp.example.com",
    SMTP_PORT=2525,
    SMTP_USERNAME="smtp-user",
    SMTP_PASSWORD="smtp-pass",
)
def test_smtp_connects_with_the_configured_settings(smtp):
    send()

    [connection] = smtp.connections
    assert connection["host"] == "smtp.example.com"
    assert connection["port"] == 2525
    assert connection["login"] == ("smtp-user", "smtp-pass")
    assert connection["timeout"] == emails.EMAIL_TIMEOUT_SECONDS


@pytest.mark.override_config(SMTP_HOST="")
def test_smtp_without_a_host_nothing_is_sent(smtp, member):
    assert send(user=member.user) is True

    assert smtp.connections == []
    assert event_descriptions(member.user) == [
        "Email NOT sent due to configuration issue: Subject"
    ]


def test_smtp_without_a_username_does_not_log_in(smtp):
    send()

    [connection] = smtp.connections
    assert connection["login"] is None


@pytest.mark.parametrize(
    "use_tls, use_ssl, starttls, ssl",
    [
        (True, False, True, False),
        (False, True, False, True),
        (False, False, False, False),
        # TLS is on by default, so an admin who turns SSL on for port 465 has
        # usually left TLS on too.
        (True, True, False, True),
    ],
)
def test_smtp_ssl_takes_precedence_over_tls(smtp, use_tls, use_ssl, starttls, ssl):
    with override_config(SMTP_USE_TLS=use_tls, SMTP_USE_SSL=use_ssl):
        send()

    [connection] = smtp.connections
    assert (connection["starttls"], connection["ssl"]) == (starttls, ssl)


def test_smtp_logs_the_send_against_the_user(smtp, member):
    send(user=member.user)

    assert event_descriptions(member.user) == ["Sent email with subject: Subject"]


@pytest.mark.override_config(EMAIL_ADMIN="admin@example.com")
def test_smtp_sends_admin_email_to_the_admin_address(smtp):
    send_email_to_admin("Subject", {"message": "Hello"})

    [sent] = smtp.sent
    assert sent.envelope_to == ["admin@example.com"]


def test_smtp_sends_member_emails(smtp, member):
    member.user.email_password_reset("https://example.com/reset")

    [sent] = smtp.sent
    assert sent.envelope_to == [member.user.email]
    assert "https://example.com/reset" in sent_body(sent)


@pytest.mark.parametrize(
    "to_email, envelope_to",
    [
        ("a@example.com, b@example.com", ["a@example.com", "b@example.com"]),
        ('"Doe, Jane" <jane@example.com>', ["jane@example.com"]),
        ('"Åsa, Lund" <asa@example.com>', ["asa@example.com"]),
        # Django's address validation accepts these, and SMTP sends them as
        # punycode.
        ("member@bücher.de", ["member@xn--bcher-kva.de"]),
    ],
)
def test_smtp_sends_to_each_address_in_the_recipient(smtp, to_email, envelope_to):
    # Postmark takes a comma-separated To, so EMAIL_ADMIN may hold several.
    send_single_email(to_email, "Subject", {}, language=ENGLISH)

    [sent] = smtp.sent
    assert sent.envelope_to == envelope_to
    assert len(sent.message["To"].addresses) == len(envelope_to)


@pytest.mark.parametrize("to_email", ["", "member@example.com,"])
def test_smtp_refuses_a_recipient_with_no_address(smtp, member, to_email):
    with pytest.raises(ValueError, match="recipient"):
        send_single_email(to_email, "Subject", {}, user=member.user, language=ENGLISH)

    assert smtp.sent == []
    assert event_descriptions(member.user) == ["Email NOT sent due to error: Subject"]


def test_smtp_puts_a_multi_line_subject_on_one_line(smtp):
    # Subjects can carry member input, such as names, and an email header
    # cannot hold a line break.
    send_single_email(TO, "Proxy from Jane\r\nDoe", {}, language=ENGLISH)

    [sent] = smtp.sent
    assert sent.message["Subject"] == "Proxy from Jane Doe"


def test_smtp_refused_recipient_is_not_an_error(smtp, member):
    # As Postmark's inactive recipient is: one bad address must not fail the
    # flow that sent to it, such as a Stripe webhook.
    smtp.refuse = True

    assert send(user=member.user) is True

    [event] = member.user.usereventlog_set.all()
    assert event.description == (
        "Email NOT sent because the recipient was refused: Subject"
    )
    assert "No such user" in event.data


def test_smtp_refused_recipient_without_a_user_is_not_an_error(smtp):
    smtp.refuse = True

    assert send() is True


@pytest.mark.override_config(SMTP_HOST="smtp.example.com")
def test_smtp_failure_is_logged_against_the_user_and_propagates(smtp, member):
    smtp.unreachable = True

    with pytest.raises(ConnectionRefusedError):
        send(user=member.user)

    [event] = member.user.usereventlog_set.all()
    assert event.description == "Email NOT sent due to error: Subject"
    assert "smtp.example.com" in event.data


def test_the_smtp_backend_leaves_the_callers_message_alone(smtp_server):
    message = EmailMessage(
        subject="Line one\nLine two", body="Hello", to=["a@example.com, b@example.com"]
    )

    email_backends.SMTPEmailBackend(host="smtp.example.com").send_messages([message])

    assert message.subject == "Line one\nLine two"
    assert message.to == ["a@example.com, b@example.com"]


def test_the_smtp_backend_sends_a_message_with_only_bcc(smtp_server):
    message = EmailMessage(subject="Subject", body="Hello", bcc=["a@example.com"])

    email_backends.SMTPEmailBackend(host="smtp.example.com").send_messages([message])

    [sent] = smtp_server.sent
    assert sent.envelope_to == ["a@example.com"]
