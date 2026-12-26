// The device dialog's form fields: what an admin may be part-way through
// editing when the 30-second refresh lands.
export const DEVICE_FORM_FIELDS = [
  'name',
  'description',
  'ipAddress',
  'serialNumber',
  'defaultAccess',
  'maintenanceLockout',
  'playThemeOnSwipe',
  'exemptFromSignin',
  'hiddenToMembers',
] as const;

type Device = Record<string, unknown>;

// The fresh copy of a device, but with the form fields as they stand on
// screen, so a background refresh updates stats and member lists without
// undoing what the admin is typing.
export function keepFormFields<T extends Device>(fresh: T, shown: Device): T {
  const kept: Device = {};
  for (const field of DEVICE_FORM_FIELDS)
    if (field in shown) kept[field] = shown[field];
  return { ...fresh, ...kept };
}
