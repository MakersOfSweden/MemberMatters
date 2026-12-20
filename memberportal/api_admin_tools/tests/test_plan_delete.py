"""A plan or tier that members are on, or have been on, can't be deleted: the
subscription history refers to it. The admin is told so, with a 409."""

import pytest

from api_admin_tools.models import MemberTier, PaymentPlan
from profile.models import Profile
from subscriptions import records
from subscriptions.transitions import Event
from tests.factories import PaymentPlanFactory, ProfileFactory

pytestmark = pytest.mark.django_db


def with_history(plan):
    """A member who subscribed to `plan`, and whose subscription has ended."""
    member = ProfileFactory()
    records.start(
        Profile.objects.select_for_update().get(pk=member.pk),
        external_ref="sub_1",
        plan=plan,
        billing_method="card",
        status="active",
    )
    records.end(Profile.objects.select_for_update().get(pk=member.pk), Event.ENDED)


def test_an_unused_plan_is_deleted(admin_client):
    plan = PaymentPlanFactory()

    response = admin_client.delete(f"/api/admin/plans/{plan.pk}/")

    assert response.status_code == 200
    assert not PaymentPlan.objects.filter(pk=plan.pk).exists()


def test_a_plan_a_member_is_on_is_kept(admin_client):
    plan = PaymentPlanFactory()
    ProfileFactory(
        membership_plan=plan,
        stripe_subscription_id="sub_1",
        subscription_status="active",
    )

    response = admin_client.delete(f"/api/admin/plans/{plan.pk}/")

    assert response.status_code == 409
    assert PaymentPlan.objects.filter(pk=plan.pk).exists()


def test_a_plan_with_history_is_kept(admin_client):
    plan = PaymentPlanFactory()
    with_history(plan)

    response = admin_client.delete(f"/api/admin/plans/{plan.pk}/")

    assert response.status_code == 409
    assert PaymentPlan.objects.filter(pk=plan.pk).exists()


def test_a_tier_whose_plan_has_history_is_kept(admin_client):
    plan = PaymentPlanFactory()
    with_history(plan)

    response = admin_client.delete(f"/api/admin/tiers/{plan.member_tier_id}/")

    assert response.status_code == 409
    assert MemberTier.objects.filter(pk=plan.member_tier_id).exists()
    assert PaymentPlan.objects.filter(pk=plan.pk).exists()
