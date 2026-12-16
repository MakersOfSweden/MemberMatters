"""Which subscription events are allowed in which status, and what each one does.

This table is the only source of those rules (docs/design/subscriptions,
decision D7). The writer in records.py refuses any change the table does not
allow, and the billing views and webhooks ask it before they call Stripe.

The member's status decides the outcome, never whether a Stripe subscription ID
happens to be set (D8). An event that acts on an existing subscription through
Stripe needs that ID, though, so without it the event is refused as a data
error, which the billing check reports.

While the Profile columns are read they are authoritative (D4), so the status
is worked out from them. Two tiers will key the table by subscription kind as
well as by status.
"""

import enum


class Status(str, enum.Enum):
    """A member's subscription status, as the Profile columns give it."""

    # No current subscription.
    NONE = "none"
    # An invoice signup awaiting its first payment: live, in its grace period.
    PENDING = "pending"
    ACTIVE = "active"
    CANCELLING = "cancelling"
    # A current subscription that is cancelled: only in data from before the
    # Subscription table, columns saying inactive but still naming a
    # subscription.
    CANCELLED = "cancelled"


class Event(str, enum.Enum):
    SIGN_UP = "sign_up"
    CANCEL = "cancel"
    RESUME = "resume"
    ADMIN_CANCEL_AT_PERIOD_END = "admin_cancel_at_period_end"
    ADMIN_CANCEL_NOW = "admin_cancel_now"
    # Stripe's invoice.paid for the member's current subscription.
    PAYMENT = "payment"
    # Stripe's customer.subscription.deleted for the member's current
    # subscription.
    ENDED = "ended"


class Outcome(str, enum.Enum):
    START = "start"
    TO_ACTIVE = "to_active"
    TO_CANCELLING = "to_cancelling"
    END = "end"
    # Allowed, and changes nothing.
    NOTHING = "nothing"
    # No subscription to change; an admin's cancel deactivates the member.
    DEACTIVATE_ONLY = "deactivate_only"
    REFUSE = "refuse"


class TransitionRefused(Exception):
    """A change was asked for that the table does not allow."""

    def __init__(self, profile, event, outcome):
        super().__init__(
            f"{event.value} is not allowed for profile {profile.pk} "
            f"({status_of(profile).value}): {outcome.value}."
        )
        self.event = event
        self.outcome = outcome


S, O = Status, Outcome

TABLE = {
    Event.SIGN_UP: {
        S.NONE: O.START,
        S.PENDING: O.REFUSE,
        S.ACTIVE: O.REFUSE,
        S.CANCELLING: O.REFUSE,
        S.CANCELLED: O.REFUSE,
    },
    Event.CANCEL: {
        S.NONE: O.REFUSE,
        S.PENDING: O.END,
        S.ACTIVE: O.TO_CANCELLING,
        S.CANCELLING: O.NOTHING,
        S.CANCELLED: O.TO_CANCELLING,
    },
    Event.RESUME: {
        S.NONE: O.REFUSE,
        S.PENDING: O.REFUSE,
        S.ACTIVE: O.REFUSE,
        S.CANCELLING: O.TO_ACTIVE,
        S.CANCELLED: O.REFUSE,
    },
    Event.ADMIN_CANCEL_AT_PERIOD_END: {
        S.NONE: O.DEACTIVATE_ONLY,
        S.PENDING: O.TO_CANCELLING,
        S.ACTIVE: O.TO_CANCELLING,
        S.CANCELLING: O.TO_CANCELLING,
        S.CANCELLED: O.TO_CANCELLING,
    },
    Event.ADMIN_CANCEL_NOW: {
        S.NONE: O.DEACTIVATE_ONLY,
        S.PENDING: O.END,
        S.ACTIVE: O.END,
        S.CANCELLING: O.END,
        S.CANCELLED: O.END,
    },
    Event.PAYMENT: {
        S.NONE: O.NOTHING,
        S.PENDING: O.TO_ACTIVE,
        S.ACTIVE: O.NOTHING,
        S.CANCELLING: O.NOTHING,
        S.CANCELLED: O.TO_ACTIVE,
    },
    Event.ENDED: {
        S.NONE: O.NOTHING,
        S.PENDING: O.END,
        S.ACTIVE: O.END,
        S.CANCELLING: O.END,
        S.CANCELLED: O.END,
    },
}

del S, O

# Member and admin events that act on an existing subscription by calling
# Stripe with its ID. Webhook events always concern the subscription whose ID
# the member's columns hold.
NEEDS_STRIPE_ID = frozenset(
    {
        Event.CANCEL,
        Event.RESUME,
        Event.ADMIN_CANCEL_AT_PERIOD_END,
        Event.ADMIN_CANCEL_NOW,
    }
)

# The outcomes that need no existing subscription.
WITHOUT_SUBSCRIPTION = frozenset(
    {Outcome.START, Outcome.DEACTIVATE_ONLY, Outcome.REFUSE}
)

STATUS_FOR_COLUMN = {
    "pending": Status.PENDING,
    "active": Status.ACTIVE,
    "cancelling": Status.CANCELLING,
    "inactive": Status.CANCELLED,
}


def status_of(profile):
    """The member's status, from the Profile columns."""
    if (
        profile.subscription_status == "inactive"
        and not profile.stripe_subscription_id
        and profile.membership_plan_id is None
    ):
        return Status.NONE
    return STATUS_FOR_COLUMN[profile.subscription_status]


def decide(profile, event):
    """What `event` does to the member's subscription."""
    outcome = TABLE[event][status_of(profile)]
    if (
        event in NEEDS_STRIPE_ID
        and outcome not in WITHOUT_SUBSCRIPTION
        and not profile.stripe_subscription_id
    ):
        return Outcome.REFUSE
    return outcome
