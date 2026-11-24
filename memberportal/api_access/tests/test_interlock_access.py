"""Granting, revoking and reporting a member's interlock access."""

import pytest
from django.urls import reverse

from access.models import Interlock
from tests.factories import InterlockFactory, ProfileFactory

pytestmark = pytest.mark.django_db


def authorise_url(interlock, profile):
    return reverse("AuthoriseInterlock", args=[interlock.id, profile.user.id])


def revoke_url(interlock, profile):
    return reverse("RevokeInterlock", args=[interlock.id, profile.user.id])


class TestAdminGrantsAndRevokes:
    def test_an_admin_grants_access_and_the_interlock_is_told(
        self, admin_client, device_commands
    ):
        interlock = InterlockFactory()
        member = ProfileFactory()

        response = admin_client.put(authorise_url(interlock, member))

        assert response.status_code == 200
        assert list(member.interlocks.all()) == [interlock]
        assert (interlock.serial_number, {"type": "sync_users"}) in device_commands

    def test_granting_twice_keeps_a_single_grant(self, admin_client):
        interlock = InterlockFactory()
        member = ProfileFactory()

        admin_client.put(authorise_url(interlock, member))
        admin_client.put(authorise_url(interlock, member))

        assert member.interlocks.count() == 1

    def test_an_admin_revokes_access_and_the_interlock_is_told(
        self, admin_client, device_commands
    ):
        interlock = InterlockFactory()
        member = ProfileFactory()
        member.interlocks.add(interlock)

        response = admin_client.put(revoke_url(interlock, member))

        assert response.status_code == 200
        assert not member.interlocks.exists()
        assert (interlock.serial_number, {"type": "sync_users"}) in device_commands

    def test_revoking_access_that_was_never_granted_is_harmless(self, admin_client):
        interlock = InterlockFactory()
        member = ProfileFactory()

        response = admin_client.put(revoke_url(interlock, member))

        assert response.status_code == 200
        assert not member.interlocks.exists()

    def test_revoking_one_interlock_keeps_the_others(self, admin_client):
        kept, revoked = InterlockFactory(), InterlockFactory()
        member = ProfileFactory()
        member.interlocks.add(kept, revoked)

        admin_client.put(revoke_url(revoked, member))

        assert list(member.interlocks.all()) == [kept]


class TestMembersCannotGrantOrRevoke:
    def test_a_member_cannot_grant(self, authed_client, member):
        interlock = InterlockFactory()

        response = authed_client.put(authorise_url(interlock, member))

        assert response.status_code == 403
        assert not member.interlocks.exists()

    def test_a_member_cannot_revoke(self, authed_client):
        interlock = InterlockFactory()
        other = ProfileFactory()
        other.interlocks.add(interlock)

        response = authed_client.put(revoke_url(interlock, other))

        assert response.status_code == 403
        assert list(other.interlocks.all()) == [interlock]

    def test_an_anonymous_caller_cannot_grant(self, api_client):
        interlock = InterlockFactory()
        member = ProfileFactory()

        response = api_client.put(authorise_url(interlock, member))

        assert response.status_code in (401, 403)
        assert not member.interlocks.exists()


class TestAccessPermissions:
    def test_a_member_sees_which_interlocks_they_may_use(self, authed_client, member):
        member.state = "active"
        member.save()
        allowed = InterlockFactory(name="Allowed")
        InterlockFactory(name="Denied")
        member.interlocks.add(allowed)

        response = authed_client.get(reverse("UserAccessPermissions"))

        access = {i["name"]: i["access"] for i in response.json()["interlocks"]}
        assert access == {"Allowed": True, "Denied": False}

    def test_an_inactive_member_has_no_access_until_activated(
        self, authed_client, member
    ):
        interlock = InterlockFactory()
        member.interlocks.add(interlock)

        response = authed_client.get(reverse("UserAccessPermissions"))

        assert [i["access"] for i in response.json()["interlocks"]] == [False]

    def test_an_admin_sees_a_members_grants_regardless_of_state(self, admin_client):
        member = ProfileFactory()
        interlock = InterlockFactory()
        member.interlocks.add(interlock)

        response = admin_client.get(reverse("MemberAccess", args=[member.user.id]))

        assert [i["access"] for i in response.json()["interlocks"]] == [True]

    def test_hidden_interlocks_are_left_out(self, authed_client):
        InterlockFactory(hidden=True)

        response = authed_client.get(reverse("UserAccessPermissions"))

        assert response.json()["interlocks"] == []

    def test_each_interlock_reports_its_state(self, admin_client):
        member = ProfileFactory()
        interlock = InterlockFactory(locked_out=True)
        member.interlocks.add(interlock)

        response = admin_client.get(reverse("MemberAccess", args=[member.user.id]))

        (entry,) = response.json()["interlocks"]
        assert entry["id"] == interlock.id
        assert entry["name"] == interlock.name
        assert entry["locked_out"] is True
        assert entry["offline"] is False


class TestDefaultAccess:
    """Ticking 'Members have access by default' on an interlock."""

    def put_interlock(self, client, interlock, **changes):
        body = {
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
        return client.put(
            reverse("Interlocks", args=[interlock.id]), body, format="json"
        )

    def test_turning_it_on_grants_every_member(self, admin_client, admin_member):
        interlock = InterlockFactory(all_members=False)
        member = ProfileFactory()

        response = self.put_interlock(admin_client, interlock, defaultAccess=True)

        assert response.status_code == 200
        assert list(member.interlocks.all()) == [interlock]
        assert list(admin_member.interlocks.all()) == [interlock]

    def test_turning_it_off_revokes_every_member(self, admin_client):
        interlock = InterlockFactory(all_members=True)
        member = ProfileFactory()
        member.interlocks.add(interlock)

        self.put_interlock(admin_client, interlock, defaultAccess=False)

        assert not member.interlocks.exists()


class TestAdminInterlockList:
    def test_the_list_describes_each_interlock(self, admin_client):
        interlock = InterlockFactory()

        response = admin_client.get(reverse("Interlocks"))

        (entry,) = response.json()
        assert entry["id"] == interlock.id
        assert entry["name"] == interlock.name
        assert entry["description"] == interlock.description
        assert entry["userStats"] == []

    def test_members_cannot_list_interlocks(self, authed_client):
        assert authed_client.get(reverse("Interlocks")).status_code == 403

    def test_members_cannot_create_interlocks(self, authed_client):
        response = authed_client.post(
            reverse("Interlocks"), {"name": "Lathe"}, format="json"
        )

        assert response.status_code == 403
        assert not Interlock.objects.exists()
