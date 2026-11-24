import { describe, it, expect } from 'vitest';
import { grantCaption } from './interlockAccess';

const day = (date: string) => `day(${date})`;

describe('grantCaption', () => {
  it('names the granter and the date', () => {
    expect(
      grantCaption(
        { grantedBy: 'Grace Hopper', grantedDate: '2026-03-01T09:30:00.000Z' },
        day
      )
    ).toEqual({
      key: 'access.grantedByOn',
      params: { name: 'Grace Hopper', date: 'day(2026-03-01T09:30:00.000Z)' },
    });
  });

  it('names the granter alone when the date is unknown', () => {
    expect(
      grantCaption({ grantedBy: 'Grace Hopper', grantedDate: null }, day)
    ).toEqual({ key: 'access.grantedBy', params: { name: 'Grace Hopper' } });
  });

  it('falls back to plain authorised when nobody is recorded', () => {
    expect(
      grantCaption(
        { grantedBy: null, grantedDate: '2026-03-01T09:30:00.000Z' },
        day
      )
    ).toEqual({ key: 'access.authorised', params: {} });
  });
});
