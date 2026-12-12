"""Member self-service access card binding (POST api/billing/access-card/).

A member enters their own card during signup. Every refusal returns a
message key the signup step shows verbatim, so the keys are part of the
contract and asserted exactly.
"""

import pytest
from django.db import IntegrityError
from django.urls import reverse

from profile.models import Profile
from tests.factories import ProfileFactory

pytestmark = pytest.mark.django_db


def assign(client, card):
    return client.post(reverse("AssignAccessCard"), {"accessCard": card}, format="json")


class TestBinding:
    def test_a_new_member_binds_their_card(self, authed_client, member):
        response = assign(authed_client, "12345")

        assert response.status_code == 200
        assert response.json() == {"success": True}
        member.refresh_from_db()
        assert member.rfid == "12345"

    def test_surrounding_whitespace_is_stripped(self, authed_client, member):
        assign(authed_client, "  12345 ")

        member.refresh_from_db()
        assert member.rfid == "12345"

    @pytest.mark.parametrize("card", ["", "   ", None])
    def test_a_blank_card_is_refused(self, authed_client, member, card):
        response = assign(authed_client, card)

        assert response.status_code == 400
        assert response.json()["message"] == "accessCard.required"

    @pytest.mark.override_config(MEMBER_CAN_ENTER_ACCESS_CARD=False)
    def test_refused_when_self_entry_is_disabled(self, authed_client, member):
        response = assign(authed_client, "12345")

        assert response.status_code == 403
        assert response.json()["message"] == "accessCard.memberEntryDisabled"

    def test_an_active_member_cannot_rebind(self, authed_client, member):
        member.state = "active"
        member.save()

        response = assign(authed_client, "12345")

        assert response.status_code == 403
        assert response.json()["message"] == "accessCard.adminRebindRequired"

    def test_a_member_with_a_card_cannot_rebind(self, authed_client, member):
        member.rfid = "999"
        member.save()

        response = assign(authed_client, "12345")

        assert response.status_code == 409
        assert response.json()["message"] == "accessCard.alreadyBound"


class TestCollisions:
    """The member-facing collision stays anonymous: a member must not learn
    who holds a card by probing numbers."""

    def test_a_card_held_by_another_member_is_refused(self, authed_client, member):
        ProfileFactory(rfid="12345")

        response = assign(authed_client, "12345")

        assert response.status_code == 409
        assert response.json() == {
            "success": False,
            "message": "accessCard.alreadyInUse",
        }
        member.refresh_from_db()
        assert member.rfid is None

    def test_losing_the_race_on_the_unique_constraint_is_the_same_409(
        self, authed_client, member, monkeypatch
    ):
        # Another request commits the same card between the pre-check and
        # the save.
        def collide(self, *args, **kwargs):
            raise IntegrityError("UNIQUE constraint failed: profile_profile.rfid")

        monkeypatch.setattr(Profile, "save", collide)

        response = assign(authed_client, "12345")

        assert response.status_code == 409
        assert response.json() == {
            "success": False,
            "message": "accessCard.alreadyInUse",
        }
