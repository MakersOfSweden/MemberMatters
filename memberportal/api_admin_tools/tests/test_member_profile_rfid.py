"""Admin member-profile PUT: how the RFID field is saved.

PUT api/admin/members/<id>/profile/ writes every editable profile field at
once, so a test of the RFID handling must send a full, otherwise-valid body.
`profile_body` builds one from the member's current values, and each test
overrides only the field it is about.
"""

import pytest
from django.urls import reverse

from access.models import Doors
from tests.factories import ProfileFactory

pytestmark = pytest.mark.django_db


def profile_body(profile, **overrides):
    body = {
        "email": profile.user.email,
        "firstName": profile.first_name,
        "lastName": profile.last_name,
        "rfidCard": profile.rfid,
        "phone": profile.phone,
        "screenName": profile.screen_name,
        "vehicleRegistrationPlate": profile.vehicle_registration_plate,
        "excludeFromEmailExport": profile.exclude_from_email_export,
    }
    body.update(overrides)
    return body


def put_profile(client, profile, **overrides):
    return client.put(
        reverse("MemberProfile", args=[profile.user.id]),
        profile_body(profile, **overrides),
        format="json",
    )


@pytest.fixture
def door_syncs(monkeypatch):
    """Record Doors.sync() calls instead of reaching the channel layer."""
    synced = []
    monkeypatch.setattr(Doors, "sync", lambda self, request=None: synced.append(self))
    return synced


class TestSavingTheTag:
    def test_a_non_admin_is_refused(self, authed_client, member):
        response = put_profile(authed_client, member, rfidCard="12345")

        assert response.status_code == 403
        member.refresh_from_db()
        assert member.rfid is None

    def test_a_new_tag_is_saved(self, admin_client, member):
        response = put_profile(admin_client, member, rfidCard="12345")

        assert response.status_code == 200
        member.refresh_from_db()
        assert member.rfid == "12345"

    def test_surrounding_whitespace_is_stripped(self, admin_client, member):
        put_profile(admin_client, member, rfidCard="  12345  ")

        member.refresh_from_db()
        assert member.rfid == "12345"

    @pytest.mark.parametrize("blank", ["", "   ", None])
    def test_a_blank_tag_is_stored_as_null(self, admin_client, blank):
        # NULLs don't collide on the unique constraint; "" would, as soon as a
        # second member was cleared.
        profile = ProfileFactory(with_rfid=True)

        response = put_profile(admin_client, profile, rfidCard=blank)

        assert response.status_code == 200
        profile.refresh_from_db()
        assert profile.rfid is None

    def test_doors_are_synced_when_the_tag_changes(
        self, admin_client, door_syncs, member
    ):
        door = Doors.objects.create(name="Front", all_members=True)
        member.doors.add(door)

        put_profile(admin_client, member, rfidCard="12345")

        assert door_syncs == [door]

    def test_doors_are_not_synced_when_the_tag_is_unchanged(
        self, admin_client, door_syncs
    ):
        profile = ProfileFactory(with_rfid=True)
        profile.doors.add(Doors.objects.create(name="Front", all_members=True))

        put_profile(admin_client, profile, firstName="Renamed")

        assert door_syncs == []


class TestOtherCollisions:
    """The non-RFID 409s the same handler returns, pinned so the RFID work
    can't steal their messages."""

    def test_an_email_held_by_another_account_is_a_409(self, admin_client, member):
        other = ProfileFactory()

        response = put_profile(admin_client, member, email=other.user.email)

        assert response.status_code == 409
        assert response.json() == {"message": "error.accountAlreadyExists"}

    def test_a_screen_name_held_by_another_member_is_a_409(self, admin_client, member):
        other = ProfileFactory()

        response = put_profile(
            admin_client, member, screenName=other.screen_name.upper()
        )

        assert response.status_code == 409
        assert response.json() == {"message": "error.screenNameAlreadyExists"}
