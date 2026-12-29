"""Admin member-profile PUT: how the RFID field is saved.

PUT api/admin/members/<id>/profile/ writes every editable profile field at
once, so a test of the RFID handling must send a full, otherwise-valid body.
`profile_body` builds one from the member's current values, and each test
overrides only the field it is about.
"""

import pytest
from django.db import IntegrityError
from django.urls import reverse

from access.models import Doors
from profile.models import Profile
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


class TestRfidCollisions:
    """A tag held by another member is refused with a 409 that says so and
    names the holder, so the admin can go and find them. Admin-only view, so
    the name is not a disclosure."""

    def test_a_tag_held_by_another_member_is_refused_naming_them(
        self, admin_client, member
    ):
        ProfileFactory(rfid="12345", first_name="Ada", last_name="Lovelace")

        response = put_profile(admin_client, member, rfidCard="12345")

        assert response.status_code == 409
        assert response.json() == {
            "message": "validation.rfidAlreadyInUse",
            "usedBy": "Ada Lovelace",
        }
        member.refresh_from_db()
        assert member.rfid is None

    def test_a_holder_with_no_name_gets_the_nameless_message(
        self, admin_client, member
    ):
        ProfileFactory(rfid="12345", first_name="", last_name="")

        response = put_profile(admin_client, member, rfidCard="12345")

        assert response.status_code == 409
        assert response.json() == {"message": "validation.rfidAlreadyInUseNoName"}

    def test_the_match_is_on_the_stripped_tag(self, admin_client, member):
        ProfileFactory(rfid="12345")

        response = put_profile(admin_client, member, rfidCard=" 12345 ")

        assert response.status_code == 409

    def test_keeping_your_own_tag_is_not_a_collision(self, admin_client):
        profile = ProfileFactory(with_rfid=True)

        response = put_profile(admin_client, profile, firstName="Renamed")

        assert response.status_code == 200

    def test_losing_the_race_to_another_rfid_save_names_the_holder(
        self, admin_client, member, monkeypatch
    ):
        # Another request commits the same tag between this request's
        # pre-check and its save: the pre-check sees no holder, then the
        # unique constraint fires.
        from api_admin_tools import views

        ProfileFactory(rfid="12345", first_name="Ada", last_name="Lovelace")
        real_holder = views._rfid_holder
        calls = []

        def pre_check_misses(rfid, exclude_user_id):
            calls.append(rfid)
            return None if len(calls) == 1 else real_holder(rfid, exclude_user_id)

        monkeypatch.setattr(views, "_rfid_holder", pre_check_misses)

        def collide(self, *args, **kwargs):
            raise IntegrityError("UNIQUE constraint failed: profile_profile.rfid")

        monkeypatch.setattr(Profile, "save", collide)

        response = put_profile(admin_client, member, rfidCard="12345")

        assert response.status_code == 409
        assert response.json() == {
            "message": "validation.rfidAlreadyInUse",
            "usedBy": "Ada Lovelace",
        }

    def test_losing_the_race_to_a_tag_that_is_free_again_names_nobody(
        self, admin_client, member, monkeypatch
    ):
        # The tag was taken when it was saved, but its holder has given it up
        # by the time the message is built.
        def collide(self, *args, **kwargs):
            raise IntegrityError("UNIQUE constraint failed: profile_profile.rfid")

        monkeypatch.setattr(Profile, "save", collide)

        response = put_profile(admin_client, member, rfidCard="12345")

        assert response.status_code == 409
        assert response.json() == {"message": "validation.rfidAlreadyInUseNoName"}

    def test_losing_the_race_for_a_screen_name_still_says_so(
        self, admin_client, member, monkeypatch
    ):
        # The case-insensitive unique index fires after the pre-check. The tag
        # changes in the same save, and isn't blamed for it.
        def collide(self, *args, **kwargs):
            raise IntegrityError("UNIQUE constraint failed: screen_name")

        monkeypatch.setattr(Profile, "save", collide)

        response = put_profile(
            admin_client, member, rfidCard="12345", screenName="taken-just-now"
        )

        assert response.status_code == 409
        assert response.json() == {"message": "error.screenNameAlreadyExists"}


class TestTagFormat:
    def test_any_format_is_saved_by_default(self, admin_client, member):
        response = put_profile(admin_client, member, rfidCard="04A1B2C3D4E5")

        assert response.status_code == 200
        member.refresh_from_db()
        assert member.rfid == "04A1B2C3D4E5"

    @pytest.mark.override_config(RFID_NUMERIC_ONLY=True)
    def test_a_non_numeric_tag_is_refused(self, admin_client, member):
        response = put_profile(admin_client, member, rfidCard="04A1B2")

        assert response.status_code == 400
        assert response.json() == {"message": "validation.rfidMustBeNumeric"}
        member.refresh_from_db()
        assert member.rfid is None

    @pytest.mark.override_config(RFID_NUMERIC_ONLY=True, RFID_MAX_LENGTH=8)
    def test_a_tag_over_the_length_cap_is_refused(self, admin_client, member):
        response = put_profile(admin_client, member, rfidCard="123456789")

        assert response.status_code == 400
        assert response.json() == {
            "message": "validation.rfidTooLong",
            "maxLength": 8,
        }
        member.refresh_from_db()
        assert member.rfid is None

    @pytest.mark.override_config(RFID_MAX_LENGTH=14)
    def test_a_length_cap_alone_accepts_hex_within_it(self, admin_client, member):
        response = put_profile(admin_client, member, rfidCard="04A1B2C3D4E5F6")

        assert response.status_code == 200

    @pytest.mark.override_config(RFID_MAX_LENGTH=14)
    def test_a_length_cap_alone_refuses_a_longer_tag(self, admin_client, member):
        response = put_profile(admin_client, member, rfidCard="04A1B2C3D4E5F6A")

        assert response.status_code == 400
        assert response.json()["maxLength"] == 14

    def test_a_tag_longer_than_the_column_is_refused_by_default(
        self, admin_client, member
    ):
        # Without this, Postgres raised a DataError (a 500) on save.
        response = put_profile(admin_client, member, rfidCard="1" * 21)

        assert response.status_code == 400
        assert response.json() == {
            "message": "validation.rfidTooLong",
            "maxLength": 20,
        }

    @pytest.mark.override_config(RFID_NUMERIC_ONLY=True)
    def test_a_conforming_tag_is_saved(self, admin_client, member):
        response = put_profile(admin_client, member, rfidCard=" 12345678 ")

        assert response.status_code == 200
        member.refresh_from_db()
        assert member.rfid == "12345678"

    @pytest.mark.override_config(RFID_NUMERIC_ONLY=True)
    def test_a_tag_can_still_be_cleared(self, admin_client):
        profile = ProfileFactory(rfid="NA")

        response = put_profile(admin_client, profile, rfidCard="")

        assert response.status_code == 200
        profile.refresh_from_db()
        assert profile.rfid is None

    @pytest.mark.override_config(RFID_NUMERIC_ONLY=True)
    def test_an_unchanged_legacy_tag_does_not_block_other_edits(self, admin_client):
        # Turning the flag on mustn't make every member with an old tag
        # uneditable until someone fixes their tag first.
        profile = ProfileFactory(rfid="04A1B2")

        response = put_profile(admin_client, profile, firstName="Renamed")

        assert response.status_code == 200
        profile.refresh_from_db()
        assert profile.first_name == "Renamed"

    @pytest.mark.override_config(RFID_NUMERIC_ONLY=True)
    def test_the_format_is_checked_before_collisions(self, admin_client, member):
        ProfileFactory(rfid="NA")

        response = put_profile(admin_client, member, rfidCard="NA")

        assert response.status_code == 400
        assert response.json() == {"message": "validation.rfidMustBeNumeric"}
