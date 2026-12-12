// RFID tag messages for the admin member-profile editor.

// A translatable message: an i18n key and the parameters it interpolates.
export interface RfidMessage {
  key: string;
  params?: Record<string, string>;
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
}

// The message for an RFID refusal from the admin profile save, or null when
// the refusal is about something else.
export function rfidSaveErrorMessage(data?: RfidSaveError): RfidMessage | null {
  switch (data?.message) {
    case 'validation.rfidAlreadyInUse':
    case 'validation.rfidAlreadyInUseNoName':
      return rfidHeldByMessage(data.usedBy);
    default:
      return null;
  }
}

// The message for a lookup result, or null if the tag is free.
export function rfidInUseMessage(result: RfidInUseResult): RfidMessage | null {
  return result.inUse ? rfidHeldByMessage(result.usedBy) : null;
}
