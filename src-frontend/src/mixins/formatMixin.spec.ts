import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { formatDate, formatDateSimple, formatDay } from './formatMixin';

// What the API sends: ISO 8601 in UTC. 08:15 UTC is 10:15 in Stockholm (CEST).
const API_DATE = '2026-09-24T08:15:00.000Z';
// 23:30 UTC on New Year's Eve is already 00:30 on 1 Jan 2027 in Stockholm.
const API_DATE_LOCAL_NEXT_DAY = '2026-12-31T23:30:00Z';

const originalTz = process.env.TZ;

beforeAll(() => {
  process.env.TZ = 'Europe/Stockholm';
});

afterAll(() => {
  // Assigning undefined would store the string "undefined".
  if (originalTz === undefined) delete process.env.TZ;
  else process.env.TZ = originalTz;
});

describe('formatting an API date', () => {
  it('formats in the local timezone', () => {
    expect(formatDate(API_DATE)).toBe('24 Sep 2026, 10:15 am');
    expect(formatDate(API_DATE, false)).toBe('24 Sep 2026');
    expect(formatDay(API_DATE)).toBe('24 Sep 2026');
    expect(formatDateSimple(API_DATE)).toBe('24/09/2026, 10:15 am');
    expect(formatDateSimple(API_DATE, false)).toBe('24/Sep/2026');
  });

  it('shows the local day, not the UTC one', () => {
    expect(formatDate(API_DATE_LOCAL_NEXT_DAY)).toBe('1 Jan 2027, 12:30 am');
  });
});
