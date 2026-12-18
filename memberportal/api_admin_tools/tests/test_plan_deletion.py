"""Deleting payment plans and tiers once members have subscribed to them.

Ended subscriptions are kept as history (D1), and that history must not stop
an admin from removing a plan or tier nobody is on any more."""

import pytest

from api_admin_tools.models import MemberTier, PaymentPlan
from profile.models import Profile
from subscriptions import records
from subscriptions.transitions import Event
from tests.factories import PaymentPlanFactory, ProfileFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin_client(api_client):
    api_client.force_authenticate(user=ProfileFactory(user__staff_user=True).user)
    # Report a server error as a response, the way an admin sees it.
    api_client.raise_request_exception = False
    return api_client


def subscribe_and_end(plan):
    member = ProfileFactory(
        membership_plan=plan,
        stripe_subscription_id="sub_1",
        subscription_status="active",
    )
    records.end(Profile.objects.select_for_update().get(pk=member.pk), Event.ENDED)
    return member


def test_a_plan_never_subscribed_to_can_be_deleted(admin_client):
    plan = PaymentPlanFactory()

    response = admin_client.delete(f"/api/admin/plans/{plan.pk}/")

    assert response.status_code == 200
    assert not PaymentPlan.objects.filter(pk=plan.pk).exists()


def test_a_plan_with_only_ended_subscriptions_can_be_deleted(admin_client):
    plan = PaymentPlanFactory()
    subscribe_and_end(plan)

    response = admin_client.delete(f"/api/admin/plans/{plan.pk}/")

    assert response.status_code == 200
    assert not PaymentPlan.objects.filter(pk=plan.pk).exists()


def test_a_tier_whose_plans_have_only_ended_subscriptions_can_be_deleted(
    admin_client,
):
    plan = PaymentPlanFactory()
    subscribe_and_end(plan)

    response = admin_client.delete(f"/api/admin/tiers/{plan.member_tier_id}/")

    assert response.status_code == 200
    assert not MemberTier.objects.filter(pk=plan.member_tier_id).exists()
