# Subscriptions: behaviour

The rules MemberMatters follows for a member's subscription: which events are
allowed in which state, what each event changes, and what always holds. They cover
the period while the Profile columns are still read, phases 1a to 3 in
[target](target.md).

Each rule is either **implemented**, and the code and tests match it, or
**decided**, and names the phase that builds it. The reasons are in
[decisions](decisions.md).

## Words

| Word | Meaning |
| --- | --- |
| Member | A `Profile`. |
| Subscription | One `Subscription` row: one member paying for one plan, from start to end. A row is never reused: a member who comes back gets a new one (D1). |
| Payer | The member a subscription bills. `Profile.current_subscription` is the subscription this member pays for, not the one that gives them access (D2). |
| Current subscription | The subscription `Profile.current_subscription` points at. A member has at most one. |
| Live | `active` or `cancelling`. |
| Access | `Profile.state`. It is separate from the subscription's state: a live subscription does not grant access by itself (see [Access](#access)). |
| Lock | `Profile.state_locked`: an admin's decision that outranks billing. |
| Billing check | The nightly integrity check, `manage.py check_stripe_drift`. It compares the Profile columns and the `Subscription` table with Stripe and with each other. |

## States

| State | Meaning | `Profile.subscription_status` |
| --- | --- | --- |
| `active` | Runs on and renews at the end of each period. | `active`, or `pending` |
| `cancelling` | Runs until the end of the paid period, then ends. | `cancelling` |
| `cancelled` | Over, and final: it never becomes live again (D1). | `inactive` |

An invoice signup is `pending` until its first invoice is paid. A pending
subscription is live: it is in a grace period for the first payment (D12). The
member gets access once it is paid. If Stripe ends it unpaid, the signup lapses.
*Implemented.*

`Subscription.legacy_status` keeps the column's four values, `pending` included,
until phase 1b derives the status from payments.

## Transitions

Each column is the state of the member's current subscription before the event;
"none" means the member has no current subscription.

| Event | none | `pending` | `active` | `cancelling` |
| --- | --- | --- | --- | --- |
| Member signs up | Starts one: `active` (card) or `pending` (invoice) | Refused | Refused | Refused |
| Member cancels | Refused | Ends it now: `cancelled` | `cancelling` | Stays `cancelling`; succeeds |
| Member resumes | Refused (D10) | Refused | Refused | `active` |
| Admin cancels at period end | Nothing to change; the member is deactivated | `cancelling` | `cancelling` | Stays `cancelling` |
| Admin cancels now | Nothing to change; the member is deactivated | `cancelled` | `cancelled` | `cancelled` |
| Stripe: invoice paid | Not current; admins are told about the payment | `active` | No change | No change |
| Stripe: subscription deleted | Not current; ignored | `cancelled` | `cancelled` | `cancelled` |

Two more Stripe events change no state. `invoice.payment_failed` emails the member.
`customer.subscription.updated` sends an invoice-billed member a reminder once
their invoice is past due, unless the member is locked.

Rules about the table:

- **The state alone decides whether an event is allowed** (D8). Whether a Stripe
  subscription ID exists does not choose the command. A live subscription without
  one is a data error: the billing check reports it, and the command is refused. A
  missing plan is an error. *Decided, phase 1a.* The current code checks the Profile
  columns in each view, some of them on the subscription ID.
- **One table in the code is the only source of these rules** (D7). The writer,
  `subscriptions/records.py`, refuses any event the table does not allow, and the
  views consult the table before calling Stripe. *Decided, phase 1a.*
- **Resuming is possible only while `cancelling`** (D10). *Decided, before phase 2.*
  The current code gives a member with a plan but no subscription ID a new
  subscription when they ask to resume.
- **A member may resume a cancellation made by an admin** (D11). An admin who wants
  to stop that locks the member. *Implemented.*
- **Stripe events about a subscription other than the member's current one are
  ignored**, except a paid subscription invoice, which admins are told about.
  *Implemented.* Phase 1b changes this: webhooks act on the subscription the event
  names.

### A current subscription that is cancelled

A member's current subscription can be `cancelled` only in data from before the
table: Profile columns that say `inactive` but still hold a Stripe subscription ID.
The billing check reports each one as `current_subscription_cancelled`, and an admin
corrects it (D14). Until then:

- A paid invoice for it starts a new subscription, and the old row stays cancelled
  (D9). *Decided, phase 1a.* The current code sets the old row back to `active`.
- Resuming is refused, because the subscription is not `cancelling`. *Implemented.*
- Signing up is refused, because the plan column is still set. *Implemented.*

## Stripe calls

| Event | Stripe |
| --- | --- |
| Member signs up | Creates the subscription. For invoice billing, finalises the first invoice so Stripe sends it at once. |
| Member cancels a pending signup | Deletes the subscription. |
| Member cancels an active subscription | Sets cancel at period end. |
| Member resumes | Clears cancel at period end. |
| Admin cancels at period end | Sets cancel at period end. |
| Admin cancels now | Deletes the subscription. |
| Stripe: subscription deleted | Voids the subscription's open invoices. |

While Stripe runs the clock, Stripe decides when a period ends and when a
`cancelling` subscription ends; MemberMatters follows its webhooks.

## Access

| Event | The member's access (`Profile.state`) |
| --- | --- |
| Member signs up, card | Activated if the signup requirements are met. |
| Member signs up, invoice | Waits for the first payment; the member is emailed that payment is awaited. |
| Stripe: invoice paid | Activated if not already active and the requirements are met; otherwise the member is told what is missing. |
| Member cancels a pending signup | The signup is cancelled. |
| Admin cancels now | Deactivated. |
| Stripe: subscription deleted | Deactivated. A signup that never activated lapses, and the member is emailed. |
| Cancelling at period end, resuming | No change until the subscription ends. |

**A lock outranks billing.** A locked member cannot sign up or resume. A payment does
not activate a locked member who is not active; admins are told instead. A
cancellation does not deactivate a locked member who is active. *Implemented.*

**After a subscription has ended**, a deactivated member's plan page shows the plan
picker. *Decided, before phase 2:* it offers "Become a member again" (D13).

## Rules that always hold

Each rule names the billing check finding that reports a break of it.

| Rule | Finding |
| --- | --- |
| A member has at most one live subscription. | `several_live_subscriptions` (critical) |
| The current subscription is live, or there is none. | `current_subscription_cancelled` (warning) |
| The Profile columns say what the current subscription says. | `mirror_mismatch` (critical) |
| A `cancelled` subscription never becomes live again (D1). | None |
| A subscription never changes its payer or its Stripe ID. | None; only the writer changes rows |
| Only `subscriptions/records.py` writes subscriptions and the three Profile columns. An edit of the columns in the Django admin is brought into the rows. | None |

## Known differences

Decided rules the current code does not follow yet.

| Rule | Current code | Lands in |
| --- | --- | --- |
| D9: a payment never revives a cancelled subscription | Sets the current cancelled row back to `active` | Phase 1a |
| D7, D8: one table decides, by state | Each view checks the columns, some on the subscription ID | Phase 1a |
| D10: resuming only while `cancelling` | Gives a member with a plan but no subscription ID a new subscription | Before phase 2 |
| D13: "Become a member again" | Shows the plan picker without that wording | Before phase 2 |

## Out of scope

- Which emails each event sends.
- MemberBucks and other one-off payments.
- MemberMatters' own clock, households and two tiers: see [target](target.md).
