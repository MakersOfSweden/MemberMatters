import { describe, it, expect } from 'vitest';
import {
  rfidHeldByMessage,
  rfidInUseMessage,
  rfidSaveErrorMessage,
} from './rfid';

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

  it.each([
    undefined,
    {},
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
