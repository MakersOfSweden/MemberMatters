"""Profile writes touch only the columns they change.

Stripe webhooks lock the row and write `membership_plan`,
`stripe_subscription_id` and `subscription_status`. Code that loaded the
profile before such a write committed must not put those columns back when it
saves.
"""

import pytest

from memberbucks.models import MemberBucks
from profile.models import Profile
from tests.factories import (
    DoorFactory,
    InterlockFactory,
    PaymentPlanFactory,
    ProfileFactory,
)
from tests.helpers import assert_webhook_write_survives

pytestmark = pytest.mark.django_db


def door_swipe(profile):
    DoorFactory().log_access(profile.user_id)


def interlock_swipe(profile):
    InterlockFactory().log_access(profile.user)


def memberbucks_transaction(profile):
    MemberBucks.objects.create(
        user=profile.user, amount=5, transaction_type="cash", description="Top-up"
    )


SAVE_PATHS = [
    pytest.param(door_swipe, "last_seen", id="door swipe"),
    pytest.param(interlock_swipe, "last_seen", id="interlock swipe"),
    pytest.param(memberbucks_transaction, "memberbucks_balance", id="memberbucks"),
    pytest.param(
        Profile.generate_digital_id_token, "digital_id_token", id="digital id"
    ),
    pytest.param(Profile.set_account_only, "state", id="account only"),
]

DEVICES = [
    pytest.param(DoorFactory, "doors", id="door"),
    pytest.param(InterlockFactory, "interlocks", id="interlock"),
]


@pytest.fixture
def subscriber():
    return ProfileFactory(
        active=True,
        subscription_active=True,
        membership_plan=PaymentPlanFactory(),
        stripe_subscription_id="sub_old",
    )


@pytest.mark.parametrize("save_through, own_column", SAVE_PATHS)
def test_a_save_keeps_a_webhook_write_made_after_the_profile_was_loaded(
    subscriber, save_through, own_column
):
    with assert_webhook_write_survives(subscriber):
        save_through(subscriber)


@pytest.mark.parametrize("save_through, own_column", SAVE_PATHS)
def test_the_path_still_writes_its_own_column(subscriber, save_through, own_column):
    before = getattr(Profile.objects.get(pk=subscriber.pk), own_column)

    save_through(subscriber)

    assert getattr(Profile.objects.get(pk=subscriber.pk), own_column) != before


@pytest.mark.parametrize("factory, kind", DEVICES)
def test_granting_and_revoking_access_keeps_a_webhook_write(
    admin_client, subscriber, factory, kind
):
    device = factory()
    base = f"/api/access/{kind}/{device.id}"
    access = getattr(subscriber, kind)

    with assert_webhook_write_survives(subscriber):
        response = admin_client.put(f"{base}/authorise/{subscriber.user_id}/")
    assert response.status_code == 200
    assert access.filter(pk=device.pk).exists()

    with assert_webhook_write_survives(subscriber):
        response = admin_client.put(f"{base}/revoke/{subscriber.user_id}/")
    assert response.status_code == 200
    assert not access.filter(pk=device.pk).exists()


@pytest.mark.parametrize("factory, kind", DEVICES)
def test_turning_default_access_on_and_off_keeps_a_webhook_write(
    admin_client, subscriber, factory, kind
):
    device = factory()
    body = {
        "name": device.name,
        "description": device.description,
        "serialNumber": device.serial_number,
        "maintenanceLockout": False,
        "playThemeOnSwipe": False,
        "postDiscordOnSwipe": False,
        "postSlackOnSwipe": False,
        "exemptFromSignin": False,
        "hiddenToMembers": False,
    }
    url = f"/api/admin/{kind}/{device.id}/"
    access = getattr(subscriber, kind)

    with assert_webhook_write_survives(subscriber):
        response = admin_client.put(url, {**body, "defaultAccess": True}, format="json")
    assert response.status_code == 200
    assert access.filter(pk=device.pk).exists()

    with assert_webhook_write_survives(subscriber):
        response = admin_client.put(
            url, {**body, "defaultAccess": False}, format="json"
        )
    assert response.status_code == 200
    assert not access.filter(pk=device.pk).exists()


def test_the_admin_profile_edit_writes_its_fields_and_keeps_a_webhook_write(
    admin_client, subscriber
):
    with assert_webhook_write_survives(subscriber):
        response = admin_client.put(
            f"/api/admin/members/{subscriber.user_id}/profile/",
            {
                "email": "renamed@example.com",
                "firstName": "Ada",
                "lastName": "Lovelace",
                "rfidCard": "12345678",
                "phone": "+61417999999",
                "screenName": "ada",
                "vehicleRegistrationPlate": "ABC123",
                "excludeFromEmailExport": True,
            },
            format="json",
        )

    assert response.status_code == 200
    stored = Profile.objects.select_related("user").get(pk=subscriber.pk)
    assert stored.user.email == "renamed@example.com"
    assert (stored.first_name, stored.last_name) == ("Ada", "Lovelace")
    assert stored.rfid == "12345678"
    assert stored.phone == "+61417999999"
    assert stored.screen_name == "ada"
    assert stored.vehicle_registration_plate == "ABC123"
    assert stored.exclude_from_email_export is True
