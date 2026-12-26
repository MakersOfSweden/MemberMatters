"""POST api/admin/rfid-in-use/: whether a tag is already held, and by whom.

Backs the admin member-profile field's async rule, so an admin sees a
collision while typing rather than on save. A POST, so the tag (a door
credential) stays out of URLs and therefore out of access logs.
"""

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from tests.factories import ProfileFactory

pytestmark = pytest.mark.django_db


def lookup(client, **body):
    return client.post(reverse("RFIDInUse"), body, format="json")


class TestAccess:
    def test_a_member_is_refused(self, authed_client):
        assert lookup(authed_client, rfid="12345").status_code == 403

    def test_an_anonymous_caller_is_refused(self):
        assert lookup(APIClient(), rfid="12345").status_code == 401

    def test_a_get_is_not_allowed(self, admin_client):
        # The tag would land in the query string.
        response = admin_client.get(reverse("RFIDInUse"), {"rfid": "12345"})

        assert response.status_code == 405


class TestLookup:
    def test_a_free_tag_is_not_in_use(self, admin_client):
        response = lookup(admin_client, rfid="12345")

        assert response.status_code == 200
        assert response.json() == {"inUse": False}

    @pytest.mark.parametrize(
        "body", [{}, {"rfid": ""}, {"rfid": "   "}, {"rfid": None}]
    )
    def test_a_blank_tag_is_not_in_use(self, admin_client, body):
        # Several members legitimately have no tag; that is not a collision.
        ProfileFactory(rfid=None)

        assert lookup(admin_client, **body).json() == {"inUse": False}

    def test_a_held_tag_names_its_holder(self, admin_client):
        ProfileFactory(rfid="12345", first_name="Ada", last_name="Lovelace")

        response = lookup(admin_client, rfid=" 12345 ")

        assert response.json() == {"inUse": True, "usedBy": "Ada Lovelace"}

    def test_a_nameless_holder_comes_back_as_null(self, admin_client):
        # The client shows the nameless message rather than "assigned to ."
        ProfileFactory(rfid="12345", first_name="", last_name="")

        assert lookup(admin_client, rfid="12345").json() == {
            "inUse": True,
            "usedBy": None,
        }

    @pytest.mark.parametrize("as_string", [False, True])
    def test_the_member_being_edited_can_be_excluded(self, admin_client, as_string):
        holder = ProfileFactory(rfid="12345")
        member_id = str(holder.user.id) if as_string else holder.user.id

        response = lookup(admin_client, rfid="12345", excludeMemberId=member_id)

        assert response.json() == {"inUse": False}

    def test_excluding_someone_else_still_finds_the_holder(self, admin_client):
        ProfileFactory(rfid="12345", first_name="Ada", last_name="Lovelace")
        bystander = ProfileFactory()

        response = lookup(admin_client, rfid="12345", excludeMemberId=bystander.user.id)

        assert response.json()["inUse"] is True

    @pytest.mark.parametrize("bad", ["abc", "1.5", [1], {"id": 1}, True])
    def test_a_malformed_exclude_id_is_a_400(self, admin_client, bad):
        response = lookup(admin_client, rfid="12345", excludeMemberId=bad)

        assert response.status_code == 400
        assert response.json() == {"message": "error.requestFailed"}

    @pytest.mark.parametrize("bad", [12345, ["12345"]])
    def test_a_tag_that_is_not_a_string_is_a_400(self, admin_client, bad):
        response = lookup(admin_client, rfid=bad)

        assert response.status_code == 400
        assert response.json() == {"message": "error.requestFailed"}
