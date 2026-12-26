"""Which subscription events are allowed in which status, and what each one does.

This table is the only source of those rules (docs/design/subscriptions,
decision D7). The writer in records.py refuses any change the table does not
allow, and the billing views and webhooks ask it before they call Stripe.

The member's status decides the outcome, never whether a Stripe subscription ID
happens to be set (D8). An event that acts on an existing subscription through
Stripe needs that ID, though. Without it a member's event is refused as a data
error, which the billing check reports, and an admin's cancel deactivates the
member and leaves the columns as they are (D16).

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
    # No subscription to change, or no Stripe ID to change it by: an admin's
    # cancel deactivates the member and leaves the columns.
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
# Stripe with its ID, and what each does without one. Webhook events always
# concern the subscription whose ID the member's columns hold.
WITHOUT_STRIPE_ID = {
    Event.CANCEL: Outcome.REFUSE,
    Event.RESUME: Outcome.REFUSE,
    Event.ADMIN_CANCEL_AT_PERIOD_END: Outcome.DEACTIVATE_ONLY,
    Event.ADMIN_CANCEL_NOW: Outcome.DEACTIVATE_ONLY,
}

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
        event in WITHOUT_STRIPE_ID
        and outcome not in WITHOUT_SUBSCRIPTION
        and not profile.stripe_subscription_id
    ):
        return WITHOUT_STRIPE_ID[event]
    return outcome


class MemberButton(str, enum.Enum):
    """What a member's plan page does with the button for an event."""

    ALLOWED = "allowed"
    # Refused while the columns name a subscription: the page asks the member
    # to contact the organisers instead.
    REFUSED = "refused"
    # Refused because there is no subscription at all, as for a member made a
    # member by hand: the page leaves the button out.
    NO_SUBSCRIPTION = "no_subscription"


def member_button(profile, event):
    """Whether the member's button for `event` works, and if not, why."""
    if decide(profile, event) is not Outcome.REFUSE:
        return MemberButton.ALLOWED
    if status_of(profile) is Status.NONE:
        return MemberButton.NO_SUBSCRIPTION
    return MemberButton.REFUSED


class AdminHeadsUp(str, enum.Enum):
    """Why an admin's Make Member or Cancel membership warns (D16). These go
    once MemberMatters' own clock adds a subscription type for manual payments."""

    # Columns saying inactive but still naming a Stripe subscription.
    INACTIVE_WITH_STRIPE_SUBSCRIPTION = "inactive_with_stripe_subscription"
    # Columns naming a plan or status, but no Stripe subscription: an admin's
    # cancel only deactivates the member.
    NO_STRIPE_SUBSCRIPTION = "no_stripe_subscription"


def admin_heads_up(profile):
    """What an admin's buttons should warn about for this member, if anything."""
    status = status_of(profile)
    if status is Status.CANCELLED and profile.stripe_subscription_id:
        return AdminHeadsUp.INACTIVE_WITH_STRIPE_SUBSCRIPTION
    if (
        status is not Status.NONE
        and decide(profile, Event.ADMIN_CANCEL_NOW) is Outcome.DEACTIVATE_ONLY
    ):
        return AdminHeadsUp.NO_STRIPE_SUBSCRIPTION
    return None
