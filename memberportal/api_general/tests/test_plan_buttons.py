"""The member's profile says whether each plan-page button works, from the
transition table, so a refused one is explained before the member taps it."""

import pytest

from tests.factories import PaymentPlanFactory, ProfileFactory

pytestmark = pytest.mark.django_db


def plan_buttons(api_client, profile):
    api_client.force_authenticate(user=profile.user)
    return api_client.get("/api/profile/").data["financial"]["planButtons"]


def test_a_subscribed_member_can_cancel(api_client):
    profile = ProfileFactory(
        state="active",
        membership_plan=PaymentPlanFactory(),
        stripe_subscription_id="sub_1",
        subscription_status="active",
    )

    buttons = plan_buttons(api_client, profile)

    assert buttons["cancel"] == "allowed"


def test_resuming_without_a_stripe_id_is_refused(api_client):
    profile = ProfileFactory(
        state="active",
        membership_plan=PaymentPlanFactory(),
        stripe_subscription_id=None,
        subscription_status="cancelling",
    )

    buttons = plan_buttons(api_client, profile)

    assert buttons["resume"] == "refused"


def test_a_member_made_by_hand_has_nothing_to_resume(api_client):
    profile = ProfileFactory(state="active")

    buttons = plan_buttons(api_client, profile)

    assert buttons == {
        "cancel": "no_subscription",
        "resume": "no_subscription",
        "signUp": "allowed",
    }
