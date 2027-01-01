// This is an object containing every piece of user visible text used for localisation (currently
// only Australian English is supported)

export default {
  menuLink: {
    rootIndex: 'Dashboard',
    dashboard: 'Dashboard',
    webcams: 'Webcams',
    adminTools: 'Admin Tools',
    login: 'Login',
    resetPassword: 'Reset Password',
    logout: 'Logout',
    register: 'Register',
    registerSuccess: 'Successfully Registered',
    manageTiers: 'Membership Plans',
    manageTier: 'Manage Membership Plan',
    managePlan: 'Manage Payment Plan',
    verifyEmail: 'Verify your email to continue',

    meetings: 'Meetings',
    members: 'Members', // for routes
    signupProgress: 'Signup Progress',
    manageMember: 'Manage Member',
    doors: 'Doors',
    manageDoor: 'Manage Door',
    manageInterlock: 'Manage Interlock',
    manageDevice: 'Manage Device',
    interlocks: 'Interlocks',
    devices: 'Devices',
    kiosks: 'Kiosks',
    pendingInvoices: 'Pending Invoices',
    billingIntegrity: 'Billing Integrity',
    signupPreview: 'Signup Preview',
    manageDashboard: 'Dashboard Cards',

    memberTools: 'Member Tools',
    reportIssue: 'Report Issue',
    proxy: 'Proxy Votes',
    recentSwipes: 'Recent Swipes',
    stats: 'Stats & Metrics',
    lastSeen: 'Last Seen',
    membership: 'Membership',
    billing: 'Billing Method',
    profile: 'Profile',
    checkAccess: 'Access Permissions',
    manageInterlocks: 'Manage Interlocks',
    memberbucks: 'Spacebucks',
    membershipPlan: 'Membership Plan',

    Error404: 'Page Not Found',
    Error403: 'Error 403',
  },
  dashboard: {
    usefulResources: 'Member Resources',
    quickCards: 'Quick Cards',
    quickActions: 'Quick Actions',
    signedIn:
      'You are currently signed in. If you are no longer on site, please sign out.',
    signinSuccess:
      'Successfully signed you in. Please remember to sign out when you leave.',
    signoutError:
      'There was a problem signing you out. Please report an issue if this problem persists.',
    signinError:
      'There was a problem signing you in. Please report an issue if this problem persists.',
    signIn: 'On-site Check In',
    signOut: 'On-site Check Out',
  },
  error: {
    error: 'Error',
    contactUs: 'Please contact us for help if you continue to see this error.',
    loginFailed: 'Your username or password was incorrect.',
    captchaFailed: 'CAPTCHA check failed, please try again.',
    captchaUnavailable:
      "Couldn't load the CAPTCHA — check your connection and try again.",
    accountAlreadyExists: 'Sorry, that email address has already been used.',
    screenNameAlreadyExists: 'Sorry, that screen name has already been used.',
    registrationClosed: 'Registrations are currently closed.',
    downloadFailed: 'Failed to download the file.',
    requestFailed:
      "Sorry, we're having trouble performing that action. Please try again later.",
    tooManyRequests:
      'Too many attempts from your network. Please wait a little while and then try again.',
    fieldRequired: 'Please fill in all required fields.',
    emailTooLong: 'That email address is too long.',
    passwordTooShort: 'Your password must be at least 8 characters long.',
    passwordTooLong: 'Your password must be 128 characters or fewer.',
    passwordTooCommon:
      'That password is too common. Please choose a less predictable one.',
    passwordEntirelyNumeric: "Your password can't be entirely numbers.",
    passwordTooSimilar:
      'Your password is too similar to your name or email address.',
    passwordCompromised:
      'That password has appeared in a known data breach. Please choose another.',
    passwordInvalid: 'Please choose a stronger password.',
    firstNameTooLong: 'Your first name must be 30 characters or fewer.',
    lastNameTooLong: 'Your last name must be 30 characters or fewer.',
    screenNameTooLong: 'Your screen name must be 30 characters or fewer.',
    mobileTooLong: 'Your mobile number must be 16 characters or fewer.',
    vehiclePlateTooLong:
      'Your vehicle registration plate must be 30 characters or fewer.',
    fieldLocked:
      'Some of your details can only be changed by an admin. Please contact us if you need to update them.',
    invalidValue: "Sorry, one of the values entered isn't valid.",
    addressTooLong: 'One of the address lines is too long.',
    addressIncomplete:
      'Please fill in the street address, postal code, city and country, or leave the address blank.',
    pageNotFound: 'Page not found',
    noValue: 'No Value',
    noData: 'No records found',
    stripeNotConfigured:
      'There was an error completing that action as Stripe is not configured.',
    postmarkNotConfigured:
      'There was an error completing that action as Postmark is not configured correctly.',
    stripeNotConfiguredFeature:
      'Sorry, but this organisation has not configured Stripe so you are unable to use this feature.',
    copyToClipboard: 'There was a problem copying to your clipboard.',
    copyToClipboardDescription:
      'There was a problem copying to your clipboard. Please try again or export a csv.',
    400: ' Sorry, there was an error with your request. (Error 400)',
    401: ' Sorry, you need to be logged in to access this page. (Error 401)',
    403: " Sorry, you don't have permission to access this page. (Error 403)",
    '403MemberOnly':
      'Sorry, you must be an active member to access this page. (Error 403)',
    404: ' Sorry, that page could not be found. (Error 404)',
    500: ' Sorry, there was a server error. Please try again later. (Error 500)',
    501: " Sorry, this feature hasn't been implemented yet. Please try again later. (Error 501)",
  },
  logoutPage: {
    logoutSuccess: 'Logout successful.',
    logoutFailed:
      'There was an error logging out. Please refresh the page and try again.',
  },
  webcams: {
    pageDescription:
      'Our public webcam snapshots are updated every minute for your convenience.',
  },
  about: {
    title: 'About MemberMatters',
    description:
      'This is an open source membership portal for managing makerspaces and community ' +
      'groups. It was originally created by Jaimyn Mayer but is now used by several spaces.',
    linkText: 'on GitHub',
  },
  stats: {
    title: 'Stats and Metrics',
    errorLoading: 'There was an error retrieving your statistics.',
    internalStatsDescription:
      'This page lists some stats and metrics collected by the member portal.',
    disabled:
      'This feature is currently disabled. Metrics data may not be available or up to date.',
    adminHint:
      'Admin hint: no metrics data is being plotted. See the "Stats Settings" section of POST_INSTALL_STEPS for setup details.',
    member_count_total: 'Member Count',
    member_count_6_months_total: 'Member Count (>6 Mths)',
    member_count_12_months_total: 'Member Count (>12 Mths)',
    subscription_count_total: 'Subscription States',
    memberbucks_balance_total: 'Spacebucks In Circulation',
    memberbucks_transactions_total: 'Spacebucks Transaction Volume',
    labels: {
      noob: 'New Member',
      active: 'Active Member',
      inactive: 'Inactive Member',
      accountonly: 'Account Only',
      cancelling: 'Cancelling In Progress',
      stripe: 'Stripe Topup',
      other: 'Other Topup',
      interlock: 'Interlock Payment',
      card: 'Swipe Card Payment',
      web: 'Online Payment',
    },
  },
  button: {
    submit: 'Submit',
    send: 'Send',
    ok: 'Ok',
    confirm: 'Confirm',
    reset: 'Reset',
    retry: 'Retry',
    cancel: 'Cancel',
    close: 'Close',
    connect: 'Connect',
    disconnect: 'Disconnect',
    add: 'Add',
    tools: 'Tools',
    rebootDevice: 'Restart Device',
    manage: 'Manage',
    actions: 'Actions',
    remove: 'Remove',
    select: 'Select',
    continue: 'Continue',
    back: 'Back',
    contactUs: 'Contact Us',
    startInduction: 'Start Onboarding Induction',
  },
  loginCard: {
    login: 'Login',
    resetPassword: 'Reset Password',
    loginSuccess: 'Login Successful',
    registerHere: 'Register Here',
    notAMember: 'Not a member? ',
    loginToContinue: 'Please login to continue',
    forgottenPassword: 'Forgot your password?',
    forgottenPasswordDescription:
      'Please enter your email address and tap submit. You will ' +
      'receive an email with further instructions.',
    emailLabel: 'Email address',
    resetSuccess: 'Success. Check your email for further instructions.',
    resetFailed:
      'There was a problem resetting your password. Check your email address or ' +
      'try again later.',
    resetInvalid: 'Your password reset link is invalid.',
    resetConfirm: 'Your password has been reset.',
    resetNotConfirm: 'There was a problem resetting your password.',
    backToLogin: 'Back to login page',
    unverifiedEmail:
      'Your email address is not verified. We just sent you another link so please try again.',
  },
  changePasswordCard: {
    pageTitle: 'Change Password',
    success: 'Your new password was saved successfully.',
    fail: 'There was an error saving your new password.',
    currentPassword: 'Current password',
    newPassword: 'New password',
    confirmNewPassword: 'Confirm new password',
  },
  validation: {
    max30: 'Must be less than 30 characters.',
    invalidEmail: 'Please enter a valid email.',
    invalidPassword: 'Please enter a valid password.',
    invalidPhone: 'Please enter a valid phone number.',
    passwordNotMatch: "Sorry, but your passwords don't match.",
    cannotBeEmpty: 'This field cannot be empty.',
    futureDate: 'Date must be today or in the future.',
    tooMany: 'Sorry, the maximum is {number}.',
    rfidAlreadyInUse: 'This RFID tag is already assigned to {name}.',
    rfidAlreadyInUseNoName:
      'This RFID tag is already assigned to another member.',
    rfidMustBeNumeric: 'An RFID tag can only contain digits (0-9).',
    rfidTooLong: 'An RFID tag can be at most {max} characters long.',
    rfidNotSynced:
      "This tag doesn't meet the RFID format rules, so it's left out of access device syncs.",
    maxLength: 'Must be {max} characters or fewer.',
    invalidCountry: 'Please choose a country from the list.',
  },
  tableHeading: {
    id: 'ID',
    name: 'Name',
    screenName: 'Screen Name',
    rfid: 'RFID Tag',
    email: 'Email',
    subscriptionStatus: 'Subscription Status',
    status: 'Status',
    membershipStatus: 'Membership Status',
  },
  access: {
    adminDisabled: 'Your access has been disabled by an administrator.',
    pageDescription:
      'Your access permissions are shown below. Let us know if this needs updating.',
    inactive: 'Membership is currently inactive. This may affect access.',
    authorised: 'Authorised',
    unauthorised: 'Unauthorised',
    maintenance: 'Maintenance Lockout',
    grantedBy: 'Granted by {name}',
    grantedByOn: 'Granted by {name} on {date}',
    roleTrainer: 'Trainer',
    roleAdmin: 'Admin',
    trainerPanelDesc:
      'As a trainer you can grant and revoke member access to the interlocks below.',
    noManagedInterlocks: 'You are not a trainer on any interlocks.',
    authorisedMembers: 'Authorised Members',
    noMembersWithAccess: 'No members have been granted access yet.',
    searchMembers: 'Search members',
    typeToSearchMembers: 'Type at least two letters of a name or email',
    grantAccess: 'Grant Access',
    revokeAccess: 'Revoke Access',
    rolesTab: 'Roles',
    trainers: 'Trainers',
    noTrainers: 'No trainers have been assigned yet.',
    assignTrainer: 'Assign Trainer',
    revokeTrainer: 'Remove Trainer',
    confirmRevokeAccessTitle: 'Remove Access',
    confirmRevokeAccessMessage:
      "Are you sure you want to remove {name}'s access to {interlock}?",
    confirmRevokeTrainerTitle: 'Remove Trainer',
    confirmRevokeTrainerMessage:
      'Are you sure you want to remove {name} as a trainer for {interlock}? They will keep their access to it.',
    confirmRevokeTrainerAccessTitle: 'Remove a Trainer',
    confirmRevokeTrainerAccessMessage:
      'This member is a trainer for {interlock}. Removing their access also removes them as a trainer. Continue?',
    door: 'Door | Doors',
    interlock: 'Interlock | Interlocks',
    memberbucksDevice: 'Spacebucks | Spacebucks',
    defaultAccess: 'Members have access by default',
    maintenanceLockout: 'Maintenance lockout is enabled',
    playTheme: 'Play theme on swipe',
    exemptSignin: 'Exempt from site sign in requirement (if enabled)',
    hiddenToMembers: 'Hidden from members on their access permissions screen',
    user: 'User',
    totalSwipes: 'Total Swipes',
    totalTime: 'Total Time',
    lastSwipe: 'Last Swipe',
    lastSeen: 'Last Seen',
  },
  lastseen: {
    pageDescription:
      'Here is a list of when each member last tapped their card.',
  },
  recentSwipes: {
    pageDescription:
      'Here is a list of the last 300 swipes from doors and interlocks.',
    inProgress: 'In Progress',
    system: 'SYSTEM',
  },
  reportIssue: {
    pageDescription: 'Report an issue',
    success: 'Your issue was reported successfully.',
    fail: 'There was a problem reporting your issue.',
    disabled: 'This feature is currently disabled.',
  },
  form: {
    saved: 'Saved',
    error: 'Error Saving',
    memberNumber: 'Member Number',
    pageDescription:
      'Edit any of the fields below and they will be automatically saved.',
    noResults: 'No Results',
    allFieldsRequired: 'All fields marked * are required.',
    featured: 'Featured?',
    email: 'Email',
    rfidCard: 'RFID Card',
    firstName: 'First Name',
    lastName: 'Last Name',
    mobile: 'Mobile Number',
    screenName: 'Screen / Nickname',
    date: 'Date',
    dateTime: 'Date & Time',
    chair: 'Chair',
    meetingType: 'Meeting Type',
    meetingDate: 'Meeting Date',
    name: 'Name',
    description: 'Description',
    playTheme: 'Play Theme Song',
    ipAddress: 'IP Address',
    lastSeen: 'Last Seen',
    password: 'Password',
    registrationDate: 'Registration Date',
    state: 'State',
    id: 'Member ID',
    admin: 'Admin User',
    visibleToMembers: 'Visible to members?',
    stripeId: 'Stripe ID',
    currency: 'Currency',
    cost: 'Cost',
    intervalCount: 'Interval Count',
    interval: 'Interval Period',
    vehicleRegistrationPlate: 'Vehicle Registration Plate Number',
    vehicleRegistrationNote:
      'Please enter your vehicle registration plate if you have any. Separate multiple with a space. We use this to help manage parking.',
    excludeFromEmailExport: 'Excluded from email exports',
    address: 'Address',
    addressLine1: 'Street address',
    addressLine2: 'Address line 2',
    postalCode: 'Postal code',
    city: 'City',
    country: 'Country',
    onlyAdminsEdit: 'Only an admin can change this.',
    fillInOnce:
      'You can fill this in once. After that, only an admin can change it.',
    storedButHidden:
      "No longer collected. Shown because there's a value stored.",
  },
  digitalId: {
    title: 'Digital ID',
    fullName: 'Full Name',
    memberState: 'Member Status',
    memberId: 'Member ID',
    memberSince: 'Member Since',
    inactiveMember: 'This person is not an active member.',
  },
  meetings: {
    memberName: 'Member Name',
    proxy: 'Proxy',
    noProxies: 'No Proxy Votes Found',
    dateAssigned: 'Date Assigned',
    proxyVotes: 'Proxy Votes',
    attendees: 'Attendees',
    noAttendees: 'No Attendees Found',
  },
  meetingForm: {
    pageDescription: 'Fill out the form below to create a new meeting.',
    editDescription: 'Fill out the form below to update the meeting.',
    newMeeting: 'New Meeting',
    updatePastMeeting: "Sorry, you can't update this field for a past meeting.",
    noUpdateMeetingType:
      "Sorry, you can't update this field for an existing meeting.",
    meeting: 'Meeting',
    success: 'Successfully created meeting.',
    editSuccess: 'Successfully updated meeting.',
    fail: 'Failed to create meeting, try again later.',
    editMeeting: 'Edit Meeting',
    deleteMeeting: 'Are you sure you want to delete this meeting?',
  },
  proxyForm: {
    pageDescription:
      'This form allows you to give someone else your vote for a specific ' +
      'meeting. Always check with the other person before submission.',
    proxyBody:
      'I, {memberName}, of {memberCity}, being a member of the association, appoint {proxyName} of {proxyCity} as my proxy to vote for me on my behalf at the {meetingName} meeting, to be held on the day of {meetingDate} and at any adjournment of the meeting.',
    proxySignature: 'Signed by {memberName} on this day of {currentDate}. ',
    proxyTo: 'To {siteOwner}:',

    noMeetings: 'There are no meetings scheduled.',

    meeting: 'Meeting',
    yourCity: 'Your city',
    proxyName: "Proxy's name",
    proxyCity: "Proxy's city",

    newProxy: 'New Proxy',
    editTitle: 'Edit Proxy',

    deleteTitle: 'Confirm Proxy Deletion',
    delete: 'Are you sure you want to delete this proxy?',
  },
  memberbucks: {
    stripeDisabled:
      'Only manual top-ups are supported. Please contact us for details on how to add funds to your account.',
    currentBalance: 'Current Balance',
    lastPurchase: 'Last Purchase',
    addFunds: 'Load Funds',
    addFundsDescription:
      'Tap one of the buttons to load funds to your account. This will ' +
      'immediately charge your saved card ending in {savedCard}.',
    noSavedBilling:
      "Sorry, but you don't have any valid billing methods. Please add a new " +
      'billing method by tapping the button below.',
    manageBilling: 'Billing Method',
    selectToContinue: 'Confirm your billing method',
    addCard: 'Add Card',
    addCardDescription:
      "Add your card below. We don't store your credit card info other than the last 4 digits and expiry. Our secure payment provider stores your card for us.",
    addCardError:
      'There was an error adding your card. Please try again later.',
    saveCard: 'Save Card',
    savedCardTitle: 'Saved Card',
    savedCardDescription: 'Your saved card is shown below.',
    removeCard: 'Remove Card',
    removeCardError:
      'There was an error removing your card. Please try again later.',
    addFundsSuccess: 'Successfully added funds to your spacebucks account.',
    donateFunds: 'Make Payment',
    quickAdd: 'Quick Add',
    totalAmount: 'Total Amount',
    donateFundsDescription:
      "Enter an amount, then tap {'\"'}@:memberbucks.donateFunds{'\"'}.",
    donateFundsSuccess: 'Successfully made payment.',
    donateFundsError:
      'There was an error confirming the payment, check your balance or try again later.',
    cardExpiry: 'Card Expiry',
    last4: 'Card Last 4 Digits',
  },
  loginRfidCard: {
    swipeCard: 'Tap Card',
    failed: "Sorry we couldn't log you in. Please check your card.",
  },
  settings: {
    title: 'Kiosk Settings',
    description:
      "You've opened the kiosk settings. If this was an accident, please close this " +
      'window.',
    rfidScanner: {
      title: 'RFID Scanner',
      hostname: 'Hostname',
      connectionStatus: 'Connection Status',
      connected: 'Connected',
      disconnected: 'Disconnected',
    },
    other: {
      title: 'Other',
      reloadPage: 'Reload Page',
    },
  },
  kiosk: {
    editForm: 'Edit Kiosk',
    authorised: 'Authorised',
    updated: 'Successfully updated kiosk.',
    fail: 'Sorry, there was a problem updating the kiosk.',
    delete: 'Are you sure you want to delete this kiosk?',
    nodata: 'There are no kiosks in the system.',
    kioskId: 'Kiosk ID',
  },
  statistics: {
    memberCount: 'Member Count',
    onSite: ' on site right now.',
    memberList: 'Members On Site',
  },
  member: 'member | members',
  actionFailed: 'Action failed',
  actionSuccess: 'Action was successful',
  warning: 'Warning',
  confirm: 'Confirm',
  confirmAction: 'Confirm Action',
  confirmRemove: 'Are you sure you want to remove this?',
  never: 'Never',
  edit: 'Edit',
  delete: 'Delete',
  success: 'Success',
  rejected: 'Rejected',
  dataRefreshWarning:
    'There was an error fetching new data. Any data that you see may not be up ' +
    'to date.',
  progress: 'Progress: {percent}%',
  signupProgress: {
    description:
      'Signup progress for all new and inactive members, so you can see at a glance who needs help completing their signup.',
    nextStep: 'Next step',
    complete: 'Complete',
    pending: 'Pending',
    required: 'Outstanding',
    stepsFilter: 'Steps',
    any: 'Any',
    clearStepFilters: 'Clear step filters',
  },
  adminTools: {
    title: 'Tools',
    optOutEmailExport: 'Opt out of email export',
    optInEmailExport: 'Opt in to email export',
    emailAddresses: 'Copy Email List',
    copyEmailListSuccess:
      'Copied {n} Email Address! | Copied {n} Email Addresses!',
    copyEmailListSuccessDescription:
      'Simply paste them into your email client to use them. We recommend using the BCC field to protect your members privacy. Excluded {n} @:member who you have opted out of email exports.',
    exportCsv: 'Export CSV',
    exportOptions: 'Export Options',
    listView: 'List view',
    cardView: 'Card view',
    sortBy: 'Sort by',
    sortAscending: 'Ascending',
    sortDescending: 'Descending',
    filterOptions: 'Filter',
    searchMembers: 'Search',
    all: 'All',
    active: 'Active',
    inactive: 'Inactive',
    new: 'New',
    accountOnly: 'Account Only',
    enableAccess: 'Enable Access',
    pauseAccess: 'Pause Access',
    resumeAccess: 'Resume Access',
    pauseAccessTitle: 'Pause access for this member?',
    resumeAccessTitle: 'Resume access for this member?',
    pauseAccessDescription:
      "This member will lose door access immediately. Their state and subscription won't change — use Cancel Membership if you want those too.",
    resumeAccessDescription:
      "This member's access pause will be lifted. If their state is active they'll regain door access immediately.",
    accessDisabledTooltip: 'Access disabled by an admin.',
    makeMemberTitle: 'Make this member active?',
    makeMemberDescription:
      'Activates the member and grants default door / interlock access, bypassing the usual signup gates.',
    cancelMembership: 'Cancel Membership',
    cancelMembershipTitle: 'Cancel this member’s membership?',
    cancelMembershipDescription:
      "Cancels the member's Stripe subscription if one is active, and deactivates them.",
    cancelTimingLabel: 'When should the cancellation take effect?',
    cancelTimingAtPeriodEnd:
      'At end of current billing period (member keeps access until then)',
    cancelTimingImmediately:
      'Immediately (deletes subscription, voids open invoices)',
    lockAccount: 'Lock Account',
    unlockAccount: 'Unlock Account',
    lockAccountTitle: 'Lock this account?',
    lockAccountDescription:
      "A locked account can't be reactivated or sign up again until an admin unlocks it.",
    unlockAccountTitle: 'Unlock this account?',
    unlockAccountDescription:
      'The member will once again be able to sign up to a membership plan.',
    lockUnavailableTooltip:
      'Lock is available only for members who are not active.',
    lockNotAllowed: "Can't lock a member who is active.",
    activateLockedTooltip:
      'This member is locked. Unlock the account before activating them.',
    activateLockedNotAllowed:
      "Can't activate a locked member — unlock the account first.",
    stateLockedTooltip:
      "Account locked — automated flows (webhooks, self-serve signup) won't modify this member's state.",
    sendWelcomeEmail: 'Send welcome email',
    sendSms: 'Send SMS to member',
    sendSmsModalTitle: 'Send {name} a one-way sms alert.',
    sendSmsModalPreviewTitle: 'Preview your sms to {name}.',
    sendSmsSuccess: 'Successfully sent sms to {name}.',
    sendSmsFail: 'Failed to send sms to {name}.',
    smsCostEstimate:
      'This will use approximately {cost} sms message(s) to send.',
    smsContentTitle: 'SMS Content',
    smsContentPlaceholder: 'This is an important notification.',
    smsOneWayBody: '{message} No reply.',
    manageMember: 'Manage Member',
    makeMember: 'Make Member',
    makeMemberSuccess: 'Successfully made into member and sent welcome email.',
    makeMemberError: 'Unknown error while making into member.',
    makeMemberErrorEmail: "Error, couldn't send welcome email.",
    makeMemberErrorExists:
      'It looks like this person is already a member. To see their profile, change the filter to "all" members.',
    makeMemberSuccessDescription:
      'This person was made into a member and sent welcome information. To see their profile, change the filter to "all" members.',
    sendWelcomeEmailSuccess: 'Successfully sent the welcome email.',
    ensureStripeCustomer: 'Ensure Stripe customer',
    ensureStripeCustomerSuccess:
      'Stripe customer has been verified/created successfully.',

    access: 'Access',
    accessDescription: 'Tap an icon to change access.',
    log: 'log | logs',
    userEvents: 'Event Logs',
    userDoorLogs: 'Door Swipe Logs',
    userInterlockLogs: 'Interlock Session Logs',
    stats: 'Stats',
    mainProfile: 'Main Profile',
    otherAttributes: 'Account Info',
    memberDates: 'Important Dates',
    lastInduction: 'Last Induction',
    lastUpdatedProfile: 'Last Updated Profile',
    registrationDate: 'Registration Date',
    lastSeen: 'Last Seen',
    termsAcceptedAt: 'Terms Accepted',
    billing: 'Billing',
    memberState: 'Member State',
    memberbucksTransactions: 'Spacebucks Transactions',
    subscriptionInfo: 'Subscription Info',
    subscriptionStatus: 'Subscription Status',
    subscriptionStatusString: {
      active: 'Active',
      inactive: 'Inactive',
      cancelling: 'Cancelling',
      pending: 'Pending',
    },
    memberStatusString: {
      noob: 'New Member',
      active: 'Active',
      inactive: 'Inactive',
      accountonly: 'Account Only',
    },
    billingInfo: 'Billing Info',
    billingCycleAnchor: 'Billing Cycle Anchor',
    cancelAt: 'Cancels At',
    cancelAtPeriodEnd: 'Cancels At Period End',
    currentPeriodEnd: 'Current Period End',
    membershipTier: 'Membership Tier',
    billingPlan: 'Billing Plan',
    startDate: 'Start Date',
    noSubscription: 'No subscription was found for this member.',
    subscriptionUnavailable: 'Could not fetch subscription data from Stripe.',
    noMembers: 'No members were found that match your filter or search query.',
  },
  doors: {
    nodata: 'There are no doors in the system.',
    name: 'Door Name',
    description: 'Door Description',
    ipAddress: 'Door IP Address',
    bump: 'Bump Door',
  },
  device: {
    sync: 'Sync Device',
    reboot: 'Reboot Device',
    lock: 'Lock Device',
    unlock: 'Unlock Device',
    remove: 'Remove Device',
    synced: 'Sent sync request',
    bumped: 'Sent bump request',
    rebooted: 'Sent reboot request',
    locked: 'Sent lock request',
    unlocked: 'Sent unlock request',
    requestFailed: 'Failed to send request to device',
    offlineStatus: 'Device is currently offline',
  },
  paymentPlans: {
    lockedTitle: 'Account blocked from signing up',
    lockedMessage:
      'Your account has been blocked from signing up. Contact an admin if this is not expected.',
    title: 'Membership Payment Plans',
    nodata: 'There are no Membership Payment Plans available.',
    name: 'Plan Name',
    description: 'Membership Payment Plan Description',
    recurringDescription: 'Bill for this plan every:',
    remove: 'Remove this Membership Payment Plan',
    add: 'Add a new Membership Payment Plan',
    edit: 'Edit Payment Plan',
    success: 'Successfully added a new Membership Payment Plan.',
    fail: 'Failed to add a new Membership Payment Plan.',
    select: 'Payment Plan',
    selected: 'Selected Payment Plan',
    confirmSelection: 'Confirm',
    selectToContinue: 'Select a payment plan',
    noPlans: 'There are no payment plans available for this membership plan.',
    dueToday: 'Due Today: {amount}',
    intervalDescription: '{amount} every {interval}',
    interval: {
      day: 'day | {n} days',
      week: 'week | {n} weeks',
      month: 'month | {n} months',
      year: 'year | {n} years',
    },
    signupFailed: 'Signup failed',
    signupSuccess: 'Signup success',
    signupSuccessDescription:
      'Your payment was processed successfully. This page will refresh in a moment.',
    signupSuccessInvoiceDescription:
      'Your subscription has been created. An invoice has been emailed to you — your membership will be activated once payment is received.',
    cancelButton: 'Cancel my membership',
    cancelConfirmDescription:
      'Are you sure you want to cancel your membership? Your membership will remain active until the end of your current billing period. You can resume it at any point before the end of your current billing period.',
    cancelSuccessDescription:
      'Your plan was cancelled. This page will reload in a moment.',
    cancelFailed: 'Cancel failed',
    resumeFailed: 'Resume failed',
    resumeButton: 'Resume membership',
    cancelling: 'Your membership is about to be cancelled',
    cancellingDescription:
      "Your membership is scheduled to be cancelled on {date}. If you'd like to resume your plan (listed above), please tap below.",
    renewalDate: 'Renewal Date',
    signupDate: 'Signup Date',
    paymentMethod: 'Payment Method',
    paymentMethodCard: 'Automatic Renewal',
    paymentMethodInvoice: 'Manual Renewal',
    subscriptionInfo: 'Subscription Info',
    subscriptionUnavailable: 'Could not load subscription details right now.',
    accountOnlyWarning:
      "Your profile is currently set to 'account only'. This is because you skipped this process last time. You're welcome to continue using this account for our online services, or you can signup to become a member below. ",
    profileAccountOnlyWarning:
      "Your profile is currently set to 'account only'. This is because you skipped the signup process and did not become a member. You're welcome to continue using this account for our online services, or you can signup to become a member from the menu ('Membership' > 'Membership Plan').",
  },
  signup: {
    billing: 'Billing',
    billingCompletedDescription:
      'Your subscription is set up — you can complete the remaining steps below.',
    termsAcceptance: 'Terms & Conditions',
    acceptTerms: 'Please review and accept the following before continuing.',
    termsAcceptError: 'We couldn’t record your acceptance. Please try again.',
    induction: 'Induction',
    requiredSteps:
      'You must complete the following steps to complete your membership.',
    completeInduction: 'Complete an induction',
    startInduction: 'Start your induction',
    completedInduction: 'Induction completed',
    registerAccessCard: 'Register your access card',
    completeInductionDescription:
      "Complete your induction by clicking the button below. Keep this page open and come back to it once you're finished.",
    canvasEmailWarning:
      "Please use the same email address you used during signup ({email}) or your progress won't sync. This is a limitation of the Canvas platform.",
    waitingCompletion: 'Waiting for completion...',
    accessCard: 'Access Card',
    accessCardNumber: 'Access Card Number',
    assignAccessCard: 'Access Card',
    assignAccessCardDescription: 'Please enter your access card number below.',
    assignAccessCardWarning:
      'Double check before continuing as you will need to contact us to change it.',
    collectAccessCardDescription:
      'Thanks for completing all of the required steps. The final thing you need to do is contact us to organise a ' +
      'time to finalise your membership.',
    submitted: 'Membership application submitted',
    submittedDescription:
      "Your membership application has been submitted and you are now a 'member applicant'. Your membership will be accepted soon, but we have granted site access immediately. You will receive an email confirming that your access card has been enabled. If for some reason your membership is rejected within this period, you will receive an email with further information.",
    submittedNoEmail: 'Membership complete',
    submittedDescriptionNoEmail:
      'Your membership is all set and your site access has been enabled. Welcome aboard!',
    continueToDashboard: 'Continue to dashboard',
    awaitingPaymentTitle: 'All requirements complete!',
    awaitingInvoicePayment:
      'Your access will be activated automatically once your invoice payment is received.',
    error: 'Error submitting membership application',
    errorDescription:
      "We're very sorry but there was an unexpected error when submitting your application. Please contact us at {email} for assistance.",
    errorMessageDescription: 'Please include the error message below:',
    requirementsNotMet: 'Requirements not met:',
    subscriptionFailed:
      'Sorry, but there was a problem creating your subscription. Please check the card you used had enough funds, try again, or contact us for help.',
    existingMemberSubscription:
      'Sorry, you already have an active Stripe subscription.',
    skipNotAllowed:
      "You can't skip signup while you have an active or pending membership subscription. Please cancel your subscription from the membership page first.",
    noMoodleAccount:
      "We couldn't find a Moodle account matching your email address. Please make sure you've created your Moodle account using the same email you used to sign up here, then try again.",
    moodleUnavailable:
      "We couldn't reach Moodle to check your induction progress. Please try again in a moment, or contact us if the problem persists.",
  },
  accessCard: {
    memberEntryDisabled:
      'Self-service access card registration is currently disabled. Please contact us to have your card registered.',
    required: 'Please enter an access card number.',
    adminRebindRequired:
      "You can't change your own access card after activation. Please contact us if your card needs to be replaced.",
    alreadyBound:
      'You already have an access card registered. Please contact us if it needs to be replaced.',
    alreadyInUse:
      "That access card is already registered to another member. Please double-check the number, or contact us if you think it's a mistake.",
    mustBeNumeric: 'Your access card number can only contain digits (0-9).',
    tooLong: 'Your access card number can be at most {max} characters long.',
  },
  tiers: {
    disabledFeature:
      'WARNING: This feature is turned off. You should enable it before making any changes.',
    select: 'Membership Plan',
    selectToContinue: 'Select a membership plan',
    noTiers: 'There are no membership plans available right now.',
    selected: 'Selected Membership Plan',
    nodata: 'There are no membership plans in the system.',
    name: 'Plan Name',
    description: 'Plan Description',
    remove: 'Remove this plan',
    add: 'Add a new plan',
    becomeMember: 'Become a member',
    confirm:
      'Please confirm your selected membership plan and payment plan. By continuing you agree to pay for your selected plan using your credit card. Your first payment will be collected now, and future payments of {intervalDescription}.',
    confirmDelay:
      'Your membership application will be submitted after you complete the next steps.',
    finish: 'Pay & Continue',
    finishInvoice: 'Confirm & Get Invoice',
    plansFrom: 'From {plan}',
    skipSignup: 'Skip Signup (if you just want an account)',
    skipSignupWarningTitle: 'You will not be a member',
    skipSignupWarningMessage:
      "By choosing skip signup you only have an account, but you will <strong>not be a member</strong>. To become a member you must choose a membership plan and payment plan, and complete the signup process. You can do this at any time from the menu ('Membership' > 'Membership Plan').",
    skipSignupWarningConfirm: 'Continue without membership',
  },
  tierForm: {
    fail: 'Failed to add a new membership plan.',
    success: 'Successfully added new membership plan.',
  },
  interlocks: {
    nodata: 'There are no interlocks in the system.',
    name: 'Interlock Name',
    description: 'Interlock Description',
    ipAddress: 'Interlock IP Address',
    inProgress: 'In Progress',
    finished: 'Finished',
    create: 'Add Interlock',
    createSuccess: 'Interlock added.',
    createFail: 'Failed to add the interlock.',
    serialNumber: 'Device Serial Number',
    serialNumberEditHint:
      'The serial number the device connects with. Blank if no device is fitted yet.',
    serialNumberHint:
      'Optional. With it, the device uses this interlock when it first connects.',
  },
  'memberbucks-devices': {
    nodata: 'There are no spacebucks devices in the system.',
    name: 'Spacebucks Device Name',
    description: 'Spacebucks Device Description',
    ipAddress: 'Spacebucks Device IP Address',
    inProgress: 'In Progress',
    finished: 'Finished',
    totalPurchases: 'Total Purchases',
    totalVolume: 'Total Volume',
  },
  registrationCard: {
    register: 'Register An Account',
    alreadyAMember: 'Already a member? ',
    loginHere: 'Login Here',
    registrationComplete:
      'Registration complete. Please check your email and click the link to verify your email address.',
    privacyConsent:
      'I consent to the storage and processing of my personal data.',
    privacyPolicyLink: 'View privacy policy.',
    privacyPolicyTitle: 'Privacy Policy',
    privacyConsentRequired: 'You must consent before registering.',
  },
  verifyEmail: {
    error:
      'There was a problem verifying your email address. We just sent you another link so please try again.',
    success: 'Your email was verified. You will be logged in shortly.',
  },
  membershipStatusCard: {
    lockedDescription:
      'This account has been blocked from signing up. Contact an admin if this is not expected.',
    title: 'Membership Status',
    stateBadge: {
      noob: 'Needs Setup',
      active: 'Active',
      inactive: 'Inactive',
      accountonly: 'Account Only',
    },
    stateBanner: {
      noob: 'Your membership setup is not complete',
      active: 'You are an active member',
      inactive: 'Your membership is currently inactive',
      accountonly: 'Account only — no active membership',
    },
    payment: 'Payment',
    paymentComplete: 'Subscription active',
    paymentRequired: 'Membership payment required',
    paymentPending: 'Invoice sent — awaiting payment',
    termsComplete: 'Terms accepted',
    termsRequired: 'Terms acceptance required',
    inductionComplete: 'Induction completed',
    inductionRequired: 'Online induction required',
    accessCardComplete: 'Access card registered',
    accessCardRequired: 'Access card registration required',
    setupInProgress: 'Setup in progress.',
    membershipExpires: 'Membership expires on {date}.',
    cancellingWarning:
      'Your subscription is cancelling. Access will end at the next renewal date.',
    inactiveDescription: 'Your membership is inactive.',
    accountOnlyTitle: 'Account only — not an active member.',
    accountOnlyDescription:
      'You have an account but have not been granted full membership access.',
    renewalDate: 'Renewal date',
    inDays: 'in {days} days',
    unknown: 'Unknown',
    completeSetup: 'Complete Setup',
    activateMembership: 'Activate Membership',
    viewMembership: 'View Membership',
    viewAccount: 'View Account',
    becomeMember: 'Become a Member',
  },
  billing: {
    stateLocked:
      'Your account has been blocked from signing up. Contact an admin if this is not expected.',
    selectMethod: 'How would you like your membership to renew?',
    payByCard: 'Automatic Renewal',
    cardDescription:
      "Your membership renews automatically. Each billing cycle's payment is collected from the card on file. No action needed; your membership stays active as long as your card is valid.",
    payByInvoice: 'Manual Renewal',
    invoiceDescription:
      'You renew your membership manually. We email you an invoice each billing cycle that you pay yourself. Your membership is activated once payment is received, and stays active each cycle as long as the invoice is paid on time.',
    invoiceAmount: 'Invoice amount: {amount}',
    viewInvoice: 'View Invoice',
    awaitingInvoicePayment:
      'Your membership is pending. An invoice has been sent to your email — your access will be activated once payment is received.',
    invoiceMethodMemberbucksInfo:
      'Your membership is on manual renewal, so no card is needed for membership billing. You can still add a card below if you want to top up Spacebucks.',
    invoiceMethodNoCardNeeded:
      'Your membership is on manual renewal, so no card is needed. Your membership invoice will be emailed to you each billing cycle.',
    invoiceDisabled:
      'Invoice billing is not currently available. Please choose another payment method.',
    newSubscriptionsDisabled:
      'New membership subscriptions are currently closed.',
    membershipPaymentsDisabled:
      'Membership payments are not set up, so memberships cannot be purchased here. Please contact us to join.',
    stripeError:
      "Something went wrong talking to our payment provider. Please try again in a moment, or contact us if it doesn't clear up.",
  },
  pendingInvoices: {
    title: 'Pending Invoices',
    description:
      'Members with an outstanding invoice for their membership subscription. Use this panel to record payments received outside of Stripe (bank transfer, cash, etc.).',
    invoiceDisabledWarning:
      'Invoice billing is currently disabled, so new members cannot sign up via invoice. Existing invoice subscriptions are still being billed by Stripe — use this page to record off-Stripe payments for those members.',
    noInvoices: 'No pending invoices.',
    columnMember: 'Member',
    columnEmail: 'Email',
    columnPlan: 'Plan',
    columnAmount: 'Amount Due',
    columnCreated: 'Created',
    columnDue: 'Due',
    columnActions: 'Actions',
    viewInStripe: 'View in Stripe',
    markPaid: 'Mark as Paid',
    markPaidTitle: 'Mark Invoice as Paid',
    markPaidHelp:
      'This marks the invoice as paid out-of-band in Stripe (no card charge). The subscription will activate via the paid webhook. Add an optional note for the audit trail.',
    commentLabel: 'Comment (optional)',
    commentPlaceholder: 'e.g. Paid by bank transfer on 2026-04-10',
    confirmMarkPaid: 'Mark as Paid',
    markPaidSuccess: 'Invoice marked as paid.',
    markPaidError: 'Failed to mark invoice as paid.',
    fetchError: 'Failed to load pending invoices.',
  },
};
