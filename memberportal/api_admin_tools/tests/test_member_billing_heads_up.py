"""The admin member list carries what Make Member and Cancel membership warn
about (D16)."""

import pytest

from tests.factories import PaymentPlanFactory, ProfileFactory

pytestmark = pytest.mark.django_db


def listed(admin_client, profile):
    response = admin_client.get("/api/admin/members/")
    [member] = [m for m in response.data if m["id"] == profile.user.id]
    return member


def test_warns_about_inactive_columns_naming_a_subscription(admin_client):
    profile = ProfileFactory(
        membership_plan=PaymentPlanFactory(),
        stripe_subscription_id="sub_1",
        subscription_status="inactive",
    )

    member = listed(admin_client, profile)

    assert member["billingHeadsUp"] == "inactive_with_stripe_subscription"


def test_a_member_who_never_subscribed_has_no_warning(admin_client):
    profile = ProfileFactory(stripe_subscription_id="")

    member = listed(admin_client, profile)

    assert member["billingHeadsUp"] is None
