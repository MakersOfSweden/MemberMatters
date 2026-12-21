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
| Subscription | One `Subscription` row: one payer paying for one tier, from start to end. A row is never reused: a member who comes back gets a new one (D1). |
| Tier | `MemberTier`, a Stripe product: what a subscription is for. A subscription's tier never changes (D17). |
| Plan | `PaymentPlan`, a Stripe price: what is paid and how often. A subscription's plan is the price it bills now, and can change to another plan of the same tier (D17). |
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
"none" means the member has no current subscription. The table is
`subscriptions/transitions.py`; this one says the same in words.

A current subscription is `cancelled` only in data from before the
`Subscription` table: Profile columns that say `inactive` but still name a plan or
a Stripe subscription. The billing check reports each one as
`current_subscription_cancelled`, and an admin corrects it (D14).

| Event | none | `pending` | `active` | `cancelling` | `cancelled` |
| --- | --- | --- | --- | --- | --- |
| Member signs up | Starts one: `active` (card) or `pending` (invoice) | Refused | Refused | Refused | Refused |
| Member cancels | Refused | Ends it now: `cancelled` | `cancelling` | Stays `cancelling`; succeeds | A new subscription, `cancelling` (D9) |
| Member resumes | Refused | Refused | Refused | `active` | Refused (D10) |
| Admin cancels at period end | Nothing to change; the member is deactivated | `cancelling` | `cancelling` | Stays `cancelling` | A new subscription, `cancelling` (D9) |
| Admin cancels now | Nothing to change; the member is deactivated | `cancelled` | `cancelled` | `cancelled` | Ends it; no current subscription |
| Stripe: invoice paid | Not current; admins are told about the payment | `active` | No change | No change | A new subscription, `active` (D9) |
| Stripe: subscription deleted | Not current; ignored | `cancelled` | `cancelled` | `cancelled` | Ends it; no current subscription |

Two more Stripe events change no state. `invoice.payment_failed` emails the member.
`customer.subscription.updated` sends an invoice-billed member a reminder once
their invoice is past due, unless the member is locked.

Rules about the table:

- **One table in the code is the only source of these rules** (D7). The writer,
  `subscriptions/records.py`, refuses any event the table does not allow, and the
  views and webhooks consult the table before calling Stripe. *Implemented.*
- **The state alone decides whether an event is allowed** (D8). Whether a Stripe
  subscription ID exists does not choose the command. A member's command that acts
  on an existing subscription calls Stripe with its ID, so without one it is
  refused as a data error, which the billing check reports
  (`status_without_subscription`). A missing plan is an error. *Implemented.*
- **An admin's buttons work whatever the columns say, unless Stripe refuses**
  (D16). An admin's cancel without a Stripe ID, at period end or now, deactivates
  the member and leaves the columns and rows as they are. *Implemented.* A cancel
  that Stripe refuses changes nothing, and the admin's dialog says it failed.
  *Implemented.* Make Member and Cancel membership warn the admin where the result
  leaves the columns inconsistent: both when the columns say inactive but still
  name a Stripe subscription, and Cancel membership when there is no Stripe ID to
  cancel by. The warnings come from `admin_heads_up()` in
  `subscriptions/transitions.py`. *Implemented.*
- **A cancelled subscription is never live again** (D9). An event that would make
  one live starts a new subscription with the same plan and Stripe ID, and the
  cancelled row stays cancelled. *Implemented.*
- **Columns that differ from a cancelled current subscription start a new one**
  (D4, D9), such as a status set back to `active` in the Django admin, or by older
  code after a rollback. The cancelled row keeps its plan and status. *Implemented.*
- **A subscription keeps its tier** (D17). Columns naming another plan of the same
  tier update the current subscription in place. Columns naming a plan of another
  tier end it and start a new one with the same Stripe subscription.
  *Implemented.*
- **Adoption records when it ends or starts a subscription.** A subscription the
  columns end ends now, and a new one that takes over the same Stripe subscription
  starts now. *Implemented.*
- **Resuming is possible only while `cancelling`** (D10). After a subscription has
  ended, the member signs up again. *Implemented.*
- **A member may resume a cancellation made by an admin** (D11). An admin who wants
  to stop that locks the member. *Implemented.*
- **A member learns that a command is refused before trying it.** Where the table
  refuses a member's sign up, cancel or resume while the columns name a
  subscription, the plan page shows a message to contact the organisers in place
  of the button. Where the member has no subscription at all, as after Make Member,
  the button is left out. The plan page reads this from `member_button()` in
  `subscriptions/transitions.py`. *Implemented.*
- **Stripe events about a subscription other than the member's current one are
  ignored**, except a paid subscription invoice, which admins are told about.
  *Implemented.* Phase 1b changes this: webhooks act on the subscription the event
  names.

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
| Admin cancels without a Stripe ID | Deactivated at once, at period end or now; the billing columns and rows are left as they are (D16). |
| Admin makes member | Activated, unless locked; the billing columns and rows are left as they are (D16). |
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
| A live subscription has the member's billing method; a cancelled one keeps the method it ended with. An edit in the Django admin is brought into the current row. | `mirror_mismatch` (critical) |

## Known differences

Decided rules the current code does not follow yet.

| Rule | Current code | Lands in |
| --- | --- | --- |
| D13: "Become a member again" | Shows the plan picker without that wording | Before phase 2 |

## Out of scope

- Which emails each event sends.
- MemberBucks and other one-off payments.
- MemberMatters' own clock, households and two tiers: see [target](target.md).
