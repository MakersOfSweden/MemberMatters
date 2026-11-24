import { describe, it, expect } from 'vitest';
import { hasPagePermission } from './pagePermission';

describe('hasPagePermission', () => {
  it('lets anyone through a page that needs no permission', () => {
    expect(hasPagePermission(null, undefined)).toBe(true);
    expect(hasPagePermission({ permissions: {} }, '')).toBe(true);
  });

  it('needs the flag to be true', () => {
    const trainer = { permissions: { interlockTrainer: true } };
    expect(hasPagePermission(trainer, 'interlockTrainer')).toBe(true);
    expect(
      hasPagePermission(
        { permissions: { interlockTrainer: false } },
        'interlockTrainer'
      )
    ).toBe(false);
  });

  it('fails closed while the profile is missing', () => {
    expect(hasPagePermission(null, 'interlockTrainer')).toBe(false);
    expect(hasPagePermission(undefined, 'interlockTrainer')).toBe(false);
    expect(hasPagePermission({}, 'interlockTrainer')).toBe(false);
  });

  it('does not let staff through on that alone', () => {
    expect(
      hasPagePermission({ permissions: { staff: true } }, 'interlockTrainer')
    ).toBe(false);
  });
});
