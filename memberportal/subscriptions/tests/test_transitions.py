"""The transition table: what every event does in every status, written out here
a second time so that a change to the table has to change this file too."""

from types import SimpleNamespace

import pytest

from subscriptions.transitions import (
    AdminHeadsUp,
    Event,
    MemberButton,
    Outcome,
    Status,
    admin_heads_up,
    decide,
    member_button,
    status_of,
)

E, O = Event, Outcome

#                             none                pending          active            cancelling        cancelled
EXPECTED = {
    E.SIGN_UP: (O.START, O.REFUSE, O.REFUSE, O.REFUSE, O.REFUSE),
    E.CANCEL: (O.REFUSE, O.END, O.TO_CANCELLING, O.NOTHING, O.TO_CANCELLING),
    E.RESUME: (O.REFUSE, O.REFUSE, O.REFUSE, O.TO_ACTIVE, O.REFUSE),
    E.ADMIN_CANCEL_AT_PERIOD_END: (
        O.DEACTIVATE_ONLY,
        O.TO_CANCELLING,
        O.TO_CANCELLING,
        O.TO_CANCELLING,
        O.TO_CANCELLING,
    ),
    E.ADMIN_CANCEL_NOW: (O.DEACTIVATE_ONLY, O.END, O.END, O.END, O.END),
    E.PAYMENT: (O.NOTHING, O.TO_ACTIVE, O.NOTHING, O.NOTHING, O.TO_ACTIVE),
    E.ENDED: (O.NOTHING, O.END, O.END, O.END, O.END),
}

# Profile columns giving each status: (subscription_status, plan, Stripe ID).
COLUMNS = {
    Status.NONE: ("inactive", None, None),
    Status.PENDING: ("pending", 1, "sub_1"),
    Status.ACTIVE: ("active", 1, "sub_1"),
    Status.CANCELLING: ("cancelling", 1, "sub_1"),
    Status.CANCELLED: ("inactive", 1, "sub_1"),
}

STATUSES = list(COLUMNS)


def profile(subscription_status, plan_id, subscription_id):
    return SimpleNamespace(
        pk=1,
        subscription_status=subscription_status,
        membership_plan_id=plan_id,
        stripe_subscription_id=subscription_id,
    )


CELLS = [
    (event, status, outcomes[column])
    for event, outcomes in EXPECTED.items()
    for column, status in enumerate(STATUSES)
]


@pytest.mark.parametrize("event, status, expected", CELLS)
def test_every_event_in_every_status(event, status, expected):
    assert decide(profile(*COLUMNS[status]), event) is expected


def test_every_event_is_covered():
    assert set(EXPECTED) == set(Event)


@pytest.mark.parametrize(
    "columns, expected",
    [
        (("inactive", None, None), Status.NONE),
        (("inactive", None, ""), Status.NONE),
        (("inactive", 1, None), Status.CANCELLED),
        (("inactive", None, "sub_1"), Status.CANCELLED),
        (("pending", None, None), Status.PENDING),
        (("active", None, ""), Status.ACTIVE),
        (("cancelling", 1, "sub_1"), Status.CANCELLING),
    ],
)
def test_the_status_comes_from_the_columns(columns, expected):
    assert status_of(profile(*columns)) is expected


class TestWithoutAStripeId:
    """An event that acts on a subscription through Stripe needs its ID; the
    ID never chooses the outcome."""

    @pytest.mark.parametrize(
        "event, status",
        [
            (E.CANCEL, Status.PENDING),
            (E.CANCEL, Status.ACTIVE),
            (E.CANCEL, Status.CANCELLING),
            (E.CANCEL, Status.CANCELLED),
            (E.RESUME, Status.CANCELLING),
        ],
    )
    def test_a_members_event_is_refused(self, event, status):
        subscription_status, plan_id, _ = COLUMNS[status]

        assert decide(profile(subscription_status, plan_id, ""), event) is O.REFUSE

    @pytest.mark.parametrize(
        "event", [E.ADMIN_CANCEL_AT_PERIOD_END, E.ADMIN_CANCEL_NOW]
    )
    @pytest.mark.parametrize(
        "status",
        [Status.PENDING, Status.ACTIVE, Status.CANCELLING, Status.CANCELLED],
    )
    def test_an_admin_cancel_deactivates(self, event, status):
        subscription_status, plan_id, _ = COLUMNS[status]

        decided = decide(profile(subscription_status, plan_id, None), event)

        assert decided is O.DEACTIVATE_ONLY

    def test_a_sign_up_needs_none(self):
        assert decide(profile("inactive", None, None), E.SIGN_UP) is O.START

    def test_an_admin_cancel_with_no_subscription_deactivates(self):
        decided = decide(profile("inactive", None, None), E.ADMIN_CANCEL_NOW)

        assert decided is O.DEACTIVATE_ONLY


@pytest.mark.parametrize(
    "columns, expected",
    [
        (("inactive", None, None), None),
        (("inactive", None, ""), None),
        (("pending", 1, "sub_1"), None),
        (("active", 1, "sub_1"), None),
        (("cancelling", 1, "sub_1"), None),
        (("inactive", 1, "sub_1"), AdminHeadsUp.INACTIVE_WITH_STRIPE_SUBSCRIPTION),
        (("inactive", None, "sub_1"), AdminHeadsUp.INACTIVE_WITH_STRIPE_SUBSCRIPTION),
        (("inactive", 1, None), AdminHeadsUp.NO_STRIPE_SUBSCRIPTION),
        (("pending", 1, ""), AdminHeadsUp.NO_STRIPE_SUBSCRIPTION),
        (("active", None, None), AdminHeadsUp.NO_STRIPE_SUBSCRIPTION),
        (("cancelling", 1, None), AdminHeadsUp.NO_STRIPE_SUBSCRIPTION),
    ],
)
def test_what_an_admins_buttons_warn_about(columns, expected):
    assert admin_heads_up(profile(*columns)) is expected


@pytest.mark.parametrize(
    "event, columns, expected",
    [
        (E.CANCEL, ("active", 1, "sub_1"), MemberButton.ALLOWED),
        (E.CANCEL, ("cancelling", 1, "sub_1"), MemberButton.ALLOWED),
        (E.CANCEL, ("active", 1, None), MemberButton.REFUSED),
        (E.CANCEL, ("inactive", None, None), MemberButton.NO_SUBSCRIPTION),
        (E.RESUME, ("cancelling", 1, "sub_1"), MemberButton.ALLOWED),
        (E.RESUME, ("cancelling", 1, None), MemberButton.REFUSED),
        (E.RESUME, ("inactive", 1, None), MemberButton.REFUSED),
        (E.RESUME, ("inactive", 1, "sub_1"), MemberButton.REFUSED),
        (E.RESUME, ("inactive", None, None), MemberButton.NO_SUBSCRIPTION),
        (E.SIGN_UP, ("inactive", None, None), MemberButton.ALLOWED),
        (E.SIGN_UP, ("active", None, None), MemberButton.REFUSED),
        (E.SIGN_UP, ("inactive", None, "sub_1"), MemberButton.REFUSED),
    ],
)
def test_what_a_members_button_does(event, columns, expected):
    assert member_button(profile(*columns), event) is expected
