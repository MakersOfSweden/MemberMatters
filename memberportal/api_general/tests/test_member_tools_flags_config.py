"""How the site config reports the Last Seen and Recent Swipes page flags.

The config reports each flag as the space set it, whoever asks. Staff keep
both pages while a flag is off, but the frontend decides that from their
profile: the config is fetched once, often before login, so a per-user answer
here would go stale when someone logs in or out.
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
def test_staff_see_the_flag_as_set(api_client, flag, enabled):
    staff = ProfileFactory(active=True, user__staff_user=True).user

    assert reported(api_client, flag, enabled, staff) is enabled


@pytest.mark.parametrize("enabled", [True, False])
def test_superusers_see_the_flag_as_set(api_client, flag, enabled):
    superuser = ProfileFactory(active=True, user__admin_user=True).user

    assert reported(api_client, flag, enabled, superuser) is enabled
