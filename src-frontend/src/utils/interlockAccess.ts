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
