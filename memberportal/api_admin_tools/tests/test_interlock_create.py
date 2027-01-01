"""Admins adding an interlock from the web UI rather than the Django admin."""

import pytest
from django.db import IntegrityError
from django.urls import reverse

from access.models import Interlock
from tests.factories import DoorFactory, InterlockFactory

pytestmark = pytest.mark.django_db


def create(client, **body):
    return client.post(reverse("Interlocks"), body, format="json")


def test_an_admin_creates_an_interlock(admin_client):
    response = create(
        admin_client,
        name="Laser Cutter",
        description="Back room",
        ipAddress="10.0.0.5",
    )

    assert response.status_code == 201
    interlock = Interlock.objects.get(name="Laser Cutter")
    assert response.json() == {"id": interlock.id}
    assert interlock.description == "Back room"
    assert interlock.ip_address == "10.0.0.5"


def test_it_starts_unbound_and_without_default_access(admin_client):
    # Devices commission themselves by serial number when they first connect,
    # so a web-created interlock has none until one is bound in Django admin.
    create(admin_client, name="Lathe")

    interlock = Interlock.objects.get(name="Lathe")
    assert interlock.serial_number is None
    assert interlock.all_members is False
    assert interlock.authorised is False


def test_it_can_be_bound_to_a_device_up_front(admin_client):
    # Given the serial number, the device finds this interlock when it first
    # connects instead of commissioning a new one.
    response = create(admin_client, name="Bandsaw", serialNumber="ESP-0042")

    assert response.status_code == 201
    assert Interlock.objects.get(name="Bandsaw").serial_number == "ESP-0042"


def test_a_serial_number_another_device_has_is_refused(admin_client):
    # Serial numbers are unique across doors, interlocks and other devices.
    DoorFactory(serial_number="ESP-0042")

    response = create(admin_client, name="Bandsaw", serialNumber="ESP-0042")

    assert response.status_code == 400
    assert "serialNumber" in response.json()
    assert not Interlock.objects.exists()


def test_a_serial_number_longer_than_the_column_is_refused(admin_client):
    response = create(admin_client, name="Bandsaw", serialNumber="x" * 51)

    assert response.status_code == 400
    assert "serialNumber" in response.json()


def test_description_and_ip_address_are_optional(admin_client):
    response = create(
        admin_client, name="Bandsaw", description="", ipAddress="", serialNumber=""
    )

    assert response.status_code == 201
    interlock = Interlock.objects.get(name="Bandsaw")
    assert interlock.description == ""
    assert interlock.ip_address is None
    assert interlock.serial_number is None


def test_the_name_is_trimmed(admin_client):
    create(admin_client, name="  Drill press  ")

    assert Interlock.objects.filter(name="Drill press").exists()


@pytest.mark.parametrize("body", [{}, {"name": ""}, {"name": "   "}])
def test_a_name_is_required(admin_client, body):
    response = admin_client.post(reverse("Interlocks"), body, format="json")

    assert response.status_code == 400
    assert "name" in response.json()
    assert not Interlock.objects.exists()


def test_names_are_unique(admin_client):
    InterlockFactory(name="Laser Cutter")

    response = create(admin_client, name="Laser Cutter")

    assert response.status_code == 400
    assert "name" in response.json()
    assert Interlock.objects.count() == 1


def test_a_name_longer_than_the_column_is_refused(admin_client):
    response = create(admin_client, name="x" * 31)

    assert response.status_code == 400
    assert "name" in response.json()


def test_an_invalid_ip_address_is_refused(admin_client):
    # On Postgres the column is inet, so this would otherwise be a 500.
    response = create(admin_client, name="Mill", ipAddress="not-an-ip")

    assert response.status_code == 400
    assert "ipAddress" in response.json()
    assert not Interlock.objects.exists()


def test_the_new_interlock_is_listed(admin_client):
    create(admin_client, name="Listed Tool")

    names = [i["name"] for i in admin_client.get(reverse("Interlocks")).json()]

    assert "Listed Tool" in names


@pytest.mark.parametrize(
    "change", [{"maintenanceLockout": True}, {"defaultAccess": True}]
)
def test_a_new_interlock_can_be_edited_before_a_device_is_bound(
    admin_client, device_commands, change
):
    # With no serial number there is no device to tell, so the change is just
    # saved rather than failing on a message to nowhere.
    create(admin_client, name="Lathe")
    interlock = Interlock.objects.get(name="Lathe")
    body = {
        "name": "Lathe",
        "description": "",
        "ipAddress": None,
        "defaultAccess": False,
        "maintenanceLockout": False,
        "playThemeOnSwipe": False,
        "exemptFromSignin": False,
        "hiddenToMembers": False,
        **change,
    }

    response = admin_client.put(
        reverse("Interlocks", args=[interlock.id]), body, format="json"
    )

    assert response.status_code == 200
    interlock.refresh_from_db()
    assert interlock.locked_out == body["maintenanceLockout"]
    assert interlock.all_members == body["defaultAccess"]
    assert device_commands == []


def test_losing_a_race_for_the_name_or_serial_number_is_a_400(
    admin_client, monkeypatch
):
    # Validation passed, but another admin (or a device commissioning itself)
    # took the name or serial number before the insert.
    from api_admin_tools import views

    def lost_the_race(self, **kwargs):
        raise IntegrityError("UNIQUE constraint failed")

    monkeypatch.setattr(views.InterlockCreateSerializer, "save", lost_the_race)

    response = create(admin_client, name="Bandsaw", serialNumber="ESP-0042")

    assert response.status_code == 400
    assert response.json()["non_field_errors"]


class TestEditingTheSerialNumber:
    """Binding an existing interlock to its device later, from the web UI."""

    def body(self, interlock, **changes):
        return {
            "name": interlock.name,
            "description": interlock.description,
            "ipAddress": interlock.ip_address,
            "defaultAccess": interlock.all_members,
            "maintenanceLockout": interlock.locked_out,
            "playThemeOnSwipe": interlock.play_theme,
            "exemptFromSignin": interlock.exempt_signin,
            "hiddenToMembers": interlock.hidden,
            **changes,
        }

    def put(self, client, interlock, **changes):
        return client.put(
            reverse("Interlocks", args=[interlock.id]),
            self.body(interlock, **changes),
            format="json",
        )

    def test_the_list_shows_each_serial_number(self, admin_client):
        InterlockFactory(serial_number="lathe-001")

        (entry,) = admin_client.get(reverse("Interlocks")).json()

        assert entry["serialNumber"] == "lathe-001"

    def test_an_interlock_added_without_one_can_be_given_one(self, admin_client):
        create(admin_client, name="Lathe")
        interlock = Interlock.objects.get(name="Lathe")

        response = self.put(admin_client, interlock, serialNumber=" lathe-001 ")

        assert response.status_code == 200
        interlock.refresh_from_db()
        assert interlock.serial_number == "lathe-001"

    def test_blanking_it_unbinds_the_interlock(self, admin_client):
        interlock = InterlockFactory(serial_number="lathe-001")

        self.put(admin_client, interlock, serialNumber="")

        interlock.refresh_from_db()
        assert interlock.serial_number is None

    def test_leaving_it_out_keeps_it(self, admin_client):
        # Callers that predate the field mustn't unbind a device by accident.
        interlock = InterlockFactory(serial_number="lathe-001")

        response = self.put(admin_client, interlock, description="Moved")

        assert response.status_code == 200
        interlock.refresh_from_db()
        assert interlock.serial_number == "lathe-001"

    def test_keeping_its_own_serial_number_is_fine(self, admin_client):
        interlock = InterlockFactory(serial_number="lathe-001")

        response = self.put(admin_client, interlock, serialNumber="lathe-001")

        assert response.status_code == 200

    @pytest.mark.parametrize("serial", ["door-001", "x" * 51])
    def test_a_taken_or_overlong_serial_number_is_refused(self, admin_client, serial):
        DoorFactory(serial_number="door-001")
        interlock = InterlockFactory(serial_number="lathe-001")

        response = self.put(
            admin_client, interlock, serialNumber=serial, description="Changed"
        )

        assert response.status_code == 400
        assert "serialNumber" in response.json()
        interlock.refresh_from_db()
        # Nothing is saved when the serial number is refused.
        assert interlock.serial_number == "lathe-001"
        assert interlock.description != "Changed"
