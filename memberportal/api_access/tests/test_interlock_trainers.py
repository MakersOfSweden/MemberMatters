"""Interlock trainers: members an admin trusts to grant and revoke access to
one interlock, without making them admins."""

import datetime

import pytest
from django.db import IntegrityError
from django.urls import reverse

from access.models import InterlockAccessGrant
from profile.models import Profile, User
from tests.factories import InterlockFactory, ProfileFactory, UserFactory

pytestmark = pytest.mark.django_db

USER = InterlockAccessGrant.ROLE_USER
TRAINER = InterlockAccessGrant.ROLE_TRAINER


def grant(profile, interlock, role=USER, granted_by=None):
    return InterlockAccessGrant.objects.create(
        profile=profile, interlock=interlock, role=role, granted_by=granted_by
    )


def role_of(profile, interlock):
    grant = InterlockAccessGrant.objects.filter(
        profile=profile, interlock=interlock
    ).first()
    return grant.role if grant else None


def url(name, interlock, profile):
    return reverse(name, args=[interlock.id, profile.user.id])


@pytest.fixture
def interlock(db):
    return InterlockFactory(name="Laser Cutter")


@pytest.fixture
def trainer(interlock):
    profile = ProfileFactory(first_name="Tess", last_name="Trainer", state="active")
    grant(profile, interlock, role=TRAINER)
    return profile


@pytest.fixture
def trainer_client(api_client, trainer):
    api_client.force_authenticate(user=trainer.user)
    return api_client


class TestAssigningTrainers:
    def test_an_admin_makes_a_member_a_trainer(
        self, admin_client, admin_member, interlock, device_commands
    ):
        member = ProfileFactory()

        response = admin_client.put(url("AssignInterlockTrainer", interlock, member))

        assert response.status_code == 200
        grant = InterlockAccessGrant.objects.get(profile=member, interlock=interlock)
        assert grant.role == TRAINER
        assert grant.granted_by == admin_member.user
        # A trainer can use the interlock too.
        assert list(member.interlocks.all()) == [interlock]
        assert (interlock.serial_number, {"type": "sync_users"}) in device_commands

    def test_a_member_with_access_is_promoted(self, admin_client, interlock):
        member = ProfileFactory()
        first_granter = UserFactory()
        grant(member, interlock, granted_by=first_granter)
        granted_on = InterlockAccessGrant.objects.get(profile=member).granted_date

        admin_client.put(url("AssignInterlockTrainer", interlock, member))

        promoted = InterlockAccessGrant.objects.get(profile=member)
        assert promoted.role == TRAINER
        # Who first gave them access, and when, is training history: kept.
        assert promoted.granted_by == first_granter
        assert promoted.granted_date == granted_on

    def test_assigning_an_existing_trainer_again_changes_nothing(
        self, admin_client, interlock, trainer
    ):
        original = InterlockAccessGrant.objects.get(profile=trainer)

        admin_client.put(url("AssignInterlockTrainer", interlock, trainer))

        assert InterlockAccessGrant.objects.get(profile=trainer) == original
        assert InterlockAccessGrant.objects.get(profile=trainer).granted_by is None

    def test_a_trainer_is_only_a_trainer_for_that_interlock(
        self, admin_client, interlock
    ):
        member = ProfileFactory()
        other = InterlockFactory()

        admin_client.put(url("AssignInterlockTrainer", interlock, member))

        assert role_of(member, other) is None

    def test_an_admin_demotes_a_trainer_who_keeps_their_access(
        self, admin_client, admin_member, interlock, trainer
    ):
        before = InterlockAccessGrant.objects.get(profile=trainer, interlock=interlock)

        response = admin_client.put(url("RevokeInterlockTrainer", interlock, trainer))

        assert response.status_code == 200
        grant = InterlockAccessGrant.objects.get(profile=trainer, interlock=interlock)
        assert grant.role == USER
        assert grant.granted_by == before.granted_by
        assert grant.granted_date == before.granted_date

    def test_demoting_someone_who_is_not_a_trainer_changes_nothing(
        self, admin_client, interlock
    ):
        member = ProfileFactory()
        grant(member, interlock)

        response = admin_client.put(url("RevokeInterlockTrainer", interlock, member))

        assert response.status_code == 200
        assert InterlockAccessGrant.objects.get(profile=member).granted_by is None

    @pytest.mark.parametrize(
        "name", ["AssignInterlockTrainer", "RevokeInterlockTrainer"]
    )
    def test_a_trainer_cannot_appoint_or_remove_trainers(
        self, trainer_client, interlock, name
    ):
        member = ProfileFactory()
        grant(member, interlock, role=TRAINER)

        response = trainer_client.put(url(name, interlock, member))

        assert response.status_code == 403
        assert role_of(member, interlock) == TRAINER

    def test_a_member_cannot_appoint_trainers(self, authed_client, member, interlock):
        response = authed_client.put(url("AssignInterlockTrainer", interlock, member))

        assert response.status_code == 403
        assert role_of(member, interlock) is None

    @pytest.mark.parametrize(
        "name", ["AssignInterlockTrainer", "RevokeInterlockTrainer"]
    )
    def test_an_unknown_member_or_interlock_is_not_found(
        self, admin_client, interlock, name
    ):
        member = ProfileFactory()

        assert (
            admin_client.put(reverse(name, args=[interlock.id, 999999])).status_code
            == 404
        )
        assert (
            admin_client.put(reverse(name, args=[999999, member.user.id])).status_code
            == 404
        )


class TestTrainersGrantingAccess:
    def test_a_trainer_grants_access_to_their_interlock(
        self, trainer_client, trainer, interlock, device_commands
    ):
        member = ProfileFactory()

        response = trainer_client.put(url("AuthoriseInterlock", interlock, member))

        assert response.status_code == 200
        grant = InterlockAccessGrant.objects.get(profile=member, interlock=interlock)
        assert grant.role == USER
        assert grant.granted_by == trainer.user
        assert (interlock.serial_number, {"type": "sync_users"}) in device_commands

    def test_a_trainer_cannot_grant_access_to_another_interlock(
        self, trainer_client, trainer
    ):
        other = InterlockFactory()
        member = ProfileFactory()

        response = trainer_client.put(url("AuthoriseInterlock", other, member))

        assert response.status_code == 403
        assert role_of(member, other) is None

    def test_a_member_with_plain_access_cannot_grant_it(self, api_client, interlock):
        user = ProfileFactory()
        grant(user, interlock)
        api_client.force_authenticate(user=user.user)
        member = ProfileFactory()

        response = api_client.put(url("AuthoriseInterlock", interlock, member))

        assert response.status_code == 403

    def test_granting_access_to_a_trainer_leaves_them_a_trainer(
        self, trainer_client, interlock
    ):
        other_trainer = ProfileFactory()
        grant(other_trainer, interlock, role=TRAINER)

        trainer_client.put(url("AuthoriseInterlock", interlock, other_trainer))

        assert role_of(other_trainer, interlock) == TRAINER

    def test_a_trainer_revokes_access_they_or_anyone_granted(
        self, trainer_client, interlock, device_commands
    ):
        member = ProfileFactory()
        grant(member, interlock, granted_by=UserFactory())

        response = trainer_client.put(url("RevokeInterlock", interlock, member))

        assert response.status_code == 200
        assert role_of(member, interlock) is None
        assert (interlock.serial_number, {"type": "sync_users"}) in device_commands

    def test_a_trainer_cannot_revoke_another_trainer(self, trainer_client, interlock):
        other_trainer = ProfileFactory()
        grant(other_trainer, interlock, role=TRAINER)

        response = trainer_client.put(url("RevokeInterlock", interlock, other_trainer))

        assert response.status_code == 403
        assert role_of(other_trainer, interlock) == TRAINER

    def test_a_trainer_cannot_revoke_themselves(
        self, trainer_client, trainer, interlock
    ):
        response = trainer_client.put(url("RevokeInterlock", interlock, trainer))

        assert response.status_code == 403
        assert role_of(trainer, interlock) == TRAINER

    def test_a_trainer_cannot_revoke_access_to_another_interlock(self, trainer_client):
        other = InterlockFactory()
        member = ProfileFactory()
        grant(member, other)

        response = trainer_client.put(url("RevokeInterlock", other, member))

        assert response.status_code == 403
        assert role_of(member, other) == USER

    def test_an_admin_revokes_a_trainers_access_outright(
        self, admin_client, interlock, trainer
    ):
        response = admin_client.put(url("RevokeInterlock", interlock, trainer))

        assert response.status_code == 200
        assert role_of(trainer, interlock) is None

    def test_a_trainer_on_one_interlock_is_not_one_on_another(
        self, trainer_client, trainer
    ):
        other = InterlockFactory()
        grant(trainer, other)  # plain access only
        member = ProfileFactory()

        response = trainer_client.put(url("AuthoriseInterlock", other, member))

        assert response.status_code == 403

    @pytest.mark.parametrize("name", ["AuthoriseInterlock", "RevokeInterlock"])
    def test_an_unknown_member_is_not_found(self, admin_client, interlock, name):
        response = admin_client.put(reverse(name, args=[interlock.id, 999999]))

        assert response.status_code == 404

    @pytest.mark.parametrize(
        "name",
        [
            "AuthoriseInterlock",
            "RevokeInterlock",
            "AssignInterlockTrainer",
            "RevokeInterlockTrainer",
        ],
    )
    def test_a_user_without_a_profile_is_not_found(self, admin_client, interlock, name):
        # createsuperuser makes a User with no Profile.
        root = User.objects.create_superuser("root@example.com", "pw")

        response = admin_client.put(reverse(name, args=[interlock.id, root.id]))

        assert response.status_code == 404

    def test_losing_a_race_to_grant_the_same_access_is_not_an_error(
        self, trainer_client, interlock, monkeypatch
    ):
        # Two grants of the same member at once (a double submit, or two
        # trainers): with a custom through model, add() no longer ignores the
        # duplicate, so the slower request hits the unique constraint.
        member = ProfileFactory()

        def lost_the_race(*args, **kwargs):
            raise IntegrityError("unique_interlock_access_grant")

        monkeypatch.setattr(
            Profile.interlocks.related_manager_cls, "add", lost_the_race
        )

        response = trainer_client.put(url("AuthoriseInterlock", interlock, member))

        assert response.status_code == 200


class TestManagedInterlocks:
    def test_a_trainer_sees_who_can_use_their_interlocks(
        self, trainer_client, trainer, interlock
    ):
        granter = ProfileFactory(first_name="Ada", last_name="Admin")
        member = ProfileFactory(first_name="Mia", last_name="Member")
        grant(member, interlock, granted_by=granter.user)
        InterlockFactory()  # not theirs

        response = trainer_client.get(reverse("ManagedInterlocks"))

        assert response.status_code == 200
        (managed,) = response.json()
        assert managed["id"] == interlock.id
        assert managed["name"] == "Laser Cutter"
        (user,) = managed["users"]
        assert user["userId"] == member.user.id
        assert user["name"] == "Mia Member"
        assert user["email"] == member.user.email
        assert user["role"] == USER
        assert user["grantedBy"] == "Ada Admin"
        assert user["grantedDate"].endswith("Z")
        (listed_trainer,) = managed["trainers"]
        assert listed_trainer["userId"] == trainer.user.id
        assert listed_trainer["role"] == TRAINER

    def test_each_interlock_carries_its_description(self, trainer_client, interlock):
        interlock.description = "Wiki: https://wiki.example/laser"
        interlock.save()

        (managed,) = trainer_client.get(reverse("ManagedInterlocks")).json()

        assert managed["description"] == "Wiki: https://wiki.example/laser"

    def test_interlocks_where_they_only_have_access_are_left_out(
        self, trainer_client, trainer
    ):
        grant(trainer, InterlockFactory())

        assert len(trainer_client.get(reverse("ManagedInterlocks")).json()) == 1

    def test_a_member_who_trains_nothing_sees_nothing(self, authed_client):
        response = authed_client.get(reverse("ManagedInterlocks"))

        assert response.status_code == 200
        assert response.json() == []

    def test_anonymous_callers_are_refused(self, api_client):
        response = api_client.get(reverse("ManagedInterlocks"))

        assert response.status_code in (401, 403)


class TestMemberSearch:
    def search(self, client, q):
        return client.get(reverse("MemberSearch"), {"q": q})

    def test_a_trainer_finds_members_by_name_or_email(self, trainer_client):
        alice = ProfileFactory(first_name="Alice", last_name="Smith")
        bob = ProfileFactory(first_name="Bob", last_name="Alison")
        carol = ProfileFactory(first_name="Carol", last_name="Jones")
        carol.user.email = "ALICE.fan@example.com"
        carol.user.save()
        ProfileFactory(first_name="Dave", last_name="Brown")

        response = self.search(trainer_client, "ali")

        assert response.status_code == 200
        found = {m["id"] for m in response.json()}
        assert found == {alice.user.id, bob.user.id, carol.user.id}
        (entry,) = [m for m in response.json() if m["id"] == alice.user.id]
        assert entry == {
            "id": alice.user.id,
            "name": "Alice Smith",
            "email": alice.user.email,
        }

    def test_names_starting_with_the_query_come_first(self, trainer_client):
        ProfileFactory(first_name="Brian", last_name="Adams")
        ProfileFactory(first_name="Adrian", last_name="Brook")
        ProfileFactory(first_name="Zara", last_name="Ianson")
        ProfileFactory(first_name="Ian", last_name="Wright")

        names = [m["name"] for m in self.search(trainer_client, "ian").json()]

        # First- or last-name prefix matches, then the rest, each by name.
        assert names == ["Ian Wright", "Zara Ianson", "Adrian Brook", "Brian Adams"]

    def test_prefix_matches_win_a_place_in_the_capped_results(self, trainer_client):
        for _ in range(25):
            ProfileFactory(first_name="Adrian")
        ian = ProfileFactory(first_name="Ian", last_name="Zed")

        ids = [m["id"] for m in self.search(trainer_client, "ian").json()]

        assert ids[0] == ian.user.id

    @pytest.mark.parametrize("q", ["tess trai", "Trainer Tess", "  tess   trainer "])
    def test_a_full_name_finds_the_member(self, admin_client, q):
        tess = ProfileFactory(first_name="Tess", last_name="Trainer")
        ProfileFactory(first_name="Tess", last_name="Jones")
        ProfileFactory(first_name="Tom", last_name="Trainer")

        ids = [m["id"] for m in self.search(admin_client, q).json()]

        assert ids == [tess.user.id]

    def test_every_word_must_match_something(self, admin_client):
        ProfileFactory(first_name="Tess", last_name="Trainer")

        assert self.search(admin_client, "tess smith").json() == []

    def test_an_admin_can_search(self, admin_client):
        ProfileFactory(first_name="Zed")

        assert len(self.search(admin_client, "zed").json()) == 1

    @pytest.mark.parametrize("q", ["", "a", "  b  "])
    def test_a_query_under_two_characters_finds_nothing(self, trainer_client, q):
        ProfileFactory(first_name="Ab")

        assert self.search(trainer_client, q).json() == []

    def test_results_are_capped(self, trainer_client):
        for _ in range(25):
            ProfileFactory(first_name="Sam")

        assert len(self.search(trainer_client, "sam").json()) == 20

    def test_a_member_who_trains_nothing_cannot_search(self, authed_client):
        assert self.search(authed_client, "anyone").status_code == 403

    def test_anonymous_callers_cannot_search(self, api_client):
        assert self.search(api_client, "anyone").status_code in (401, 403)

    def test_a_member_with_plain_access_cannot_search(self, api_client, interlock):
        user = ProfileFactory()
        grant(user, interlock)
        api_client.force_authenticate(user=user.user)

        assert self.search(api_client, "anyone").status_code == 403


class TestMemberSearchExclusions:
    """Leaving out members who already hold the access being granted."""

    def search(self, client, interlock, **params):
        return client.get(
            reverse("MemberSearch"),
            {"q": "sam", "exclude_interlock": interlock.id, **params},
        )

    def test_members_with_access_to_that_interlock_are_left_out(
        self, trainer_client, interlock
    ):
        has_it = ProfileFactory(first_name="Sam", last_name="Has")
        trains_it = ProfileFactory(first_name="Sam", last_name="Trains")
        elsewhere = ProfileFactory(first_name="Sam", last_name="Elsewhere")
        lacks_it = ProfileFactory(first_name="Sam", last_name="Lacks")
        grant(has_it, interlock)
        grant(trains_it, interlock, role=TRAINER)
        grant(elsewhere, InterlockFactory())

        response = self.search(trainer_client, interlock)

        assert response.status_code == 200
        assert {m["id"] for m in response.json()} == {
            elsewhere.user.id,
            lacks_it.user.id,
        }

    def test_excluding_a_role_keeps_members_who_could_be_promoted(
        self, admin_client, interlock
    ):
        user = ProfileFactory(first_name="Sam", last_name="User")
        trainer = ProfileFactory(first_name="Sam", last_name="Trainer")
        trains_elsewhere = ProfileFactory(first_name="Sam", last_name="Elsewhere")
        grant(user, interlock)
        grant(trainer, interlock, role=TRAINER)
        # Holds plain access here but trains another interlock: both
        # conditions must match the same grant for them to be left out.
        grant(trains_elsewhere, interlock)
        grant(trains_elsewhere, InterlockFactory(), role=TRAINER)

        response = self.search(admin_client, interlock, exclude_role=TRAINER)

        assert {m["id"] for m in response.json()} == {
            user.user.id,
            trains_elsewhere.user.id,
        }

    def test_trainers_dont_see_ex_members(self, trainer_client, admin_client):
        current = ProfileFactory(first_name="Sam", last_name="Current", state="active")
        former = ProfileFactory(first_name="Sam", last_name="Former", state="inactive")
        joining = ProfileFactory(first_name="Sam", last_name="Joining", state="noob")

        def found(client):
            response = client.get(reverse("MemberSearch"), {"q": "sam"})
            return {m["id"] for m in response.json()}

        assert found(trainer_client) == {current.user.id, joining.user.id}
        # Admins still find everyone.
        assert former.user.id in found(admin_client)

    def test_trainers_cannot_grant_access_to_ex_members(
        self, trainer_client, admin_client, interlock
    ):
        former = ProfileFactory(state="inactive")

        refused = trainer_client.put(url("AuthoriseInterlock", interlock, former))
        assert refused.status_code == 403
        assert role_of(former, interlock) is None
        # An admin still can, e.g. ahead of them rejoining.
        allowed = admin_client.put(url("AuthoriseInterlock", interlock, former))
        assert allowed.status_code == 200

    def test_trainers_cannot_revoke_ex_members(
        self, trainer_client, admin_client, interlock
    ):
        former = ProfileFactory(state="inactive")
        grant(former, interlock)

        refused = trainer_client.put(url("RevokeInterlock", interlock, former))
        assert refused.status_code == 403
        assert role_of(former, interlock) == USER
        # Admins still can.
        allowed = admin_client.put(url("RevokeInterlock", interlock, former))
        assert allowed.status_code == 200
        assert role_of(former, interlock) is None

    def test_trainers_cannot_revoke_an_admins_access(
        self, trainer_client, admin_client, interlock
    ):
        # Admins outrank trainers, as trainers outrank plain users.
        admin = ProfileFactory(user__staff_user=True, state="active")
        grant(admin, interlock)

        refused = trainer_client.put(url("RevokeInterlock", interlock, admin))
        assert refused.status_code == 403
        assert role_of(admin, interlock) == USER
        # Another admin still can.
        allowed = admin_client.put(url("RevokeInterlock", interlock, admin))
        assert allowed.status_code == 200
        assert role_of(admin, interlock) is None

    def test_the_trainer_page_marks_admins(self, trainer_client, interlock):
        # So it can show them without a revoke button, as it does trainers.
        admin = ProfileFactory(user__staff_user=True, state="active")
        member = ProfileFactory(state="active")
        grant(admin, interlock)
        grant(member, interlock)

        (managed,) = trainer_client.get(reverse("ManagedInterlocks")).json()

        flags = {u["userId"]: u["isAdmin"] for u in managed["users"]}
        assert flags == {admin.user.id: True, member.user.id: False}

    def test_an_empty_role_excludes_every_grant(self, admin_client, interlock):
        user = ProfileFactory(first_name="Sam", last_name="User")
        lacks = ProfileFactory(first_name="Sam", last_name="Lacks")
        grant(user, interlock)

        response = self.search(admin_client, interlock, exclude_role="")

        assert response.status_code == 200
        assert [m["id"] for m in response.json()] == [lacks.user.id]

    def test_a_role_without_an_interlock_is_refused(self, admin_client):
        response = admin_client.get(
            reverse("MemberSearch"), {"q": "sam", "exclude_role": TRAINER}
        )

        assert response.status_code == 400

    def test_the_trainer_page_leaves_out_ex_members(self, trainer_client, interlock):
        current = ProfileFactory(state="active")
        former = ProfileFactory(state="inactive")
        grant(current, interlock)
        grant(former, interlock)

        (managed,) = trainer_client.get(reverse("ManagedInterlocks")).json()

        assert [u["userId"] for u in managed["users"]] == [current.user.id]

    def test_a_trainer_cannot_probe_an_interlock_they_dont_train(self, trainer_client):
        other = InterlockFactory()

        assert self.search(trainer_client, other).status_code == 403

    @pytest.mark.parametrize(
        "params",
        [
            {"exclude_interlock": "lathe"},
            # Unicode digits that int() would accept but the ORM chokes on.
            {"exclude_interlock": "²"},
            {"exclude_interlock": "٣"},
            {"exclude_role": "owner"},
        ],
    )
    def test_nonsense_is_refused(self, admin_client, interlock, params):
        response = admin_client.get(
            reverse("MemberSearch"),
            {"q": "sam", "exclude_interlock": interlock.id, **params},
        )

        assert response.status_code == 400


class TestProfileSaysWhoTrains:
    def test_a_trainer_is_told_they_train(self, trainer_client):
        response = trainer_client.get(reverse("api_profile"))

        assert response.json()["permissions"]["interlockTrainer"] is True

    def test_other_members_are_not(self, authed_client, member):
        grant(member, InterlockFactory())

        response = authed_client.get(reverse("api_profile"))

        assert response.json()["permissions"]["interlockTrainer"] is False


class TestLapsedTrainers:
    """A trainer whose membership has lapsed, or whose access an admin has
    disabled, can't use the interlock, so they can't hand it out either."""

    @pytest.fixture(
        params=[{"state": "inactive"}, {"admin_disabled_access": True}],
        ids=["inactive", "access-disabled"],
    )
    def lapsed(self, request, trainer):
        for field, value in request.param.items():
            setattr(trainer, field, value)
        trainer.save()
        return trainer

    def test_they_cannot_grant_or_revoke(self, trainer_client, lapsed, interlock):
        member = ProfileFactory()
        grant(member, interlock)
        other = ProfileFactory()

        assert (
            trainer_client.put(url("AuthoriseInterlock", interlock, other)).status_code
            == 403
        )
        assert (
            trainer_client.put(url("RevokeInterlock", interlock, member)).status_code
            == 403
        )
        assert role_of(other, interlock) is None
        assert role_of(member, interlock) == USER

    def test_they_cannot_search_members(self, trainer_client, lapsed):
        response = trainer_client.get(reverse("MemberSearch"), {"q": "anyone"})

        assert response.status_code == 403

    def test_they_manage_nothing(self, trainer_client, lapsed):
        assert trainer_client.get(reverse("ManagedInterlocks")).json() == []

    def test_their_profile_says_they_dont_train(self, trainer_client, lapsed):
        response = trainer_client.get(reverse("api_profile"))

        assert response.json()["permissions"]["interlockTrainer"] is False

    def test_they_keep_the_role_for_when_they_return(self, lapsed, interlock):
        assert role_of(lapsed, interlock) == TRAINER


class TestRoleOnAccessScreen:
    def test_a_trainer_sees_which_interlocks_they_train(self, trainer_client, trainer):
        trainer.state = "active"
        trainer.save()

        response = trainer_client.get(reverse("UserAccessPermissions"))

        (entry,) = response.json()["interlocks"]
        assert entry["access"] is True
        assert entry["role"] == TRAINER

    def test_plain_access_reads_as_user(self, admin_client, interlock):
        member = ProfileFactory()
        grant(member, interlock)

        response = admin_client.get(reverse("MemberAccess", args=[member.user.id]))

        (entry,) = response.json()["interlocks"]
        assert entry["role"] == USER

    def test_no_access_has_no_role(self, authed_client, interlock):
        response = authed_client.get(reverse("UserAccessPermissions"))

        (entry,) = response.json()["interlocks"]
        assert entry["role"] is None


class TestAdminRolesTab:
    """The admin device dialog's Roles tab reads the admin interlock list."""

    def test_each_interlock_lists_who_may_use_it(
        self, admin_client, interlock, trainer
    ):
        granter = ProfileFactory(first_name="Ada", last_name="Admin")
        member = ProfileFactory(first_name="Mia", last_name="Member")
        grant(member, interlock, granted_by=granter.user)

        response = admin_client.get(reverse("Interlocks"))

        (entry,) = response.json()
        by_user = {m["userId"]: m for m in entry["authorisedMembers"]}
        assert by_user[trainer.user.id]["role"] == TRAINER
        assert by_user[member.user.id] == {
            "userId": member.user.id,
            "name": "Mia Member",
            "email": member.user.email,
            "role": USER,
            "grantedBy": "Ada Admin",
            "grantedDate": by_user[member.user.id]["grantedDate"],
            "isAdmin": False,
        }

    def test_an_interlock_nobody_may_use_lists_nobody(self, admin_client):
        InterlockFactory()

        (entry,) = admin_client.get(reverse("Interlocks")).json()

        assert entry["authorisedMembers"] == []

    def test_interlocks_are_listed_by_name(self, admin_client):
        # Previous/Next in the dialog walks this order, which matches the
        # device table's default sort.
        for name in ["Mill", "Bandsaw", "Lathe"]:
            InterlockFactory(name=name)

        names = [i["name"] for i in admin_client.get(reverse("Interlocks")).json()]

        assert names == ["Bandsaw", "Lathe", "Mill"]


class TestNewestGrantsFirst:
    @pytest.fixture
    def grants(self, interlock):
        def at(day):
            return datetime.datetime(2026, 3, day, tzinfo=datetime.timezone.utc)

        old = ProfileFactory(first_name="Old")
        new = ProfileFactory(first_name="New")
        legacy = ProfileFactory(first_name="Legacy")
        middle = ProfileFactory(first_name="Middle")
        for profile, date in [
            (old, at(1)),
            (legacy, None),
            (new, at(20)),
            (middle, at(10)),
        ]:
            InterlockAccessGrant.objects.create(
                profile=profile, interlock=interlock, granted_date=date
            )
        return ["New", "Middle", "Old", "Legacy"]

    def test_on_the_trainer_page(self, trainer_client, grants):
        (managed,) = trainer_client.get(reverse("ManagedInterlocks")).json()

        assert [u["name"].split()[0] for u in managed["users"]] == grants

    def test_in_the_admin_roles_tab(self, admin_client, interlock, grants):
        (entry,) = admin_client.get(reverse("Interlocks")).json()

        assert [m["name"].split()[0] for m in entry["authorisedMembers"]] == grants
