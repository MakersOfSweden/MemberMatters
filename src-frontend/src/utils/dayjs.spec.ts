import { afterEach, describe, expect, it, vi } from 'vitest';
import messages, { fallbackLocale } from '../i18n';
import dayjs, {
  dayjsLocaleLoaders,
  resolveAppLocale,
  setDateLocale,
} from './dayjs';

afterEach(() => {
  dayjs.locale('en');
  vi.restoreAllMocks();
});

describe('resolveAppLocale', () => {
  const available = ['en-AU', 'en-US', 'sv-SE', 'fr'];

  it('uses the exact locale when the app has it', () => {
    expect(resolveAppLocale('sv-SE', available, 'en-AU')).toBe('sv-SE');
  });

  it('falls back to the bare language when the app has that', () => {
    expect(resolveAppLocale('fr-CA', available, 'en-AU')).toBe('fr');
  });

  // Mirrors vue-i18n: a bare language doesn't pick a regional variant (so a
  // bare "sv" gets en-AU text today), and dates stay in the same language as
  // the text around them. Matching "sv" to "sv-SE" belongs in vue-i18n's
  // locale negotiation, for text and dates together.
  it.each(['de-DE', 'en-CA', 'sv'])(
    'uses the fallback for %s, which the app has no messages for',
    (requested) => {
      expect(resolveAppLocale(requested, available, 'en-AU')).toBe('en-AU');
    }
  );
});

describe('setDateLocale', () => {
  it('has a dayjs locale for every app language', () => {
    expect(Object.keys(dayjsLocaleLoaders).sort()).toEqual(
      Object.keys(messages).sort()
    );
  });

  it.each(Object.keys(dayjsLocaleLoaders))(
    'loads a dayjs locale for %s',
    async (appLocale) => {
      const name = await setDateLocale(appLocale, fallbackLocale);

      expect(dayjs.locale()).toBe(name);
    }
  );

  it('uses the fallback language for a browser locale the app lacks', async () => {
    expect(await setDateLocale('de-DE', fallbackLocale)).toBe('en-au');
  });

  it('keeps the current locale if the chunk fails to load', async () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    await setDateLocale('sv-SE', fallbackLocale);

    const name = await setDateLocale('en-AU', fallbackLocale, {
      'en-AU': () => Promise.reject(new Error('chunk failed')),
    });

    expect(name).toBe('sv');
    expect(dayjs.locale()).toBe('sv');
    expect(warn).toHaveBeenCalledOnce();
  });
});
