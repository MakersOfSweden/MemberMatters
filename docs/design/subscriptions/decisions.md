# Subscriptions: decisions

The decisions behind how subscriptions behave, each with its reason and its effect.
[Behaviour](behaviour.md) states the rules these decisions produce;
[target](target.md) describes the end state and the phases that lead to it.

A decision that is reversed stays in this file, next to the decision that replaces
it. The git history dates each one.

## The model

**D1. One row per subscription, kept as history.** A member who comes back, or who
moves to another payment method, gets a new `Subscription` row. The old row keeps
its state and, from phase 1b, its payments. `cancelled` is final: a cancelled
subscription never becomes live again.

Reason: MemberMatters' own clock, households and two tiers all read a member's past
subscriptions, so a row is never overwritten with a later one.

**D2. `Profile.current_subscription` is the subscription the member pays for.**
Which subscription gives a member access is a separate pointer, added with
households. The pointer is a unique nullable one-to-one column: MySQL, which
MemberMatters supports, ignores partial unique indexes, and a unique column keeps
one current subscription per member on every supported database.

## Coexistence with the Profile columns

Until phase 5, code written before the `Subscription` table reads three Profile
columns: `membership_plan`, `stripe_subscription_id` and `subscription_status`.
After a rollback, that older code also writes them.

**D3. The three columns are a mirror with a single writer.** Only
`subscriptions/records.py` writes them, from the member's current subscription.

Reason: about twenty readers and many ORM filters use the columns. The mirror keeps
them working unchanged until phase 3 moves them.

**D4. While the columns are read, they are authoritative.** Before every change, the
writer brings the member's rows in line with the columns. That takes in members from
before the table, edits made in the Django admin, and writes by older code after a
rollback.

**D5. While the columns are read, the rows hold nothing the columns cannot
express.** Before phase 4, a change is allowed only if it is one of these kinds:

| Kind of change | Allowed before phase 4 |
| --- | --- |
| Adds data the columns never held, such as history rows and dates | Yes |
| Changes only rows, and leaves the columns as the older code would leave them | Yes |
| Changes what an endpoint or webhook does, with a result the columns can express | Yes; a rollback restores the earlier rule |
| Rewrites existing column values | Only as an explicit data fix that the older code also reads correctly, never inside a schema migration |
| Needs state the columns cannot hold | No |

Reason: when the rows say something the columns cannot, the next write takes the
columns in again (D4) and undoes it, and the billing check reports a mismatch.

**D6. Each logic change lands in the phase its kind allows.** A change whose result
the columns can express lands as soon as it is ready. If members or admins can see
it, it lands before phase 2. A change that needs state only the rows hold lands
after phase 4.

Reason: phase 2 compares the new decision code with what the older code does.
Making visible rule changes in the older code first keeps that comparison clean:
every difference it reports is a defect, not a planned change.

## Transitions

**D7. One transition table is the only source of what is allowed in which state.**
It maps each state and event to a result or a refusal. The writer refuses anything
the table does not allow, and the views consult it before calling Stripe. Lands in
phase 1a, matching the rules of the older code exactly.

**D8. The state decides which command applies, not the subscription ID.** Whether a
Stripe subscription ID exists says nothing about whether cancel or resume is the
right command. A live subscription without one is a data error: the billing check
reports it, and the command is refused. A missing plan is an error. Lands in phase
1a, with D7.

**D9. A payment for a current subscription that is cancelled starts a new
subscription.** The cancelled row stays cancelled (D1). The columns end up as the
older code leaves them, so this lands in phase 1a (D5).

**D10. A subscription can be resumed only while it is `cancelling`.** That is, while
Stripe has it set to cancel at the end of the period. After it has ended, the member
signs up again. This removes the path that starts a new subscription when a member
with a plan but no subscription ID asks to resume. Visible to members, so it lands
before phase 2 (D6).

**D11. A member may resume a cancellation made by an admin.** An admin who wants to
stop a member from resuming or signing up locks the member.

**D12. A pending subscription is live.** An invoice signup waiting for its first
payment is in a grace period for that payment. It stays live when other payment
methods arrive. MemberMatters' own clock gives the grace period an end date.

**D13. After a subscription has ended, the plan page offers "Become a member
again".** It leads to signup. Visible to members, so it lands before phase 2 (D6).

**D14. An admin, not a migration, corrects a current subscription that is
cancelled.** Such a subscription exists only in data from before the table: columns
that say `inactive` but still hold a Stripe subscription ID. The billing check
reports each one. An admin decides each case, because Stripe may still be charging
that member. Correcting one rewrites column values, which D5 allows only as an
explicit data fix.

## MemberMatters' own clock

**D15. On MemberMatters' own clock, resuming is a local change.** It moves the subscription
back to `active` and clears `cancel_at`; no payment provider is told. This applies
after phase 4, to subscriptions on MemberMatters' clock. While Stripe runs the clock, resuming
clears Stripe's cancel at period end.
