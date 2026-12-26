# Subscriptions: target

Where subscriptions are heading, and the phases that lead there: MemberMatters' own clock,
households, two tiers and changing a price. This file describes a direction; its details settle as
each phase is designed. A part that is decided is recorded in
[decisions](decisions.md) and, once it applies, in [behaviour](behaviour.md).

## Phases

| Phase | What it does |
| --- | --- |
| 1a. Subscription records | Adds the `Subscription` table, filled from the Profile columns, which stay as a mirror (D3). The billing check reads the table as a second source. |
| 1b. Payment records | Adds a `Payment` table, recorded from invoice webhooks and backfilled from Stripe together with each subscription's dates, and optionally its ended Stripe subscriptions as history. Once the status derived from subscriptions and payments has matched `legacy_status` for two weeks, the mirror writes the derived status and `legacy_status` is dropped. |
| 2. Shadow | New decision code runs alongside the older code, read-only: no emails, no charges, no writes. It records where its decisions differ from what the older code did. |
| 3. Readers on entitlement | Every reader of the Profile columns moves to helpers that answer which subscription covers a member and whether it entitles them. |
| 4. Core goes live | The new decision code becomes the writer for Stripe subscriptions, behind a flag, and webhooks become evidence it acts on. The billing check's two sources swap roles. |
| 5. Retire | The Profile columns, and the billing check's source that reads them, are dropped. |

Where each logic change lands (D6):

| When | Logic changes |
| --- | --- |
| Phase 1a | The transition table, deciding by state (D7, D8). An event that would make a cancelled current subscription live starts a new one (D9). Resuming only while `cancelling` (D10). An admin's Make Member and Cancel membership work whatever the columns say, with a warning (D16). |
| Phase 1b | Webhooks act on the subscription the event names, found by its Stripe ID. The status written to the Profile is derived from subscriptions and payments. |
| Before phase 2 | "Become a member again" (D13). |
| After phase 4 | MemberMatters' own clock, households, two tiers and changing a price. |

## MemberMatters' own clock

- MemberMatters keeps each subscription's period dates. A scheduled tick moves
  subscriptions on with time: it starts the next period with an unpaid payment,
  ends a `cancelling` subscription once `cancel_at` has passed, and ends a grace
  period.
- The clock belongs to the payment provider, not to the site. Stripe keeps running
  its own clock for the subscriptions it holds; manual payments and one-off Stripe
  charges run on MemberMatters' clock.
- The states stay `active`, `cancelling` and `cancelled`. A pending subscription
  becomes an `active` subscription whose first payment is unpaid and still within
  grace (D12).
- Cancelling sets `cancel_at`; resuming clears it and moves the subscription back
  to `active`. On MemberMatters' clock both are local: no provider is told (D15).
- The grace period, how long access survives after a payment's due date, is a
  setting and can differ by provider.
- An admin's Make Member starts a manual subscription. The warnings on Make
  Member and Cancel membership (D16) go, with `admin_heads_up()` in
  `subscriptions/transitions.py` and the `billingHeadsUp` field it fills.

## Households

- One payer covers several members with one subscription. MemberMatters records who
  is covered, in a `Seat` table; Stripe only knows the payer. A solo membership is a
  household of one.
- `Profile.current_subscription` stays the subscription the member pays for (D2).
  `Profile.current_seat` points at what covers them.

## Two tiers

- A member can hold two live subscriptions: one for membership and one for door
  access. `Subscription.kind` records which, copied from the plan's tier when the
  subscription is created.
- Two pointers, `current_membership_subscription` and
  `current_access_subscription`, replace `current_subscription`. `Profile.state`
  gains `member`: membership paid, no door access.
- Each cancellation records its cause: `member_cancel`, `admin_cancel` or
  `membership_lapsed`. When membership is lost, the access subscription moves to
  `cancelling` with `membership_lapsed`.

## Changing a price

- A plan is fixed once a subscription has used it (D17). Changing a price creates a
  new plan, with a new Stripe price, that names the plan it replaces. The chain of
  replaced plans is the history of one price, such as a tier's monthly price.
- Editing a plan's cost in place goes. Today it changes the cost MemberMatters
  shows, while Stripe keeps charging the old price.
- Members on the replaced plan move to the new one, for example at their next
  renewal, without a new subscription: the tier stays the same (D17). Their
  payments keep the plan each was paid under.
- It needs MemberMatters to be the writer for Stripe subscriptions, from phase 4.

## Constraints on earlier phases

These parts of the target shape what earlier phases build:

- `cancelled` is final (D1, D9), because all three outcomes read a member's past
  subscriptions.
- `current_subscription` is the payer's subscription (D2), so households add a
  pointer instead of changing this one.
- The transition table (D7) is keyed by state. Two tiers key it by kind and state,
  so the table is built to take a second key.
- "A member has at most one live subscription" becomes "at most one per kind" with
  two tiers, and the billing check changes with it.
- A subscription is for a tier, and its plan can change within it (D17). Two tiers
  read the kind from that tier, and when subscriptions cover more than membership
  the tier becomes a product.
