import { afterAll, afterEach, beforeAll, describe, expect, it } from 'vitest';
import { fallbackLocale } from '../i18n';
import dayjs, { setDateLocale } from '../utils/dayjs';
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

afterEach(() => {
  dayjs.locale('en');
});

describe('formatting an API date in the app locale', () => {
  it('formats in Australian English', async () => {
    await setDateLocale('en-AU', fallbackLocale);

    expect(formatDate(API_DATE)).toBe('24 Sep 2026 10:15 AM');
    expect(formatDate(API_DATE, false)).toBe('24 Sep 2026');
    expect(formatDay(API_DATE)).toBe('24 Sep 2026');
    expect(formatDateSimple(API_DATE)).toBe('24/09/2026 10:15 AM');
    expect(formatDateSimple(API_DATE, false)).toBe('24/09/2026');
  });

  it('formats in Swedish', async () => {
    await setDateLocale('sv-SE', fallbackLocale);

    expect(formatDate(API_DATE)).toBe('24 sep 2026 10:15');
    expect(formatDate(API_DATE, false)).toBe('24 sep 2026');
    expect(formatDay(API_DATE)).toBe('24 sep 2026');
    expect(formatDateSimple(API_DATE)).toBe('2026-09-24 10:15');
    expect(formatDateSimple(API_DATE, false)).toBe('2026-09-24');
  });

  it('formats in American English', async () => {
    await setDateLocale('en-US', fallbackLocale);

    expect(formatDate(API_DATE)).toBe('Sep 24, 2026 10:15 AM');
    expect(formatDateSimple(API_DATE, false)).toBe('09/24/2026');
  });

  it('shows the local day, not the UTC one', async () => {
    await setDateLocale('sv-SE', fallbackLocale);

    expect(formatDate(API_DATE_LOCAL_NEXT_DAY)).toBe('1 jan 2027 00:30');
  });
});
