import { describe, it, expect } from 'vitest';
import {
  ACCESS_CARD_FORMAT_KEYS,
  rfidFormatMessage,
  rfidLegacyTagMessage,
  rfidHeldByMessage,
  rfidInUseMessage,
  rfidSaveErrorMessage,
} from './rfid';

describe('rfidFormatMessage', () => {
  // The defaults: no rule of its own, just the column's 20 characters.
  const defaults = { numericOnly: false, maxLength: 20 };
  // The 26-bit Wiegand setup: at most 8 digits.
  const wiegand = { numericOnly: true, maxLength: 8 };

  // Hex and 10-digit readers must keep working by default.
  it.each(['04A1B2C3D4', 'NA', '1234567890123', 'x'.repeat(20)])(
    'accepts anything that fits the column by default: %s',
    (tag) => {
      expect(rfidFormatMessage(tag, defaults)).toBeNull();
    }
  );

  it('refuses a tag longer than the column by default', () => {
    expect(rfidFormatMessage('x'.repeat(21), defaults)).toEqual({
      key: 'validation.rfidTooLong',
      params: { max: '20' },
    });
  });

  it('accepts anything before config has loaded', () => {
    expect(rfidFormatMessage('NA', undefined)).toBeNull();
  });

  it.each(['', '   ', null, undefined])(
    'leaves a blank tag to the required rule: %o',
    (tag) => {
      expect(rfidFormatMessage(tag, wiegand)).toBeNull();
    }
  );

  it.each(['1', '0042', '12345678', ' 12345678 '])(
    'accepts digits within the cap: %o',
    (tag) => {
      expect(rfidFormatMessage(tag, wiegand)).toBeNull();
    }
  );

  it.each(['NA', '04A1B2', '12 34', '-123', '1.5', '\u00b2', '\u0661\u0662'])(
    'refuses anything but ASCII digits: %o',
    (tag) => {
      expect(rfidFormatMessage(tag, wiegand)).toEqual({
        key: 'validation.rfidMustBeNumeric',
      });
    }
  );

  it('refuses a tag longer than the cap, naming it', () => {
    expect(rfidFormatMessage('123456789', wiegand)).toEqual({
      key: 'validation.rfidTooLong',
      params: { max: '8' },
    });
  });

  it('reports not-numeric before too-long', () => {
    expect(rfidFormatMessage('x'.repeat(9), wiegand)).toEqual({
      key: 'validation.rfidMustBeNumeric',
    });
  });

  it('applies numeric-only without a cap of its own', () => {
    expect(
      rfidFormatMessage('1234567890123', { numericOnly: true, maxLength: 20 })
    ).toBeNull();
  });

  // Python's len(), and so the backend, counts code points, not UTF-16 units.
  it('counts characters the way the backend does', () => {
    const cap = { numericOnly: false, maxLength: 2 };
    expect(rfidFormatMessage('\u{1F600}\u{1F600}', cap)).toBeNull();
    expect(rfidFormatMessage('\u{1F600}\u{1F600}x', cap)).not.toBeNull();
  });

  it('uses the keys it is given, for the signup wording', () => {
    expect(rfidFormatMessage('NA', wiegand, ACCESS_CARD_FORMAT_KEYS)).toEqual({
      key: 'accessCard.mustBeNumeric',
    });
    expect(
      rfidFormatMessage('123456789', wiegand, ACCESS_CARD_FORMAT_KEYS)
    ).toEqual({ key: 'accessCard.tooLong', params: { max: '8' } });
  });

  // A 7-byte MIFARE UID in hex: the cap works without numeric-only.
  it('applies a length cap without numeric-only', () => {
    const mifare = { numericOnly: false, maxLength: 14 };
    expect(rfidFormatMessage('04A1B2C3D4E5F6', mifare)).toBeNull();
    expect(rfidFormatMessage('04A1B2C3D4E5F6A', mifare)).toEqual({
      key: 'validation.rfidTooLong',
      params: { max: '14' },
    });
  });
});

describe('rfidLegacyTagMessage', () => {
  const wiegand = { numericOnly: true, maxLength: 8 };

  // The format rule exempts a member's existing tag so their other details
  // stay editable; this says why that tag isn't reaching the doors.
  it('flags an existing tag that breaks the rules', () => {
    expect(rfidLegacyTagMessage('04A1B2', '04A1B2', wiegand)).toEqual({
      key: 'validation.rfidNotSynced',
    });
  });

  it('is null for an existing tag that follows the rules', () => {
    expect(rfidLegacyTagMessage('1234', '1234', wiegand)).toBeNull();
  });

  it('is null once the tag is being changed (the format rule takes over)', () => {
    expect(rfidLegacyTagMessage('04A1B2', '04A1B', wiegand)).toBeNull();
  });

  it.each([null, undefined, ''])('is null with no existing tag: %o', (tag) => {
    expect(rfidLegacyTagMessage(tag, '', wiegand)).toBeNull();
  });

  it('is null before config has loaded', () => {
    expect(rfidLegacyTagMessage('NA', 'NA', undefined)).toBeNull();
  });
});

describe('rfidHeldByMessage', () => {
  it('names the holder', () => {
    expect(rfidHeldByMessage('Ada Lovelace')).toEqual({
      key: 'validation.rfidAlreadyInUse',
      params: { name: 'Ada Lovelace' },
    });
  });

  // A holder with no name set must not read as "assigned to ."
  it.each([null, undefined, ''])(
    'falls back to the nameless message for %s',
    (usedBy) => {
      expect(rfidHeldByMessage(usedBy)).toEqual({
        key: 'validation.rfidAlreadyInUseNoName',
      });
    }
  );
});

describe('rfidSaveErrorMessage', () => {
  it('names the holder of a collision', () => {
    expect(
      rfidSaveErrorMessage({
        message: 'validation.rfidAlreadyInUse',
        usedBy: 'Ada Lovelace',
      })
    ).toEqual({
      key: 'validation.rfidAlreadyInUse',
      params: { name: 'Ada Lovelace' },
    });
  });

  it('passes the nameless collision through', () => {
    expect(
      rfidSaveErrorMessage({ message: 'validation.rfidAlreadyInUseNoName' })
    ).toEqual({ key: 'validation.rfidAlreadyInUseNoName' });
  });

  it('names the length cap of a too-long tag', () => {
    expect(
      rfidSaveErrorMessage({ message: 'validation.rfidTooLong', maxLength: 8 })
    ).toEqual({ key: 'validation.rfidTooLong', params: { max: '8' } });
  });

  it.each([
    undefined,
    {},
    { message: 'validation.rfidMustBeNumeric' },
    { message: 'error.screenNameAlreadyExists' },
    { message: 'error.accountAlreadyExists' },
  ])('leaves other refusals to the caller: %o', (data) => {
    expect(rfidSaveErrorMessage(data)).toBeNull();
  });
});

describe('rfidInUseMessage', () => {
  it('is null for a free tag', () => {
    expect(rfidInUseMessage({ inUse: false })).toBeNull();
  });

  it('names the holder of a tag in use', () => {
    expect(rfidInUseMessage({ inUse: true, usedBy: 'Ada Lovelace' })).toEqual({
      key: 'validation.rfidAlreadyInUse',
      params: { name: 'Ada Lovelace' },
    });
  });

  it('falls back to the nameless message for a nameless holder', () => {
    expect(rfidInUseMessage({ inUse: true, usedBy: null })).toEqual({
      key: 'validation.rfidAlreadyInUseNoName',
    });
  });
});
