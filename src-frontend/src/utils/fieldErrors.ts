// DRF answers a rejected form with a 400 whose body maps each field to its
// errors: `{ field: ['key', ...] }` or `{ field: 'key' }`. On the account
// endpoints (signup, change password) every error is an i18n key.
//
// Returns those keys in order and de-duplicated, ready to translate. Anything
// that isn't such a body, such as an HTML error page from a proxy, gives none,
// so the caller falls back to its generic error.
export function fieldErrorKeys(data: unknown): string[] {
  if (!data || typeof data !== 'object' || Array.isArray(data)) return [];

  const keys = Object.values(data as Record<string, unknown>)
    .flat()
    .filter((key): key is string => typeof key === 'string');

  return [...new Set(keys)];
}
