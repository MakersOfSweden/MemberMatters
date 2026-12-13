"""Ticking 'Exempt from site sign in' on a door or interlock has to reach the
device: it changes which tags the device accepts."""

import pytest
from django.urls import reverse

from tests.factories import DoorFactory, InterlockFactory

pytestmark = pytest.mark.django_db


def body(device, **changes):
    return {
        "name": device.name,
        "description": device.description,
        "ipAddress": device.ip_address,
        "serialNumber": device.serial_number,
        "defaultAccess": device.all_members,
        "maintenanceLockout": device.locked_out,
        "playThemeOnSwipe": device.play_theme,
        "postDiscordOnSwipe": device.post_to_discord,
        "postSlackOnSwipe": device.post_to_slack,
        "exemptFromSignin": device.exempt_signin,
        "hiddenToMembers": device.hidden,
        **changes,
    }


@pytest.mark.parametrize(
    "factory, url_name", [(DoorFactory, "Doors"), (InterlockFactory, "Interlocks")]
)
@pytest.mark.parametrize("exempt", [True, False])
def test_changing_only_the_exemption_resyncs_the_device(
    admin_client, device_commands, factory, url_name, exempt
):
    device = factory(exempt_signin=not exempt)

    response = admin_client.put(
        reverse(url_name, args=[device.id]),
        body(device, exemptFromSignin=exempt),
        format="json",
    )

    assert response.status_code == 200
    assert (device.serial_number, {"type": "sync_users"}) in device_commands
    assert (device.serial_number, {"type": "update_device_object"}) in device_commands


@pytest.mark.parametrize(
    "factory, url_name", [(DoorFactory, "Doors"), (InterlockFactory, "Interlocks")]
)
def test_renaming_a_device_does_not_resync_it(
    admin_client, device_commands, factory, url_name
):
    device = factory()

    admin_client.put(
        reverse(url_name, args=[device.id]),
        body(device, name="Renamed"),
        format="json",
    )

    assert device_commands == []
