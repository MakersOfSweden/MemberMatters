"""Shared test helpers.

Sits alongside `factories.py` for the same reason: these cross app boundaries,
and the alternative — a private copy per file — had already produced four
byte-identical definitions of `subjects_to`.
"""

import pickle
from base64 import b64encode
from contextlib import contextmanager

import pytest
from django.db.models.signals import m2m_changed, pre_save

from profile.models import Profile
from tests.factories import DoorFactory, PaymentPlanFactory, ProfileFactory

# The shipped constance defaults are NOT all-off: MOODLE_INDUCTION_ENABLED and
# REQUIRE_ACCESS_CARD both default True. Switching every signup requirement off
# lets a test about the state machine avoid satisfying can_signup as well, and
# lets a test about one requirement turn back on exactly that one.
NO_REQUIREMENTS = {
    "TERMS_ACCEPTANCE_CARDS": "[]",
    "ENABLE_STRIPE_MEMBERSHIP_PAYMENTS": False,
    "MOODLE_INDUCTION_ENABLED": False,
    "CANVAS_INDUCTION_ENABLED": False,
    "REQUIRE_ACCESS_CARD": False,
}


def only(**overrides):
    """override_config with every signup requirement off except those named."""
    return pytest.mark.override_config(**{**NO_REQUIREMENTS, **overrides})


def subjects_to(outbox, profile):
    """Subjects of the mail sent to this member, in send order."""
    return [
        message["Subject"] for message in outbox if message["To"] == profile.user.email
    ]


def member_with_a_door(**kwargs):
    """A member with an RFID tag holding default access to one door."""
    door = DoorFactory(all_members=True)
    profile = ProfileFactory(with_rfid=True, **kwargs)
    profile.add_default_access()
    return profile, door


@contextmanager
def assert_webhook_write_survives(profile):
    """Commits a Stripe webhook's write to the member's billing columns at the
    first save of their profile, or change to their door or interlock access,
    inside the block, and asserts that the block left the write in place."""
    plan = PaymentPlanFactory()
    webhook_write = {
        "membership_plan": plan,
        "stripe_subscription_id": f"sub_{plan.stripe_id}",
        "subscription_status": "cancelling",
    }
    landed = []

    def land(instance, **kwargs):
        if instance.pk == profile.pk and not landed:
            landed.append(True)
            Profile.objects.filter(pk=profile.pk).update(**webhook_write)

    hooks = [
        (pre_save, Profile),
        (m2m_changed, Profile.doors.through),
        (m2m_changed, Profile.interlocks.through),
    ]
    for signal, sender in hooks:
        signal.connect(land, sender=sender, weak=False)
    try:
        yield
    finally:
        for signal, sender in hooks:
            signal.disconnect(land, sender=sender)

    assert landed, "the block neither saved the profile nor changed its access"
    stored = Profile.objects.get(pk=profile.pk)
    assert {field: getattr(stored, field) for field in webhook_write} == webhook_write


def pickled_setting(value):
    """A setting as django-constance stored it until its 0003 migration."""
    return b64encode(pickle.dumps(value)).decode()
