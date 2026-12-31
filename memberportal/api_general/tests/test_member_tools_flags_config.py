"""How the site config reports the Last Seen and Recent Swipes page flags.

The frontend shows each page's menu link only while the config reports it as
on. A space can switch either page off for members, but the pages' APIs still
let staff in (IsAdminUser checks is_staff), so the config reports both pages
as on for staff, and as set for everyone else.
"""

import pytest
from constance.test import override_config
from django.urls import reverse

from tests.factories import ProfileFactory

pytestmark = pytest.mark.django_db

FLAGS = {
    "enableLastSeenPage": "ENABLE_LAST_SEEN_PAGE",
    "enableRecentSwipesPage": "ENABLE_RECENT_SWIPES_PAGE",
}


@pytest.fixture(params=FLAGS.items(), ids=FLAGS.keys())
def flag(request):
    return request.param


def reported(api_client, flag, enabled, user=None):
    feature, setting = flag
    if user:
        api_client.force_authenticate(user=user)
    with override_config(**{setting: enabled}):
        return api_client.get(reverse("get_config")).json()["features"][feature]


@pytest.mark.parametrize("enabled", [True, False])
def test_anonymous_visitors_see_the_flag_as_set(api_client, flag, enabled):
    assert reported(api_client, flag, enabled) is enabled


@pytest.mark.parametrize("enabled", [True, False])
def test_members_see_the_flag_as_set(api_client, flag, enabled):
    member = ProfileFactory(active=True).user

    assert reported(api_client, flag, enabled, member) is enabled


@pytest.mark.parametrize("enabled", [True, False])
def test_staff_always_see_the_page(api_client, flag, enabled):
    staff = ProfileFactory(active=True, user__staff_user=True).user

    assert reported(api_client, flag, enabled, staff) is True


@pytest.mark.parametrize("enabled", [True, False])
def test_superusers_always_see_the_page(api_client, flag, enabled):
    superuser = ProfileFactory(active=True, user__admin_user=True).user

    assert reported(api_client, flag, enabled, superuser) is True


@pytest.mark.parametrize("enabled", [True, False])
def test_a_superuser_who_isnt_staff_sees_the_flag_as_set(api_client, flag, enabled):
    # The APIs refuse them while the page is off, so the link would be dead.
    user = ProfileFactory(active=True, user__admin=True).user

    assert reported(api_client, flag, enabled, user) is enabled
