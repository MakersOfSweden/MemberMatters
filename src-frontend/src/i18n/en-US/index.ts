// American English.
//
// en-AU is the source of truth: every key missing here falls back to it (see
// `fallbackLocale` in src/boot/i18n.ts), so this file only overrides strings
// whose spelling differs in American English. Keep it to those.
export default {
  error: {
    stripeNotConfiguredFeature:
      'Sorry, but this organization has not configured Stripe so you are unable to use this feature.',
  },
  stats: {
    labels: {
      cancelling: 'Canceling In Progress',
    },
  },
  access: {
    authorised: 'Authorized',
    unauthorised: 'Unauthorized',
    authorisedMembers: 'Authorized Members',
  },
  kiosk: {
    authorised: 'Authorized',
  },
  adminTools: {
    subscriptionStatusString: {
      cancelling: 'Canceling',
    },
  },
  paymentPlans: {
    cancelSuccessDescription:
      'Your plan was canceled. This page will reload in a moment.',
    cancelling: 'Your membership is about to be canceled',
    cancellingDescription:
      "Your membership is scheduled to be canceled on {date}. If you'd like to resume your plan (listed above), please tap below.",
  },
  signup: {
    collectAccessCardDescription:
      'Thanks for completing all of the required steps. The final thing you need to do is contact us to organize a ' +
      'time to finalize your membership.',
  },
  membershipStatusCard: {
    cancellingWarning:
      'Your subscription is canceling. Access will end at the next renewal date.',
  },
};
