"""The single writer: every function leaves the Profile columns exactly as the
code before the Subscription table did, None versus "" included, and the rows
saying the same. Each change is refused unless the transition table allows it."""

import pytest
from django.utils import timezone

from profile.models import Profile
from subscriptions import records
from subscriptions.models import Subscription
from subscriptions.transitions import Event, TransitionRefused
from tests.factories import PaymentPlanFactory, ProfileFactory

pytestmark = pytest.mark.django_db


def columns(profile):
    stored = Profile.objects.get(pk=profile.pk)
    return (
        stored.membership_plan_id,
        stored.stripe_subscription_id,
        stored.subscription_status,
    )


def locked(profile):
    return Profile.objects.select_for_update().get(pk=profile.pk)


def subscribed(status="active", subscription_id="sub_1", **fields):
    """A member as the code before the table left them, with no rows."""
    plan = fields.pop("membership_plan", None) or PaymentPlanFactory()
    return ProfileFactory(
        membership_plan=plan,
        stripe_subscription_id=subscription_id,
        subscription_status=status,
        adopt_billing_columns=False,
        **fields,
    )


class TestStart:
    def test_writes_the_columns_and_a_current_row(self):
        plan = PaymentPlanFactory()
        member = locked(ProfileFactory())

        started = records.start(
            member,
            external_ref="sub_new",
            plan=plan,
            billing_method="invoice",
            status="pending",
        )

        assert columns(member) == (plan.pk, "sub_new", "pending")
        assert Profile.objects.get(pk=member.pk).current_subscription == started
        started.refresh_from_db()
        assert started.state == Subscription.State.ACTIVE
        assert started.legacy_status == "pending"
        assert started.billing_method == "invoice"
        assert started.started_at is not None
        assert started.version == 1

    @pytest.mark.parametrize("status", ["pending", "active", "cancelling", "inactive"])
    def test_is_refused_while_the_member_has_a_subscription(self, status):
        member = subscribed(status=status)
        before = columns(member)

        with pytest.raises(TransitionRefused):
            records.start(
                locked(member),
                external_ref="sub_new",
                plan=PaymentPlanFactory(),
                billing_method="card",
                status="active",
            )

        assert columns(member) == before


class TestStatusChanges:
    def test_mark_cancelling_changes_only_the_status(self):
        member = subscribed()
        plan_id = member.membership_plan_id

        current = records.mark_cancelling(locked(member), Event.CANCEL)

        assert columns(member) == (plan_id, "sub_1", "cancelling")
        assert current.state == Subscription.State.CANCELLING

    def test_mark_active_resumes(self):
        member = subscribed(status="cancelling")
        plan_id = member.membership_plan_id

        current = records.mark_active(locked(member), Event.RESUME)

        assert columns(member) == (plan_id, "sub_1", "active")
        assert current.state == Subscription.State.ACTIVE

    def test_pending_reads_as_active(self):
        member = subscribed(status="pending")

        records.adopt_profile_columns(locked(member))

        assert member.subscriptions.get().state == Subscription.State.ACTIVE

    def test_each_write_bumps_the_version(self):
        member = subscribed()

        first = records.mark_cancelling(locked(member), Event.CANCEL).version
        second = records.mark_active(locked(member), Event.RESUME).version

        assert second == first + 1

    def test_needs_a_current_subscription(self):
        with pytest.raises(TransitionRefused):
            records.mark_cancelling(locked(ProfileFactory()), Event.CANCEL)

    def test_is_refused_where_the_table_says_so(self):
        member = subscribed(status="active")
        before = columns(member)

        with pytest.raises(TransitionRefused):
            records.mark_active(locked(member), Event.RESUME)

        assert columns(member) == before


class TestACancelledSubscriptionIsNeverRevived:
    """Columns saying inactive while still naming a subscription: the current
    subscription is cancelled, and an event that would make it live starts a
    new one instead (D9)."""

    @pytest.mark.parametrize(
        "change, event, status",
        [
            (records.mark_active, Event.PAYMENT, "active"),
            (records.mark_cancelling, Event.CANCEL, "cancelling"),
            (records.mark_cancelling, Event.ADMIN_CANCEL_AT_PERIOD_END, "cancelling"),
        ],
    )
    def test_a_new_subscription_takes_its_place(self, change, event, status):
        member = subscribed(status="inactive", billing_method="invoice")
        plan_id = member.membership_plan_id
        records.adopt_profile_columns(locked(member))
        old = Profile.objects.get(pk=member.pk).current_subscription

        new = change(locked(member), event)

        assert new.pk != old.pk
        assert Profile.objects.get(pk=member.pk).current_subscription == new
        assert (new.external_ref, new.plan_id, new.billing_method) == (
            "sub_1",
            plan_id,
            "invoice",
        )
        assert new.legacy_status == status
        assert new.started_at is not None
        old.refresh_from_db()
        assert old.state == Subscription.State.CANCELLED
        assert columns(member) == (plan_id, "sub_1", status)

    def test_a_resume_is_refused(self):
        member = subscribed(status="inactive")

        with pytest.raises(TransitionRefused):
            records.mark_active(locked(member), Event.RESUME)


class TestEnd:
    def test_clears_the_columns_to_none(self):
        member = subscribed()

        ended = records.end(locked(member), Event.ENDED)

        assert columns(member) == (None, None, "inactive")
        assert Profile.objects.get(pk=member.pk).current_subscription is None
        assert ended.state == Subscription.State.CANCELLED
        assert ended.cancelled_at is not None

    def test_keeps_the_ended_row(self):
        member = subscribed()

        records.end(locked(member), Event.ENDED)

        assert member.subscriptions.get().external_ref == "sub_1"

    def test_ends_a_current_subscription_that_is_cancelled(self):
        member = subscribed(status="inactive")

        records.end(locked(member), Event.ADMIN_CANCEL_NOW)

        assert columns(member) == (None, None, "inactive")
        assert Profile.objects.get(pk=member.pk).current_subscription is None

    def test_is_refused_with_nothing_current(self):
        member = ProfileFactory()

        with pytest.raises(TransitionRefused):
            records.end(locked(member), Event.ADMIN_CANCEL_NOW)

        assert columns(member) == (None, "", "inactive")


class TestAdoption:
    def test_copies_the_columns_verbatim(self):
        member = subscribed(status="pending", billing_method="invoice")
        before = columns(member)

        assert records.adopt_profile_columns(locked(member))

        assert columns(member) == before
        adopted = Profile.objects.get(pk=member.pk).current_subscription
        assert adopted.external_ref == "sub_1"
        assert adopted.legacy_status == "pending"
        assert adopted.billing_method == "invoice"
        assert adopted.plan_id == member.membership_plan_id
        assert adopted.started_at is None

    def test_is_idempotent(self):
        member = subscribed()
        records.adopt_profile_columns(locked(member))

        assert not records.adopt_profile_columns(locked(member))
        assert member.subscriptions.count() == 1

    def test_a_member_without_columns_gets_no_row(self):
        member = ProfileFactory()

        assert not records.adopt_profile_columns(locked(member))
        assert not member.subscriptions.exists()

    @pytest.mark.parametrize(
        "status, subscription_id, with_plan",
        [
            ("pending", "", False),
            ("cancelling", None, True),
            ("inactive", "sub_stale", False),
            ("inactive", None, True),
            ("active", "", True),
        ],
    )
    def test_inconsistent_columns_survive(self, status, subscription_id, with_plan):
        plan = PaymentPlanFactory() if with_plan else None
        member = ProfileFactory(
            membership_plan=plan,
            stripe_subscription_id=subscription_id,
            subscription_status=status,
            adopt_billing_columns=False,
        )
        before = columns(member)

        records.adopt_profile_columns(locked(member))
        records.sync_profile_mirror(locked(member))

        assert columns(member) == before

    def test_a_row_out_of_date_is_updated_in_place(self):
        member = subscribed()
        records.adopt_profile_columns(locked(member))
        Profile.objects.filter(pk=member.pk).update(subscription_status="cancelling")

        assert records.adopt_profile_columns(locked(member))

        current = member.subscriptions.get()
        assert current.legacy_status == "cancelling"
        assert current.state == Subscription.State.CANCELLING

    def test_a_cancelled_row_is_never_revived_in_place(self):
        # Columns saying inactive while still naming a subscription, then
        # edited back to active, as the billing check's advice leads an admin
        # to do in the Django admin.
        member = subscribed(status="inactive")
        records.adopt_profile_columns(locked(member))
        cancelled = Profile.objects.get(pk=member.pk).current_subscription
        Profile.objects.filter(pk=member.pk).update(subscription_status="active")

        records.adopt_profile_columns(locked(member))

        cancelled.refresh_from_db()
        assert cancelled.state == Subscription.State.CANCELLED
        current = Profile.objects.get(pk=member.pk).current_subscription
        assert current.pk != cancelled.pk
        assert current.state == Subscription.State.ACTIVE
        assert current.external_ref == "sub_1"

    def test_a_row_cancelled_in_place_records_when(self):
        member = subscribed()
        records.adopt_profile_columns(locked(member))
        Profile.objects.filter(pk=member.pk).update(subscription_status="inactive")

        records.adopt_profile_columns(locked(member))

        current = member.subscriptions.get()
        assert current.state == Subscription.State.CANCELLED
        assert current.cancelled_at is not None

    def test_another_subscription_id_closes_the_old_row(self):
        member = subscribed()
        records.adopt_profile_columns(locked(member))
        Profile.objects.filter(pk=member.pk).update(stripe_subscription_id="sub_2")

        records.adopt_profile_columns(locked(member))

        current = Profile.objects.get(pk=member.pk).current_subscription
        assert current.external_ref == "sub_2"
        old = member.subscriptions.get(external_ref="sub_1")
        assert old.state == Subscription.State.CANCELLED

    @pytest.mark.parametrize("status", ["pending", "active", "cancelling"])
    def test_a_cancelled_row_is_never_live_again(self, status):
        # Columns left inactive with a plan and a Stripe ID, then set back to
        # live in the Django admin, or by older code after a rollback.
        member = subscribed(status="inactive")
        records.adopt_profile_columns(locked(member))
        cancelled = Profile.objects.get(pk=member.pk).current_subscription
        Profile.objects.filter(pk=member.pk).update(subscription_status=status)

        assert records.adopt_profile_columns(locked(member))

        cancelled.refresh_from_db()
        assert cancelled.state == Subscription.State.CANCELLED
        assert cancelled.version == 1
        current = Profile.objects.get(pk=member.pk).current_subscription
        assert current != cancelled
        assert (current.plan_id, current.external_ref, current.legacy_status) == (
            cancelled.plan_id,
            "sub_1",
            status,
        )

    def test_a_cancelled_row_keeps_its_plan(self):
        member = subscribed(status="inactive")
        records.adopt_profile_columns(locked(member))
        cancelled = Profile.objects.get(pk=member.pk).current_subscription
        plan = cancelled.plan_id
        Profile.objects.filter(pk=member.pk).update(
            membership_plan=PaymentPlanFactory()
        )

        records.adopt_profile_columns(locked(member))

        cancelled.refresh_from_db()
        assert (cancelled.plan_id, cancelled.version) == (plan, 1)
        assert records.mirror_matches(locked(member))

    def test_a_plan_of_the_same_tier_updates_the_row_in_place(self):
        member = subscribed()
        records.adopt_profile_columns(locked(member))
        dearer = PaymentPlanFactory(member_tier=member.membership_plan.member_tier)
        Profile.objects.filter(pk=member.pk).update(membership_plan=dearer)

        assert records.adopt_profile_columns(locked(member))

        current = member.subscriptions.get()
        assert current.plan == dearer
        assert current.state == Subscription.State.ACTIVE
        assert current.version == 2

    def test_a_plan_of_another_tier_starts_a_new_subscription(self):
        member = subscribed()
        records.adopt_profile_columns(locked(member))
        first = Profile.objects.get(pk=member.pk).current_subscription
        other_tier = PaymentPlanFactory()
        Profile.objects.filter(pk=member.pk).update(membership_plan=other_tier)
        now = timezone.now()

        records.adopt_profile_columns(locked(member), now=now)

        first.refresh_from_db()
        assert first.plan == member.membership_plan
        assert first.state == Subscription.State.CANCELLED
        assert first.cancelled_at == now
        current = Profile.objects.get(pk=member.pk).current_subscription
        assert (current.plan, current.external_ref, current.state) == (
            other_tier,
            "sub_1",
            Subscription.State.ACTIVE,
        )
        assert current.started_at == now

    def test_a_new_row_for_the_same_stripe_subscription_starts_now(self):
        member = subscribed(status="inactive")
        records.adopt_profile_columns(locked(member))
        Profile.objects.filter(pk=member.pk).update(subscription_status="active")
        now = timezone.now()

        records.adopt_profile_columns(locked(member), now=now)

        assert Profile.objects.get(pk=member.pk).current_subscription.started_at == now

    def test_a_row_for_another_stripe_subscription_has_no_start(self):
        member = subscribed()
        records.adopt_profile_columns(locked(member))
        Profile.objects.filter(pk=member.pk).update(stripe_subscription_id="sub_2")

        records.adopt_profile_columns(locked(member))

        assert Profile.objects.get(pk=member.pk).current_subscription.started_at is None

    def test_a_live_row_takes_the_members_billing_method(self):
        member = subscribed()
        records.adopt_profile_columns(locked(member))
        Profile.objects.filter(pk=member.pk).update(billing_method="invoice")

        assert records.adopt_profile_columns(locked(member))

        current = member.subscriptions.get()
        assert (current.billing_method, current.version) == ("invoice", 2)
        assert not records.adopt_profile_columns(locked(member))

    def test_a_cancelled_row_keeps_its_billing_method(self):
        member = subscribed(status="inactive")
        records.adopt_profile_columns(locked(member))
        Profile.objects.filter(pk=member.pk).update(billing_method="invoice")

        assert not records.adopt_profile_columns(locked(member))

        assert member.subscriptions.get().billing_method == "card"

    def test_emptied_columns_close_the_row(self):
        member = subscribed()
        records.adopt_profile_columns(locked(member))
        Profile.objects.filter(pk=member.pk).update(
            membership_plan=None,
            stripe_subscription_id="",
            subscription_status="inactive",
        )

        records.adopt_profile_columns(locked(member))

        assert Profile.objects.get(pk=member.pk).current_subscription is None
        assert member.subscriptions.get().state == Subscription.State.CANCELLED


class TestWritersAdoptFirst:
    def test_a_member_without_a_row_is_adopted_then_changed(self):
        member = subscribed()

        records.mark_cancelling(locked(member), Event.CANCEL)

        current = member.subscriptions.get()
        assert current.legacy_status == "cancelling"
        assert current.external_ref == "sub_1"

    def test_columns_edited_past_the_writer_win(self):
        # What the code before the table did: write the status, leave the
        # rest as it found it.
        member = subscribed()
        records.adopt_profile_columns(locked(member))
        Profile.objects.filter(pk=member.pk).update(stripe_subscription_id="sub_2")

        records.mark_cancelling(locked(member), Event.CANCEL)

        assert columns(member)[1:] == ("sub_2", "cancelling")
