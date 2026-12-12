// RFID tag checks and messages for the admin member-profile editor and the
// signup access card step.

// A translatable message: an i18n key and the parameters it interpolates.
export interface RfidMessage {
  key: string;
  params?: Record<string, string>;
}

// The format rules from config's `features.rfid`: RFID_NUMERIC_ONLY, and the
// effective length cap (RFID_MAX_LENGTH, or the column's 20 characters).
export interface RfidRules {
  numericOnly: boolean;
  maxLength: number;
}

// The i18n keys a format refusal uses. The admin editor talks about RFID
// tags; the signup step talks about the member's access card, matching the
// backend's AssignAccessCard refusals.
export interface RfidFormatKeys {
  notNumeric: string;
  tooLong: string;
}

export const RFID_FORMAT_KEYS: RfidFormatKeys = {
  notNumeric: 'validation.rfidMustBeNumeric',
  tooLong: 'validation.rfidTooLong',
};

export const ACCESS_CARD_FORMAT_KEYS: RfidFormatKeys = {
  notNumeric: 'accessCard.mustBeNumeric',
  tooLong: 'accessCard.tooLong',
};

// Why a tag breaks the format rules, or null if it is fine (or blank: whether
// a tag is required is a separate rule). Mirrors profile/rfid.py: the two
// rules are independent, only ASCII digits count as numeric, and length is
// counted in code points, as Python's len() does.
export function rfidFormatMessage(
  value: string | null | undefined,
  rules?: RfidRules | null,
  keys: RfidFormatKeys = RFID_FORMAT_KEYS
): RfidMessage | null {
  const tag = (value ?? '').trim();
  if (!tag || !rules) return null;
  if (rules.numericOnly && !/^[0-9]+$/.test(tag)) {
    return { key: keys.notNumeric };
  }
  if ([...tag].length > rules.maxLength) {
    return { key: keys.tooLong, params: { max: String(rules.maxLength) } };
  }
  return null;
}

// A warning for a member's existing tag that breaks the format rules, or
// null. The editor exempts that tag from the format rule so the member's
// other details stay editable, and the backend leaves it out of device tag
// syncs, so without this nothing would say why their card doesn't work.
export function rfidLegacyTagMessage(
  currentTag: string | null | undefined,
  value: string | null | undefined,
  rules?: RfidRules | null
): RfidMessage | null {
  if (!currentTag || (value ?? '').trim() !== currentTag) return null;
  return rfidFormatMessage(currentTag, rules)
    ? { key: 'validation.rfidNotSynced' }
    : null;
}

// POST /api/admin/rfid-in-use/ response. `usedBy` is null when the holder has
// no name set.
export interface RfidInUseResult {
  inUse: boolean;
  usedBy?: string | null;
}

// The message for a tag already held by someone else, naming them when the
// backend could. Shared by the field's live lookup and the 409 on save, which
// carry the holder in the same `usedBy` field.
export function rfidHeldByMessage(usedBy?: string | null): RfidMessage {
  return usedBy
    ? { key: 'validation.rfidAlreadyInUse', params: { name: usedBy } }
    : { key: 'validation.rfidAlreadyInUseNoName' };
}

// An error response body from the admin profile save.
export interface RfidSaveError {
  message?: string;
  usedBy?: string | null;
  maxLength?: number;
}

// The message for an RFID refusal from the admin profile save, or null when
// the refusal is about something else.
export function rfidSaveErrorMessage(data?: RfidSaveError): RfidMessage | null {
  switch (data?.message) {
    case 'validation.rfidAlreadyInUse':
    case 'validation.rfidAlreadyInUseNoName':
      return rfidHeldByMessage(data.usedBy);
    case 'validation.rfidTooLong':
      return {
        key: 'validation.rfidTooLong',
        params: { max: String(data.maxLength ?? '') },
      };
    default:
      return null;
  }
}

// The message for a lookup result, or null if the tag is free.
export function rfidInUseMessage(result: RfidInUseResult): RfidMessage | null {
  return result.inUse ? rfidHeldByMessage(result.usedBy) : null;
}
