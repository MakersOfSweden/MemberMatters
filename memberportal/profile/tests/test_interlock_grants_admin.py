"""Seeing and editing interlock access in the Django admin.

Before grants had their own model, a member's interlocks were a multi-select on
their Profile page there. Django leaves an M2M with a custom through model out
of the form, so the grants need showing explicitly.
"""

import pytest
from django.urls import reverse

from access.models import InterlockAccessGrant
from tests.factories import InterlockFactory, ProfileFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def superuser_client(client):
    admin = ProfileFactory(user__admin_user=True, user__is_superuser=True)
    client.force_login(admin.user)
    return client


def test_a_members_profile_page_lists_their_interlock_grants(superuser_client):
    member = ProfileFactory()
    lathe = InterlockFactory(name="Lathe")
    InterlockAccessGrant.objects.create(profile=member, interlock=lathe)

    response = superuser_client.get(
        reverse("admin:profile_profile_change", args=[member.pk])
    )

    assert response.status_code == 200
    # One inline row per grant, on the member's own page.
    assert b'name="interlock_grants-TOTAL_FORMS" value="1"' in response.content
    assert b"Lathe" in response.content


def test_grants_can_be_listed_and_added_on_their_own_admin_page(superuser_client):
    member = ProfileFactory(first_name="Mia", last_name="Member")
    lathe = InterlockFactory(name="Lathe")

    added = superuser_client.post(
        reverse("admin:access_interlockaccessgrant_add"),
        {
            "profile": member.pk,
            "interlock": lathe.pk,
            "role": InterlockAccessGrant.ROLE_USER,
            "granted_date_0": "2026-03-01",
            "granted_date_1": "09:30:00",
        },
    )
    listed = superuser_client.get(
        reverse("admin:access_interlockaccessgrant_changelist")
    )

    assert added.status_code == 302
    assert list(member.interlocks.all()) == [lathe]
    assert listed.status_code == 200
    assert b"Mia Member" in listed.content
