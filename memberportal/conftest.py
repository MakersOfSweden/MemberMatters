"""Shared fixtures for the backend suite.

Every external dependency gets exactly one stub location here, so a test never
has to invent its own way of neutralising Stripe, Postmark or the network.
"""

import socket

import pytest
from django.core.cache import cache
from django.core.management import call_command
from rest_framework.test import APIClient

from tests.factories import (  # noqa: F401  (re-exported for convenience)
    DoorFactory,
    InterlockFactory,
    PaymentPlanFactory,
    ProfileFactory,
    UserFactory,
)

_LOOPBACK = {"127.0.0.1", "::1", "localhost"}


class NetworkAccessInTestError(RuntimeError):
    """Raised when a test tries to reach a non-loopback address."""


@pytest.fixture(scope="session", autouse=True)
def _compiled_translations():
    """Compile the email translation catalogs before any email is rendered.

    Compiled .mo files are gitignored and built at deploy time, so without this a
    fresh checkout, or a .po edited since the last compile, renders English where
    a test expects Swedish. Catalogs already up to date are skipped, and a missing
    msgfmt fails the run instead of every translation test.
    """
    call_command("compilemessages", verbosity=0)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    """Fail loudly on any outbound connection.

    The codebase talks to Stripe, Postmark, Twilio, Mailchimp, Moodle, Canvas,
    Discord and Slack. Without this, forgetting to stub one of them produces a
    slow, intermittent CI failure that reads as flakiness. With it, the failure
    is immediate and names the host — and the suite runs offline.

    Both connect() and getaddrinfo() are guarded: on a machine with no network
    the DNS lookup fails first, and its error message says nothing useful about
    which test reached for which service.

    Loopback stays open for the Postgres matrix leg. (psycopg2 connects below
    the Python socket layer and is unaffected either way.)
    """
    real_connect = socket.socket.connect
    real_getaddrinfo = socket.getaddrinfo

    def _check(host):
        if host not in _LOOPBACK:
            raise NetworkAccessInTestError(
                f"Test attempted a network connection to {host!r}. Stub the "
                f"service at its module boundary instead — see conftest.py."
            )

    def guarded_connect(self, address, *args, **kwargs):
        _check(address[0] if isinstance(address, tuple) else address)
        return real_connect(self, address, *args, **kwargs)

    def guarded_getaddrinfo(host, *args, **kwargs):
        _check(host)
        return real_getaddrinfo(host, *args, **kwargs)

    monkeypatch.setattr(socket.socket, "connect", guarded_connect)
    monkeypatch.setattr(socket, "getaddrinfo", guarded_getaddrinfo)


@pytest.fixture(autouse=True)
def _clear_cache():
    """Drop cache state between tests.

    DRF throttling accumulates its per-IP history in the Django cache, and
    every test request arrives from the same address, so tests using the
    `enable_throttling` fixture would otherwise leak counts into each other.
    """
    cache.clear()
    yield
    cache.clear()


@pytest.fixture(autouse=True)
def outbox(monkeypatch):
    """Capture outbound email instead of sending it.

    Autouse because email is a side channel almost everywhere it appears —
    activate(), deactivate(), register, password reset — and a test about
    membership state shouldn't have to know that.

    Note that this is NOT redundant with the network guard: POSTMARK_API_KEY
    defaults to the placeholder "PLEASE_CHANGE_ME", which is truthy, so
    send_single_email() sends through Postmark on a default install rather
    than taking the "not configured" branch.

    Patched at the Postmark client inside the email backend, so building the
    message and choosing the backend stay real.

    Returns the list of send() kwargs, in send order — Subject, To, HtmlBody,
    From, ReplyTo.
    """
    sent = []

    class _RecordingEmails:
        def send(self, **kwargs):
            sent.append(kwargs)
            return {"ErrorCode": 0, "Message": "OK"}

    class _RecordingPostmarkClient:
        def __init__(self, *args, **kwargs):
            self.emails = _RecordingEmails()

    monkeypatch.setattr(
        "services.email_backends.PostmarkClient", _RecordingPostmarkClient
    )
    return sent


@pytest.fixture(autouse=True)
def sms_outbox(monkeypatch):
    """Capture outbound SMS instead of sending it.

    Patched at ``SMS._send`` — the transport — so message selection in
    ``send_activated_access`` / ``send_deactivated_access`` stays real, the same
    way `outbox` stubs the Postmark client rather than the email builders.

    Autouse for the same reason as `outbox`: SMS rides alongside email on the
    activate/deactivate paths, and a test about membership state shouldn't have
    to know that.

    Without this the calls are silently inert rather than absent — SMS_ENABLE
    defaults to False, so ``_send`` returns early and every SMS assertion would
    pass vacuously whether or not the code called it.

    Returns a list of (to_number, body) tuples, in send order.
    """
    from services import sms

    sent = []

    def recording_send(
        self, to_number="", body="", portal_user_sender=None, portal_user_recipient=None
    ):
        sent.append((to_number, body))
        return True

    monkeypatch.setattr(sms.SMS, "_send", recording_send)
    return sent


@pytest.fixture
def smtp_server(monkeypatch):
    """Stand in for the SMTP server behind Django's SMTP backend.

    Patched at ``smtplib.SMTP`` and ``smtplib.SMTP_SSL`` — the transport — so
    Django's backend, including how it encodes and addresses each message,
    stays real.

    Not autouse: email goes through Postmark unless a test chooses SMTP, and
    one that does without this fixture trips `_no_network` instead.

    ``.connections`` records each connection as a dict of host, port, timeout,
    ssl, starttls and login. ``.sent`` records each email as a namespace of
    ``envelope_to`` (the addresses the server was asked to deliver to) and
    ``message`` (the parsed email). Set ``.refuse`` to refuse every recipient, or
    ``.unreachable`` to refuse the connection itself.
    """
    import email
    import email.policy
    import smtplib
    from email.utils import parseaddr
    from types import SimpleNamespace

    from django.core.mail.backends import smtp

    server = SimpleNamespace(connections=[], sent=[], refuse=False, unreachable=False)

    class _Connection:
        ssl = False

        def __init__(self, host, port, local_hostname=None, timeout=None, **kwargs):
            if server.unreachable:
                raise ConnectionRefusedError(f"{host}:{port} refused the connection")
            self.record = {
                "host": host,
                "port": port,
                "timeout": timeout,
                "ssl": self.ssl,
                "starttls": False,
                "login": None,
            }
            server.connections.append(self.record)

        def starttls(self, context=None):
            self.record["starttls"] = True

        def login(self, user, password):
            self.record["login"] = (user, password)

        def sendmail(self, from_addr, to_addrs, msg):
            if server.refuse:
                raise smtplib.SMTPRecipientsRefused(
                    {address: (550, b"5.1.1 No such user") for address in to_addrs}
                )
            server.sent.append(
                SimpleNamespace(
                    # What smtplib gives the server: the bare address.
                    envelope_to=[parseaddr(address)[1] for address in to_addrs],
                    message=email.message_from_bytes(msg, policy=email.policy.default),
                )
            )

        def quit(self):
            pass

        def close(self):
            pass

    class _SSLConnection(_Connection):
        ssl = True

    monkeypatch.setattr(smtplib, "SMTP", _Connection)
    monkeypatch.setattr(smtplib, "SMTP_SSL", _SSLConnection)
    # The backend names its own host to the server; don't look it up.
    monkeypatch.setattr(smtp.DNS_NAME, "_fqdn", "testserver", raising=False)
    return server


@pytest.fixture
def siteverify(monkeypatch):
    """Stand in for the CAPTCHA provider's siteverify endpoint.

    Patched at the ``requests`` reference inside ``services.captcha`` — the
    transport — so token extraction, the remoteip choice and the action and
    hostname checks all stay real.

    Not autouse: CAPTCHA is off by default, and then nothing calls out. A test
    that turns it on without this fixture trips `_no_network` instead.

    Set ``.result`` to the JSON verdict the provider answers with — or to an
    exception, raised when the body is decoded — and ``.raises`` to an
    exception for the POST itself to raise. ``.calls`` records the url, form
    payload and timeout of each POST, in order.
    """
    from types import SimpleNamespace

    import requests

    from services import captcha

    class _Siteverify:
        def __init__(self):
            self.calls = []
            self.result = {"success": True}
            self.raises = None

        def post(self, url, data=None, timeout=None):
            self.calls.append({"url": url, "data": data, "timeout": timeout})
            if self.raises is not None:
                raise self.raises
            return SimpleNamespace(json=self._decode)

        def _decode(self):
            if isinstance(self.result, Exception):
                raise self.result
            return self.result

    fake = _Siteverify()
    monkeypatch.setattr(
        captcha,
        "requests",
        SimpleNamespace(post=fake.post, RequestException=requests.RequestException),
    )
    return fake


@pytest.fixture
def admin_request(admin_member):
    """A request object for the `request=` argument on admin state changes.

    set_state_locked / set_admin_disabled_access / activate / deactivate all
    take an optional request and use it for the operator half of the audit
    trail — ``request.user.log_event`` and
    ``request.user.profile.get_full_name()``. Only those two attributes are
    touched, so a bare APIRequestFactory request with `.user` attached is
    enough, and it keeps the real User/Profile on the other end.
    """
    from rest_framework.test import APIRequestFactory

    request = APIRequestFactory().post("/")
    request.user = admin_member.user
    return request


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def member(db):
    """A plain member in the default 'noob' state."""
    return ProfileFactory()


@pytest.fixture
def admin_member(db):
    """A member whose User is flagged staff — what the admin APIs check."""
    return ProfileFactory(user__staff_user=True)


@pytest.fixture
def authed_client(member):
    client = APIClient()
    client.force_authenticate(user=member.user)
    return client


@pytest.fixture
def admin_client(admin_member):
    client = APIClient()
    client.force_authenticate(user=admin_member.user)
    return client


@pytest.fixture
def enable_throttling(settings, monkeypatch):
    """Restore the real DRF throttle rates for tests that assert on them.

    Overriding the setting alone doesn't reach ScopedRateThrottle: DRF copies
    DEFAULT_THROTTLE_RATES into `SimpleRateThrottle.THROTTLE_RATES` at import,
    so the class keeps the empty test rates and every scoped view raises
    ImproperlyConfigured. The copy is patched too, with a fresh dict so a test
    can tighten one scope via `monkeypatch.setitem`.
    """
    from rest_framework.throttling import SimpleRateThrottle

    from membermatters.settings import REST_FRAMEWORK as REAL_REST_FRAMEWORK

    real_rates = dict(REAL_REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"])
    settings.REST_FRAMEWORK = {
        **settings.REST_FRAMEWORK,
        "DEFAULT_THROTTLE_CLASSES": REAL_REST_FRAMEWORK["DEFAULT_THROTTLE_CLASSES"],
        "DEFAULT_THROTTLE_RATES": real_rates,
    }
    monkeypatch.setattr(SimpleRateThrottle, "THROTTLE_RATES", real_rates)
    return settings.REST_FRAMEWORK


@pytest.fixture
def enable_pwned_validator(settings):
    """Restore PwnedPasswordsValidator for tests that cover it.

    Such tests must stub the HTTP call themselves — `_no_network` still
    applies, which is the point: the validator runs, the API is not contacted.
    """
    from membermatters.settings import (
        AUTH_PASSWORD_VALIDATORS as REAL_AUTH_PASSWORD_VALIDATORS,
    )

    settings.AUTH_PASSWORD_VALIDATORS = REAL_AUTH_PASSWORD_VALIDATORS
    return settings.AUTH_PASSWORD_VALIDATORS


@pytest.fixture
def device_commands(monkeypatch):
    """Record commands sent to access-control devices.

    Doors and Interlocks are driven over Channels, not HTTP: sync(), lock(),
    unlock(), reboot() and bump() all group_send() to the device's serial
    number. Recording at the channel layer means tests assert the real side
    effect of e.g. Profile.activate() rather than mocking out sync_access().

    Draining the in-memory layer by receiving from it isn't viable here —
    group_send only reaches channels that have joined the group, and each
    async_to_sync() call runs on a fresh event loop, which asyncio.Queue
    refuses to be shared across.

    Returns a list of (group, message) tuples, in send order.
    """
    from channels.layers import InMemoryChannelLayer

    sent = []
    real_group_send = InMemoryChannelLayer.group_send

    async def recording_group_send(self, group, message):
        sent.append((group, message))
        return await real_group_send(self, group, message)

    monkeypatch.setattr(InMemoryChannelLayer, "group_send", recording_group_send)
    return sent
