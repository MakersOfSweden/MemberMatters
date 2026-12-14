"""The short-lived digital ID token a member shows to prove membership."""

import pytest
from django.utils import timezone

from profile.models import Profile
from tests.factories import ProfileFactory

pytestmark = pytest.mark.django_db


def is_valid(profile):
    return profile.validate_digital_id_token(str(profile.digital_id_token))


def test_a_generated_token_is_valid_for_its_owner():
    profile = ProfileFactory()

    profile.generate_digital_id_token()

    assert is_valid(profile)


def test_a_new_profiles_token_expiry_is_timezone_aware():
    assert timezone.is_aware(Profile().digital_id_token_expire)


@pytest.mark.filterwarnings("error::RuntimeWarning")
def test_creating_a_profile_does_not_warn_about_a_naive_datetime():
    ProfileFactory()


def test_a_new_profiles_token_is_not_valid():
    profile = ProfileFactory()
    profile.refresh_from_db()

    assert not is_valid(profile)
