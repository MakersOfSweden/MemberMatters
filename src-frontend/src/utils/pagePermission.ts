// Pages can require a flag from the profile's `permissions` object (as sent by
// /api/profile/), e.g. `interlockTrainer`. Staff don't bypass this: the flag
// says what the page is for, not how trusted the viewer is.
export type PermissionHolder = {
  permissions?: { [permission: string]: boolean | undefined };
} | null;

export function hasPagePermission(
  profile: PermissionHolder | undefined,
  permission: string | undefined
): boolean {
  if (!permission) return true;
  return profile?.permissions?.[permission] === true;
}
