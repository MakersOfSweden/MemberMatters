"""Every change to who may use an interlock is logged.

The grants are training history: who was trained on what, by whom and when. A
revoke deletes its grant row, so the log is the only record left of it.
"""

import json

import pytest
from django.urls import reverse

from access.models import InterlockAccessGrant
from profile.models import EventLog, User, UserEventLog
from tests.factories import InterlockFactory, ProfileFactory

pytestmark = pytest.mark.django_db

USER = InterlockAccessGrant.ROLE_USER
TRAINER = InterlockAccessGrant.ROLE_TRAINER


def url(name, interlock, profile):
    return reverse(name, args=[interlock.id, profile.user.id])


def entries(profile):
    return list(
        UserEventLog.objects.filter(user=profile.user, logtype="interlock").order_by(
            "id"
        )
    )


def data(entry):
    return json.loads(entry.data)


@pytest.fixture
def interlock(db):
    return InterlockFactory(name="Laser Cutter")


@pytest.fixture
def admin(admin_member):
    admin_member.first_name, admin_member.last_name = "Ada", "Admin"
    admin_member.save()
    return admin_member


@pytest.fixture
def trainer_client(api_client, interlock):
    trainer = ProfileFactory(first_name="Tess", last_name="Trainer", state="active")
    InterlockAccessGrant.objects.create(
        profile=trainer, interlock=interlock, role=TRAINER
    )
    api_client.force_authenticate(user=trainer.user)
    api_client.trainer = trainer
    return api_client


class TestGranting:
    def test_a_grant_is_logged_against_the_member_and_the_interlock(
        self, admin_client, admin, interlock
    ):
        member = ProfileFactory()

        admin_client.put(url("AuthoriseInterlock", interlock, member))

        (entry,) = entries(member)
        assert entry.description == "Access to Laser Cutter granted by Ada Admin."
        assert entry.interlock_id == interlock.id
        assert data(entry) == {
            "action": "grant",
            "interlock": interlock.id,
            "by": admin.user.id,
        }

    def test_a_trainers_grant_names_the_trainer(self, trainer_client, interlock):
        member = ProfileFactory()

        trainer_client.put(url("AuthoriseInterlock", interlock, member))

        (entry,) = entries(member)
        assert entry.description == "Access to Laser Cutter granted by Tess Trainer."
        assert data(entry)["by"] == trainer_client.trainer.user.id

    def test_granting_access_they_already_have_logs_nothing(
        self, admin_client, interlock
    ):
        member = ProfileFactory()
        InterlockAccessGrant.objects.create(profile=member, interlock=interlock)

        admin_client.put(url("AuthoriseInterlock", interlock, member))

        assert entries(member) == []

    def test_a_refused_grant_logs_nothing(self, api_client, interlock):
        outsider = ProfileFactory(state="active")
        api_client.force_authenticate(user=outsider.user)
        member = ProfileFactory()

        response = api_client.put(url("AuthoriseInterlock", interlock, member))

        assert response.status_code == 403
        assert entries(member) == []

    def test_an_admin_without_a_profile_is_named_by_email(self, api_client, interlock):
        # createsuperuser makes a User with no Profile.
        root = User.objects.create_superuser("root@example.com", "pw")
        api_client.force_authenticate(user=root)
        member = ProfileFactory()

        api_client.put(url("AuthoriseInterlock", interlock, member))

        (entry,) = entries(member)
        assert entry.description.endswith("granted by root@example.com.")


class TestRevoking:
    def test_a_revoke_keeps_who_granted_the_access_and_when(
        self, admin_client, admin, interlock
    ):
        member = ProfileFactory()
        granter = ProfileFactory(first_name="Gus", last_name="Granter")
        grant = InterlockAccessGrant.objects.create(
            profile=member, interlock=interlock, granted_by=granter.user
        )

        admin_client.put(url("RevokeInterlock", interlock, member))

        (entry,) = entries(member)
        assert entry.description == "Access to Laser Cutter revoked by Ada Admin."
        assert entry.interlock_id == interlock.id
        assert data(entry) == {
            "action": "revoke",
            "interlock": interlock.id,
            "by": admin.user.id,
            "role": USER,
            "granted_by": granter.user.id,
            "granted_by_name": "Gus Granter",
            "granted_date": grant.granted_date.isoformat(),
        }

    def test_revoking_a_grant_with_no_recorded_history(self, admin_client, interlock):
        member = ProfileFactory()
        InterlockAccessGrant.objects.create(
            profile=member, interlock=interlock, granted_date=None
        )

        admin_client.put(url("RevokeInterlock", interlock, member))

        (entry,) = entries(member)
        assert data(entry)["granted_by"] is None
        assert data(entry)["granted_by_name"] is None
        assert data(entry)["granted_date"] is None

    def test_revoking_access_they_dont_have_logs_nothing(self, admin_client, interlock):
        member = ProfileFactory()

        admin_client.put(url("RevokeInterlock", interlock, member))

        assert entries(member) == []

    def test_a_refused_revoke_logs_nothing(self, trainer_client, interlock):
        other_trainer = ProfileFactory()
        InterlockAccessGrant.objects.create(
            profile=other_trainer, interlock=interlock, role=TRAINER
        )

        response = trainer_client.put(url("RevokeInterlock", interlock, other_trainer))

        assert response.status_code == 403
        assert entries(other_trainer) == []


class TestTrainerChanges:
    def test_making_a_new_member_a_trainer_is_logged(
        self, admin_client, admin, interlock
    ):
        member = ProfileFactory()

        admin_client.put(url("AssignInterlockTrainer", interlock, member))

        (entry,) = entries(member)
        assert entry.description == "Made a trainer on Laser Cutter by Ada Admin."
        assert data(entry) == {
            "action": "make_trainer",
            "interlock": interlock.id,
            "by": admin.user.id,
            "previous_role": None,
        }

    def test_promoting_a_member_with_access_records_the_old_role(
        self, admin_client, interlock
    ):
        member = ProfileFactory()
        InterlockAccessGrant.objects.create(profile=member, interlock=interlock)

        admin_client.put(url("AssignInterlockTrainer", interlock, member))

        (entry,) = entries(member)
        assert data(entry)["previous_role"] == USER

    def test_appointing_an_existing_trainer_again_logs_nothing(
        self, admin_client, interlock
    ):
        member = ProfileFactory()
        InterlockAccessGrant.objects.create(
            profile=member, interlock=interlock, role=TRAINER
        )

        admin_client.put(url("AssignInterlockTrainer", interlock, member))

        assert entries(member) == []

    def test_removing_a_trainer_is_logged(self, admin_client, admin, interlock):
        member = ProfileFactory()
        InterlockAccessGrant.objects.create(
            profile=member, interlock=interlock, role=TRAINER
        )

        admin_client.put(url("RevokeInterlockTrainer", interlock, member))

        (entry,) = entries(member)
        assert entry.description == (
            "Removed as a trainer on Laser Cutter by Ada Admin; keeps access."
        )
        assert data(entry) == {
            "action": "remove_trainer",
            "interlock": interlock.id,
            "by": admin.user.id,
        }

    def test_removing_someone_who_isnt_a_trainer_logs_nothing(
        self, admin_client, interlock
    ):
        member = ProfileFactory()
        InterlockAccessGrant.objects.create(profile=member, interlock=interlock)

        admin_client.put(url("RevokeInterlockTrainer", interlock, member))

        assert entries(member) == []


class TestDefaultAccess:
    """Turning default access on or off changes every member's access at once,
    so it is one entry on the interlock's log rather than one per member."""

    def put(self, client, interlock, default_access):
        return client.put(
            reverse("Interlocks", args=[interlock.id]),
            {
                "name": interlock.name,
                "description": interlock.description,
                "ipAddress": interlock.ip_address,
                "defaultAccess": default_access,
                "maintenanceLockout": interlock.locked_out,
                "playThemeOnSwipe": interlock.play_theme,
                "exemptFromSignin": interlock.exempt_signin,
                "hiddenToMembers": interlock.hidden,
            },
            format="json",
        )

    @pytest.mark.parametrize(
        "before, after, words",
        [(False, True, "turned on"), (True, False, "turned off")],
    )
    def test_toggling_it_logs_one_entry_for_the_interlock(
        self, admin_client, admin, before, after, words
    ):
        interlock = InterlockFactory(name="Laser Cutter", all_members=before)
        member = ProfileFactory()
        if before:
            InterlockAccessGrant.objects.create(profile=member, interlock=interlock)

        self.put(admin_client, interlock, after)

        (entry,) = EventLog.objects.filter(interlock=interlock, logtype="interlock")
        assert entry.description == (
            f"Default access to Laser Cutter {words} by Ada Admin."
        )
        assert json.loads(entry.data) == {
            "action": "default_access_on" if after else "default_access_off",
            "interlock": interlock.id,
            "by": admin.user.id,
        }
        assert entries(member) == []

    def test_saving_without_changing_it_logs_nothing(self, admin_client, interlock):
        self.put(admin_client, interlock, interlock.all_members)

        assert not EventLog.objects.filter(interlock=interlock).exists()
