"""Who can read the Last Seen and Recent Swipes APIs.

Both pages are for members by default. ENABLE_LAST_SEEN_PAGE and
ENABLE_RECENT_SWIPES_PAGE switch them off for members, but staff can always
read them, so a space can keep who-was-in-when to its admins.
"""

import pytest
from constance.test import override_config
from rest_framework import status

from tests.factories import ProfileFactory

pytestmark = pytest.mark.django_db

PAGES = {
    "recent swipes": ("/api/tools/swipes/", "ENABLE_RECENT_SWIPES_PAGE"),
    "last seen": ("/api/tools/lastseen/", "ENABLE_LAST_SEEN_PAGE"),
}


@pytest.fixture(params=PAGES.values(), ids=PAGES.keys())
def page(request):
    return request.param


@pytest.fixture
def member():
    return ProfileFactory(active=True).user


@pytest.fixture
def staff():
    return ProfileFactory(active=True, user__staff_user=True).user


def get_as(api_client, user, page, enabled):
    url, flag = page
    if user:
        api_client.force_authenticate(user=user)
    with override_config(**{flag: enabled}):
        return api_client.get(url)


@pytest.mark.parametrize("enabled", [True, False])
def test_anonymous_visitors_are_turned_away(api_client, page, enabled):
    response = get_as(api_client, None, page, enabled)

    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_members_can_read_the_page_while_it_is_on(api_client, member, page):
    response = get_as(api_client, member, page, True)

    assert response.status_code == status.HTTP_200_OK


def test_members_are_refused_once_it_is_off(api_client, member, page):
    response = get_as(api_client, member, page, False)

    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.parametrize("enabled", [True, False])
def test_staff_can_always_read_the_page(api_client, staff, page, enabled):
    response = get_as(api_client, staff, page, enabled)

    assert response.status_code == status.HTTP_200_OK
