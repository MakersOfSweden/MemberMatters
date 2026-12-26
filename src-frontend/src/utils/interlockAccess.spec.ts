import { describe, it, expect } from 'vitest';
import {
  enterAction,
  grantCaption,
  indexOfId,
  membersWithRole,
  stepIndex,
} from './interlockAccess';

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

describe('membersWithRole', () => {
  const member = (userId: number, role: 'user' | 'trainer') => ({
    userId,
    name: `Member ${userId}`,
    email: `${userId}@example.com`,
    role,
    grantedBy: null,
    grantedDate: null,
  });

  it('keeps only members with that role, in order', () => {
    const members = [
      member(1, 'user'),
      member(2, 'trainer'),
      member(3, 'user'),
    ];

    expect(membersWithRole(members, 'user').map((m) => m.userId)).toEqual([
      1, 3,
    ]);
    expect(membersWithRole(members, 'trainer').map((m) => m.userId)).toEqual([
      2,
    ]);
  });

  it('copes with a device that has no member list', () => {
    expect(membersWithRole(undefined, 'user')).toEqual([]);
  });
});

describe('indexOfId', () => {
  const list = [{ id: 7 }, { id: 3 }, { id: 9 }];

  it('finds a device by id, whether the id is a number or a string', () => {
    expect(indexOfId(list, 3)).toBe(1);
    expect(indexOfId(list, '9')).toBe(2);
  });

  it('says -1 when the device is gone', () => {
    expect(indexOfId(list, 4)).toBe(-1);
    expect(indexOfId(list, undefined)).toBe(-1);
  });
});

describe('stepIndex', () => {
  const list = [{ id: 7 }, { id: 3 }, { id: 9 }];

  it('steps from wherever the current device now sits', () => {
    // The fallback is stale on purpose: the id wins.
    expect(stepIndex(list, 3, 0, 1)).toBe(2);
    expect(stepIndex(list, 3, 0, -1)).toBe(0);
  });

  it('wraps around both ends', () => {
    expect(stepIndex(list, 9, 0, 1)).toBe(0);
    expect(stepIndex(list, 7, 0, -1)).toBe(2);
  });

  it('steps from the fallback when the current device has gone', () => {
    expect(stepIndex(list, 4, 1, 1)).toBe(2);
  });
});

describe('enterAction', () => {
  it('lets a highlighted option be picked first', () => {
    expect(enterAction(0, false)).toBe('select');
    expect(enterAction(2, true)).toBe('select');
  });

  it('submits once someone is chosen and nothing is highlighted', () => {
    expect(enterAction(-1, true)).toBe('submit');
  });

  it('does nothing with nobody chosen', () => {
    expect(enterAction(-1, false)).toBe('nothing');
  });
});
