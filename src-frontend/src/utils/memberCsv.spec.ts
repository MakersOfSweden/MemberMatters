import { describe, it, expect } from 'vitest';
import { membersToCsv } from './memberCsv';
import type { MemberProfile } from 'types/member';

const member = (full: string, email: string, state = 'active') =>
  ({ name: { full }, email, state }) as unknown as MemberProfile;

describe('membersToCsv', () => {
  it('writes full name, email and state, one line per member', () => {
    const csv = membersToCsv([
      member('Ada Lovelace', 'ada@example.org'),
      member('Alan Turing', 'alan@example.org', 'inactive'),
    ]);

    expect(csv).toBe(
      'Ada Lovelace,ada@example.org,active\n' +
        'Alan Turing,alan@example.org,inactive\n'
    );
  });

  it('quotes values containing commas or quotes', () => {
    const csv = membersToCsv([member('Smith, "Jo"', 'jo@example.org')]);

    expect(csv).toBe('"Smith, ""Jo""",jo@example.org,active\n');
  });

  it('is empty when there are no members', () => {
    expect(membersToCsv([])).toBe('');
  });
});
