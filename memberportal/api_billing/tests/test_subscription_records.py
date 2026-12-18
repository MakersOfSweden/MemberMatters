"""Plan changes write a Subscription row as well as the Profile columns: a
member signing up, resuming or cancelling, an admin cancelling, and Stripe's
webhooks, by each path. Each is refused where the transition table says so."""

from types import SimpleNamespace

import pytest

from api_billing.views import PaymentPlanSignup
from profile.models import Profile
from subscriptions.models import Subscription
from tests.factories import PaymentPlanFactory, ProfileFactory

from .conftest import CUSTOMER_ID, SUBSCRIPTION_ID, build_event, build_invoice

pytestmark = pytest.mark.django_db


@pytest.fixture
def stripe_creates(monkeypatch):
    def create_subscription(self, request, plan, billing_method, *args):
        return SimpleNamespace(id="sub_new", status="active"), None

    monkeypatch.setattr(PaymentPlanSignup, "create_subscription", create_subscription)


@pytest.fixture
def stripe_must_not_create(monkeypatch):
    def create_subscription(self, *args):
        raise AssertionError("A refused request created a Stripe subscription.")

    monkeypatch.setattr(PaymentPlanSignup, "create_subscription", create_subscription)


@pytest.fixture
def stripe_modifies(monkeypatch):
    monkeypatch.setattr(
        "stripe.Subscription.modify",
        lambda subscription_id, cancel_at_period_end: SimpleNamespace(
            cancel_at_period_end=cancel_at_period_end
        ),
    )


def member(**columns):
    columns.setdefault("stripe_subscription_id", SUBSCRIPTION_ID)
    return ProfileFactory(membership_plan=PaymentPlanFactory(), **columns)


def post(api_client, profile, path):
    api_client.force_authenticate(user=profile.user)
    return api_client.post(path, format="json")


def current(profile):
    return Profile.objects.get(pk=profile.pk).current_subscription


def test_signing_up_starts_a_subscription(api_client, stripe_creates):
    plan = PaymentPlanFactory()
    profile = ProfileFactory()

    response = post(api_client, profile, f"/api/billing/plans/{plan.pk}/signup/")

    assert response.data["success"] is True
    started = current(profile)
    assert started.external_ref == "sub_new"
    assert started.plan == plan
    assert started.billing_method == "card"
    assert started.legacy_status == "active"
    assert started.started_at is not None


def test_signing_up_beside_a_leftover_subscription_is_refused(
    api_client, stripe_must_not_create
):
    # Columns saying inactive but still naming a Stripe subscription, which
    # Stripe may still be charging.
    profile = ProfileFactory(stripe_subscription_id="sub_old")
    plan = PaymentPlanFactory()

    response = post(api_client, profile, f"/api/billing/plans/{plan.pk}/signup/")

    assert response.status_code == 409
    assert response.data["message"] == "paymentPlans.billingDetailsMismatch"
    assert current(profile).external_ref == "sub_old"


def test_a_refused_signup_says_why(api_client, stripe_must_not_create):
    profile = ProfileFactory(stripe_subscription_id="sub_old")
    plan = PaymentPlanFactory()

    response = post(api_client, profile, f"/api/billing/plans/{plan.pk}/signup/")

    assert response.status_code == 409
    assert response.data.get("message")


@pytest.mark.parametrize(
    "columns",
    [
        # Ended: only a cancelling subscription can be resumed.
        {"stripe_subscription_id": None, "subscription_status": "inactive"},
        {"subscription_status": "inactive"},
        # Cancelling, but with no Stripe subscription to resume.
        {"stripe_subscription_id": None, "subscription_status": "cancelling"},
    ],
)
def test_resuming_anything_but_a_cancelling_subscription_is_refused(
    api_client, stripe_must_not_create, columns
):
    profile = member(**columns)
    before = current(profile)

    response = post(api_client, profile, "/api/billing/myplan/resume/")

    assert response.status_code == 409
    assert current(profile) == before
    assert Profile.objects.get(pk=profile.pk).subscription_status == (
        columns["subscription_status"]
    )


def test_resuming_a_cancelling_plan_reactivates_it(api_client, stripe_modifies):
    profile = member(subscription_status="cancelling")

    response = post(api_client, profile, "/api/billing/myplan/resume/")

    assert response.data["success"] is True
    assert current(profile).state == Subscription.State.ACTIVE


def test_cancelling_a_pending_signup_ends_it(api_client, stripe_api):
    profile = member(subscription_status="pending", billing_method="invoice")
    subscription = current(profile)

    response = post(api_client, profile, "/api/billing/myplan/cancel/")

    assert response.data["success"] is True
    assert current(profile) is None
    subscription.refresh_from_db()
    assert subscription.state == Subscription.State.CANCELLED


def test_cancelling_an_active_plan_marks_it_cancelling(api_client, stripe_modifies):
    profile = member(subscription_status="active")

    response = post(api_client, profile, "/api/billing/myplan/cancel/")

    assert response.data["success"] is True
    assert current(profile).state == Subscription.State.CANCELLING


def test_cancelling_a_leftover_subscription_starts_a_cancelling_one(
    api_client, stripe_modifies
):
    profile = member(subscription_status="inactive")
    leftover = current(profile)

    response = post(api_client, profile, "/api/billing/myplan/cancel/")

    assert response.data["success"] is True
    cancelling = current(profile)
    assert cancelling != leftover
    assert cancelling.state == Subscription.State.CANCELLING
    assert cancelling.external_ref == SUBSCRIPTION_ID
    leftover.refresh_from_db()
    assert leftover.state == Subscription.State.CANCELLED


def test_cancelling_without_a_stripe_id_is_refused(api_client, stripe_modifies):
    profile = member(subscription_status="active", stripe_subscription_id=None)

    response = post(api_client, profile, "/api/billing/myplan/cancel/")

    assert response.status_code == 409
    assert current(profile).state == Subscription.State.ACTIVE


def admin_cancels(api_client, profile, timing):
    api_client.force_authenticate(user=ProfileFactory(user__staff_user=True).user)
    return api_client.post(
        f"/api/admin/members/{profile.user.id}/cancel-membership/",
        {"timing": timing},
        format="json",
    )


def test_an_admin_cancelling_at_period_end_marks_it_cancelling(
    api_client, stripe_modifies
):
    profile = member(subscription_status="active")

    response = admin_cancels(api_client, profile, "at_period_end")

    assert response.data["success"] is True
    assert current(profile).state == Subscription.State.CANCELLING


@pytest.mark.parametrize("timing", ["at_period_end", "immediately"])
def test_an_admin_cancel_without_a_stripe_id_only_deactivates(
    api_client, monkeypatch, timing
):
    for method in ("modify", "delete"):
        monkeypatch.setattr(
            f"stripe.Subscription.{method}",
            lambda *args, **kwargs: pytest.fail("Stripe was called."),
        )
    profile = member(
        state="active", subscription_status="active", stripe_subscription_id=None
    )
    subscription = current(profile)
    columns = (profile.membership_plan_id, None, "active")

    response = admin_cancels(api_client, profile, timing)

    assert response.data["success"] is True
    stored = Profile.objects.get(pk=profile.pk)
    assert stored.state == "inactive"
    assert (
        stored.membership_plan_id,
        stored.stripe_subscription_id,
        stored.subscription_status,
    ) == columns
    assert stored.current_subscription == subscription
    subscription.refresh_from_db()
    assert subscription.state == Subscription.State.ACTIVE
    assert subscription.version == 1


def test_an_admin_cancel_with_no_subscription_deactivates(api_client):
    profile = ProfileFactory(state="active")

    response = admin_cancels(api_client, profile, "immediately")

    assert response.data["success"] is True
    assert Profile.objects.get(pk=profile.pk).state == "inactive"


def test_an_admin_cancelling_immediately_ends_it(api_client, stripe_api):
    profile = member(subscription_status="active")
    subscription = current(profile)

    response = admin_cancels(api_client, profile, "immediately")

    assert response.data["success"] is True
    assert current(profile) is None
    subscription.refresh_from_db()
    assert subscription.state == Subscription.State.CANCELLED


def test_a_payment_repairs_a_drifted_status(post_webhook, stripe_event):
    profile = member(subscription_status="inactive", stripe_customer_id=CUSTOMER_ID)
    leftover = current(profile)
    stripe_event(event=build_event("invoice.paid", build_invoice()))

    post_webhook()

    # A cancelled subscription is never live again: a new one takes its place.
    repaired = current(profile)
    assert repaired != leftover
    assert repaired.legacy_status == "active"
    assert repaired.state == Subscription.State.ACTIVE
    assert repaired.external_ref == SUBSCRIPTION_ID
    leftover.refresh_from_db()
    assert leftover.state == Subscription.State.CANCELLED


def test_a_deleted_subscription_ends_it(post_webhook, stripe_event, stripe_api):
    profile = member(subscription_status="active", stripe_customer_id=CUSTOMER_ID)
    subscription = current(profile)
    stripe_event(
        event=build_event(
            "customer.subscription.deleted",
            {"id": SUBSCRIPTION_ID, "customer": CUSTOMER_ID},
        )
    )

    post_webhook()

    assert current(profile) is None
    subscription.refresh_from_db()
    assert subscription.state == Subscription.State.CANCELLED
