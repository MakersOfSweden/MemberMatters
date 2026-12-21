# Subscriptions: decisions

The decisions behind how subscriptions behave, each with its reason and its effect.
[Behaviour](behaviour.md) states the rules these decisions produce;
[target](target.md) describes the end state and the phases that lead to it.

A decision that is reversed stays in this file, next to the decision that replaces
it. The git history dates each one.

## The model

**D1. One row per subscription, kept as history.** A subscription is one payer
paying for one tier, from start to end. A member who comes back, moves to another
tier, or moves to another payment provider gets a new `Subscription` row. A new
price within the same tier, or a switch between card and invoice with the same
provider, changes the row instead (D17). The old row keeps its state and, from
phase 1b, its payments. `cancelled` is final: a cancelled subscription never
becomes live again. Rows are never deleted, and neither is a member who has any:
the Django admin refuses to delete them.

Reason: MemberMatters' own clock, households and two tiers all read a member's past
subscriptions, so a row is never overwritten with a later one.

**D2. `Profile.current_subscription` is the subscription the member pays for.**
Which subscription gives a member access is a separate pointer, added with
households. The pointer is a unique nullable one-to-one column: MySQL, which
MemberMatters supports, ignores partial unique indexes, and a unique column keeps
one current subscription per member on every supported database.

**D17. A subscription is for a tier; its plan is the price it bills now.** Each
part owns one thing:

| Part | Owns | Changes |
| --- | --- | --- |
| Tier (`MemberTier`, a Stripe product) | What a subscription is for: today, a membership. | A subscription's tier never changes. |
| Plan (`PaymentPlan`, a Stripe price) | What is paid and how often: amount, currency and interval. | Fixed once a subscription has used it: a new price is a new plan. Lands with changing a price, after phase 4; until then an admin can still edit a plan's cost. |
| Subscription | Who pays, for which tier, at which plan now, its state and its dates. | Its plan can change to another plan of the same tier. |
| Payment | One invoice: its amount, and the plan it was paid under. | Final once paid or void. From phase 1b. |

The tier is the current plan's tier, so the rule needs no column of its own. While
the Profile columns are read, adoption follows it: a plan of the same tier updates
the current subscription in place, and a plan of another tier ends it and starts a
new one with the same Stripe subscription. Lands in phase 1a, with D4.

Reason: Stripe prices can't be changed, only replaced, and a member whose price
changes is still on the same subscription. The tier keeps the subscription's
identity; the plan on each payment keeps the history of what was paid at which
price. When subscriptions cover more than membership, the tier becomes a product.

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
rollback. A cancelled row is never changed to match: columns that differ from it
start a new row (D1, D9). A live current subscription also takes the billing
method on the Profile, which code from before the table writes there.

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
phase 1a. It keeps the rules of the older code, except where D8, D9 and D10 change
them.

**D8. The state decides which command applies, not the subscription ID.** Whether a
Stripe subscription ID exists says nothing about whether cancel or resume is the
right command. A member or admin command that acts on an existing subscription
calls Stripe with its ID, so without one the command is refused as a data error,
which the billing check reports. A missing plan is an error. Lands in phase 1a,
with D7. For an admin's cancel, D16 replaces this.

This changes what members and admins see only where the columns are
inconsistent:

- A cancelling subscription without a Stripe ID can no longer be resumed into a
  new Stripe subscription.
- An admin's cancel of a member whose columns name a plan or a live status but no
  Stripe ID is refused. It used to deactivate the member and leave the columns.
  *Reversed by D16.*
- A member whose columns name a plan, a Stripe subscription or a live status cannot
  sign up. Only the plan used to block a signup.

**D16. An admin's Make Member and Cancel membership work whatever the billing
columns say, unless Stripe refuses.** Where the columns are inconsistent, each
button still acts:

- Make Member changes access only: it activates the member and leaves the columns
  and rows as they are.
- Cancel membership without a Stripe ID deactivates the member and leaves the
  columns and rows as they are. This replaces D8's rule that refused it.
- Cancel membership where the columns say inactive but still name a Stripe
  subscription acts on that subscription, as for any member with a Stripe ID. If
  Stripe refuses, for instance because the subscription has already ended,
  nothing changes, and the admin is told that the cancel failed and to correct
  the columns in the Django admin before cancelling again.

Where the button's result leaves the columns inconsistent, its dialog warns the
admin that the billing check will keep reporting the member until the columns are
corrected in the Django admin. A member's own commands stay refused (D8). This
lasts until MemberMatters' own clock adds a subscription type for manual payments;
from then on Make Member starts a manual subscription instead, and the warnings
go.

Reason: admins need the buttons to work on inconsistent data, to keep their
flexibility. The billing check, not a refusal, makes sure the inconsistency gets
fixed.

**D9. An event that would make a cancelled current subscription live starts a new
subscription.** That is a payment, a member's cancel, and an admin's cancel at
period end: each takes the Stripe subscription the columns name to `active` or
`cancelling`. The cancelled row stays cancelled (D1), and the new row has the same
plan and Stripe ID. The columns end up as the older code leaves them, so this
lands in phase 1a (D5).

**D10. A subscription can be resumed only while it is `cancelling`.** That is, while
Stripe has it set to cancel at the end of the period. After it has ended, the member
signs up again. This removes the path that starts a new subscription when a member
with a plan but no subscription ID asks to resume. Lands in phase 1a, so that the
state alone decides every command (D8).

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
