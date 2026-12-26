"""The single writer for subscriptions, and for the Profile columns mirroring them.

Every change to a member's subscription goes through a function here. Each
updates the member's Subscription rows and then calls sync_profile_mirror(),
which writes the three Profile columns every reader still uses:
membership_plan, stripe_subscription_id and subscription_status. Nothing else
assigns those columns.

Each change names the event that causes it, and is refused unless the
transition table (transitions.py) allows it for the member's status.

Callers hold the member's Profile row lock (select_for_update) and pass that
locked instance. Nothing here takes a lock of its own.

While readers use the columns, the columns win any disagreement. Each change
first adopts them (adopt_profile_columns), so a member whose rows are missing
or out of date is brought into line before the change is made: a member from
before this table existed, one edited in the Django admin, or one written by
older code after a rollback. That way the columns always end up exactly as the
code before this table left them.
"""

import logging

from django.db.models import Q
from django.utils import timezone

from . import transitions
from .models import Subscription
from .transitions import Event, Outcome

logger = logging.getLogger("billing")

# How each Profile.subscription_status value reads as a Subscription state.
STATE_FOR_STATUS = {
    "active": Subscription.State.ACTIVE,
    # An invoice signup waiting for its first payment, which Stripe already
    # counts as active.
    "pending": Subscription.State.ACTIVE,
    "cancelling": Subscription.State.CANCELLING,
    "inactive": Subscription.State.CANCELLED,
}

MIRRORED_FIELDS = ("membership_plan", "stripe_subscription_id", "subscription_status")

# The Profile fields adoption reads: the mirrored columns, and the billing
# method, which code from before the table keeps on Profile and a live
# subscription follows. Edits to any of them bring the rows into line.
ADOPTED_FIELDS = (*MIRRORED_FIELDS, "billing_method")


def mirror_values(subscription):
    """The mirrored columns, by attribute name, while `subscription` is current."""
    if subscription is None:
        return {
            "membership_plan_id": None,
            "stripe_subscription_id": None,
            "subscription_status": "inactive",
        }
    return {
        "membership_plan_id": subscription.plan_id,
        "stripe_subscription_id": subscription.external_ref,
        "subscription_status": subscription.legacy_status,
    }


def has_billing_columns(profile):
    """Whether the mirrored columns describe a subscription at all."""
    return transitions.status_of(profile) is not transitions.Status.NONE


def has_billing_columns_q():
    """Members with billing columns or a current subscription: everyone whose
    rows and columns could disagree."""
    return (
        (Q(stripe_subscription_id__isnull=False) & ~Q(stripe_subscription_id=""))
        | ~Q(subscription_status="inactive")
        | Q(membership_plan__isnull=False)
        | Q(current_subscription__isnull=False)
    )


def mirror_matches(profile):
    """Whether the columns say what the member's current subscription says.

    Without a current subscription the columns need only be empty: a member
    who never subscribed has "" where one whose subscription ended has None.
    """
    current = profile.current_subscription
    if current is None:
        return not has_billing_columns(profile)
    return all(
        getattr(profile, attribute) == value
        for attribute, value in mirror_values(current).items()
    )


def billing_method_matches(profile):
    """Whether the member's live current subscription, if any, has the billing
    method on their profile. A cancelled one keeps the method it ended with."""
    current = profile.current_subscription
    return (
        current is None
        or current.state == Subscription.State.CANCELLED
        or current.billing_method == profile.billing_method
    )


def needs_adoption(profile):
    """Whether adopt_profile_columns would change anything."""
    return not (mirror_matches(profile) and billing_method_matches(profile))


def _save(subscription):
    subscription.version += 1
    subscription.save()


def _set_status(subscription, status):
    subscription.legacy_status = status
    subscription.state = STATE_FOR_STATUS[status]


def _close(subscription, now):
    _set_status(subscription, "inactive")
    if subscription.cancelled_at is None:
        subscription.cancelled_at = now
    _save(subscription)


def _same_tier(subscription, profile):
    """Whether the columns' plan is a plan of the subscription's tier (D17).

    A plan missing on either side is a correction of inconsistent columns, not
    a move to another tier.
    """
    if (
        subscription.plan_id is None
        or profile.membership_plan_id is None
        or subscription.plan_id == profile.membership_plan_id
    ):
        return True
    return subscription.plan.member_tier_id == profile.membership_plan.member_tier_id


def adopt_profile_columns(profile, now=None):
    """Bring the member's subscription rows in line with the Profile columns.

    Returns whether anything changed. Writes rows and the current pointer,
    never the columns.
    """
    if mirror_matches(profile):
        return _adopt_billing_method(profile)

    now = now or timezone.now()
    current = profile.current_subscription
    if (
        current is not None
        and current.state != Subscription.State.CANCELLED
        and has_billing_columns(profile)
        and current.external_ref == profile.stripe_subscription_id
        and _same_tier(current, profile)
    ):
        # The same subscription, with another plan of its tier or another
        # status. A cancelled one is never changed (D1), and a subscription
        # keeps its tier (D17): columns that differ from either start a new
        # row below, as a payment would (D9).
        current.plan_id = profile.membership_plan_id
        current.billing_method = profile.billing_method
        _set_status(current, profile.subscription_status)
        if current.state == Subscription.State.CANCELLED:
            current.cancelled_at = current.cancelled_at or now
        _save(current)
        logger.warning(
            "Updated subscription %s of profile %s from its billing columns.",
            current.pk,
            profile.pk,
        )
        return True

    if current is not None and current.state != Subscription.State.CANCELLED:
        _close(current, now)
    if has_billing_columns(profile):
        # A row taking over the Stripe subscription of the one it replaces
        # starts now, as one started by a payment does (D9). Otherwise when it
        # started is unknown.
        same_stripe_subscription = (
            current is not None
            and bool(current.external_ref)
            and current.external_ref == profile.stripe_subscription_id
        )
        adopted = Subscription(
            payer=profile,
            plan_id=profile.membership_plan_id,
            external_ref=profile.stripe_subscription_id,
            billing_method=profile.billing_method,
            started_at=now if same_stripe_subscription else None,
        )
        _set_status(adopted, profile.subscription_status)
        _save(adopted)
    else:
        adopted = None
    profile.current_subscription = adopted
    profile.save(update_fields=["current_subscription"])
    logger.warning(
        "Adopted the billing columns of profile %s: subscription %s replaces %s.",
        profile.pk,
        adopted.pk if adopted else None,
        current.pk if current else None,
    )
    return True


def _adopt_billing_method(profile):
    """Give a live current subscription the billing method on the profile: the
    same subscription can move between card and invoice (D17)."""
    if billing_method_matches(profile):
        return False
    current = profile.current_subscription
    current.billing_method = profile.billing_method
    _save(current)
    logger.warning(
        "Updated the billing method of subscription %s of profile %s.",
        current.pk,
        profile.pk,
    )
    return True


def sync_profile_mirror(profile):
    """Write the mirrored columns from the member's current subscription."""
    for attribute, value in mirror_values(profile.current_subscription).items():
        setattr(profile, attribute, value)
    profile.save(update_fields=["current_subscription", *MIRRORED_FIELDS])


def _require(profile, event, outcome, now):
    """Adopt the columns, then refuse unless `event` has `outcome`."""
    adopt_profile_columns(profile, now)
    decided = transitions.decide(profile, event)
    if decided is not outcome:
        raise transitions.TransitionRefused(profile, event, decided)


def start(profile, *, external_ref, plan, billing_method, status, now=None):
    """Record a subscription the member has just signed up for, as their current
    one. `status` is the Profile.subscription_status it starts with.
    """
    now = now or timezone.now()
    _require(profile, Event.SIGN_UP, Outcome.START, now)

    subscription = Subscription(
        payer=profile,
        plan=plan,
        external_ref=external_ref,
        billing_method=billing_method,
        started_at=now,
    )
    _set_status(subscription, status)
    _save(subscription)
    profile.current_subscription = subscription
    sync_profile_mirror(profile)
    return subscription


def _change_status(profile, event, outcome, status, now):
    now = now or timezone.now()
    _require(profile, event, outcome, now)
    current = profile.current_subscription
    if current.state == Subscription.State.CANCELLED:
        # A cancelled subscription is never live again (D9): a new one takes
        # its place, for the same plan and Stripe subscription, so the columns
        # end up as the code before the table left them. Like every live
        # subscription, it is billed the way the member is (D4); the cancelled
        # one keeps the way it ended with.
        current = Subscription(
            payer=profile,
            plan_id=current.plan_id,
            external_ref=current.external_ref,
            billing_method=profile.billing_method,
            started_at=now,
        )
        profile.current_subscription = current
    _set_status(current, status)
    _save(current)
    sync_profile_mirror(profile)
    return current


def mark_cancelling(profile, event, now=None):
    """The member's subscription is set to end with its paid period."""
    return _change_status(profile, event, Outcome.TO_CANCELLING, "cancelling", now)


def mark_active(profile, event, now=None):
    """The member's subscription runs on: resumed, or paid for."""
    return _change_status(profile, event, Outcome.TO_ACTIVE, "active", now)


def end(profile, event, now=None):
    """End the member's current subscription now, and return it."""
    now = now or timezone.now()
    _require(profile, event, Outcome.END, now)
    ended = profile.current_subscription
    _close(ended, now)
    profile.current_subscription = None
    sync_profile_mirror(profile)
    return ended
