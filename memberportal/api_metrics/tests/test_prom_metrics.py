"""POST /api/update-prom-metrics/: push the latest stored metrics to Prometheus.

The Celery metrics task stores a Metric row per metric, then calls this
endpoint, which copies the newest row of each into the matching gauge in
api_metrics.metrics. The view finds that gauge with getattr() on the module,
keyed by the Metric's name. The lookup once 500ed on every push: it looked on
``api_metrics.metrics``, but the module is imported *as* ``api_metrics``.

The tests read the values back from the Prometheus registry, not just the
status code. A lookup that silently finds nothing also answers 200.
"""

import logging
from datetime import timedelta

import pytest
from django.utils import timezone
from prometheus_client import REGISTRY
from rest_framework_api_key.models import APIKey

import api_metrics.metrics as prom
from api_metrics.models import Metric

pytestmark = pytest.mark.django_db

URL = "/api/update-prom-metrics/"

# Captured at import so the reset below still reaches every gauge while a test
# has monkeypatched one off the module.
LABELLED_GAUGES = (
    prom.member_count_total,
    prom.member_count_6_months_total,
    prom.member_count_12_months_total,
    prom.subscription_count_total,
    prom.memberbucks_transactions_total,
)
BALANCE_GAUGE = prom.memberbucks_balance_total


def _reset_gauges():
    for gauge in LABELLED_GAUGES:
        gauge.clear()
    # clear() only drops labelled children; it leaves an unlabelled value.
    BALANCE_GAUGE.set(0)


@pytest.fixture(autouse=True)
def fresh_gauges():
    """The gauges are module globals, so a value set by one test outlives it."""
    _reset_gauges()
    yield
    _reset_gauges()


@pytest.fixture
def metrics_client(api_client):
    """Authenticated as the Celery task is: an Api-Key header."""
    _, key = APIKey.objects.create_key(name="metrics")
    api_client.credentials(HTTP_AUTHORIZATION=f"Api-Key {key}")
    return api_client


@pytest.fixture
def bad_key_client(api_client):
    api_client.credentials(HTTP_AUTHORIZATION="Api-Key not-a-real-key")
    return api_client


def _store(name, data, age=timedelta(0)):
    return Metric.objects.create(
        name=name, data=data, creation_date=timezone.now() - age
    )


def _exported(sample, **labels):
    """The value Prometheus would scrape, or None if it was never set."""
    return REGISTRY.get_sample_value(sample, labels)


def _store_one_of_each():
    _store(
        Metric.MetricName.MEMBER_COUNT_TOTAL,
        [{"state": "active", "total": 5}, {"state": "inactive", "total": 2}],
    )
    _store(Metric.MetricName.MEMBER_COUNT_6_MONTHS, [{"state": "active", "total": 3}])
    _store(Metric.MetricName.MEMBER_COUNT_12_MONTHS, [{"state": "active", "total": 1}])
    _store(
        Metric.MetricName.SUBSCRIPTION_COUNT_TOTAL, [{"state": "active", "total": 4}]
    )
    _store(Metric.MetricName.MEMBERBUCKS_BALANCE_TOTAL, {"value": 123.45})
    _store(
        Metric.MetricName.MEMBERBUCKS_TRANSACTIONS_TOTAL,
        [{"type": "stripe", "total": 50.0}, {"type": "bank", "total": 7.5}],
    )


@pytest.mark.parametrize("caller", ["metrics_client", "admin_client"])
def test_every_stored_metric_reaches_its_gauge(request, caller):
    _store_one_of_each()

    response = request.getfixturevalue(caller).post(URL)

    assert response.status_code == 200
    assert _exported("mm_member_count_total", state="active") == 5
    assert _exported("mm_member_count_total", state="inactive") == 2
    assert _exported("member_count_6_months_total", state="active") == 3
    assert _exported("member_count_12_months_total", state="active") == 1
    assert _exported("mm_subscription_count_total", state="active") == 4
    assert _exported("mm_memberbucks_balance_total") == 123.45
    assert _exported("mm_memberbucks_transactions_total", type="stripe") == 50.0
    assert _exported("mm_memberbucks_transactions_total", type="bank") == 7.5


def test_only_the_newest_row_of_a_metric_is_pushed(metrics_client):
    _store(
        Metric.MetricName.MEMBER_COUNT_TOTAL,
        [{"state": "active", "total": 99}, {"state": "noob", "total": 4}],
        age=timedelta(days=1),
    )
    _store(Metric.MetricName.MEMBER_COUNT_TOTAL, [{"state": "active", "total": 7}])
    _store(
        Metric.MetricName.MEMBERBUCKS_BALANCE_TOTAL,
        {"value": 10.0},
        age=timedelta(days=1),
    )
    _store(Metric.MetricName.MEMBERBUCKS_BALANCE_TOTAL, {"value": 20.0})

    assert metrics_client.post(URL).status_code == 200

    assert _exported("mm_member_count_total", state="active") == 7
    assert _exported("mm_member_count_total", state="noob") is None
    assert _exported("mm_memberbucks_balance_total") == 20.0


def test_nothing_is_pushed_when_no_metrics_are_stored(metrics_client):
    assert metrics_client.post(URL).status_code == 200

    assert _exported("mm_member_count_total", state="active") is None


def test_a_metric_with_no_gauge_is_logged_and_the_rest_still_pushed(
    metrics_client, monkeypatch, caplog
):
    monkeypatch.delattr(prom, "member_count_total")
    _store(Metric.MetricName.MEMBER_COUNT_TOTAL, [{"state": "active", "total": 5}])
    _store(
        Metric.MetricName.SUBSCRIPTION_COUNT_TOTAL, [{"state": "active", "total": 4}]
    )

    with caplog.at_level(logging.ERROR, logger="metrics"):
        response = metrics_client.post(URL)

    assert response.status_code == 200
    assert [r.getMessage() for r in caplog.records] == [
        "Prometheus metric member_count_total not found."
    ]
    assert _exported("mm_member_count_total", state="active") is None
    assert _exported("mm_subscription_count_total", state="active") == 4


@pytest.mark.parametrize(
    "caller, status",
    [("api_client", 401), ("bad_key_client", 401), ("authed_client", 403)],
)
def test_only_admins_and_api_keys_can_push(request, caller, status):
    client = request.getfixturevalue(caller)
    _store(Metric.MetricName.MEMBER_COUNT_TOTAL, [{"state": "active", "total": 5}])

    assert client.post(URL).status_code == status
    assert _exported("mm_member_count_total", state="active") is None
