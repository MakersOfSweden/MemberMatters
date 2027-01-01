// Display logic for interlock access grants, kept free of Vue so it can be
// unit tested.

export interface InterlockGrant {
  grantedBy: string | null;
  grantedDate: string | null;
}

export interface Caption {
  key: string;
  params: Record<string, string>;
}

// The i18n key and parameters describing who granted access, and when. Grants
// that predate this being recorded have neither, so they read as a plain
// "Authorised".
export function grantCaption(
  grant: InterlockGrant,
  formatDate: (date: string) => string
): Caption {
  if (grant.grantedBy && grant.grantedDate)
    return {
      key: 'access.grantedByOn',
      params: { name: grant.grantedBy, date: formatDate(grant.grantedDate) },
    };
  if (grant.grantedBy)
    return { key: 'access.grantedBy', params: { name: grant.grantedBy } };
  return { key: 'access.authorised', params: {} };
}

export type Role = 'user' | 'trainer';

export interface AuthorisedMember extends InterlockGrant {
  userId: number;
  name: string;
  email: string;
  role: Role;
}

export function membersWithRole(
  members: AuthorisedMember[] | undefined,
  role: Role
): AuthorisedMember[] {
  return (members ?? []).filter((member) => member.role === role);
}

interface HasId {
  id: number | string;
}

// Devices are found by id, never by list position: the admin list is
// refetched after every change and is ordered by name, so a position can
// point at a different device than it did a moment ago.
export function indexOfId(list: HasId[], id: number | string | undefined) {
  return list.findIndex((item) => String(item.id) === String(id));
}

// The index `delta` places from the device with `currentId`, wrapping around.
// If that device has gone (deleted elsewhere), steps from `fallback` instead.
export function stepIndex(
  list: HasId[],
  currentId: number | string | undefined,
  fallback: number,
  delta: number
): number {
  const index = indexOfId(list, currentId);
  const from = index === -1 ? fallback : index;
  return (((from + delta) % list.length) + list.length) % list.length;
}

// What Enter does in a member search: pick the highlighted option if there is
// one (QSelect does that itself), otherwise submit once someone is chosen.
export function enterAction(
  highlightedIndex: number,
  hasSelection: boolean
): 'select' | 'submit' | 'nothing' {
  if (highlightedIndex !== -1) return 'select';
  return hasSelection ? 'submit' : 'nothing';
}
