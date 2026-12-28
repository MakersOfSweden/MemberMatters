import dayjs from 'dayjs';
import localizedFormat from 'dayjs/plugin/localizedFormat';

// Localized format tokens (L, LL, lll, LT, ...) render in the active locale.
dayjs.extend(localizedFormat);

type LocaleModule = { default: ILocale };

// One dayjs locale per app language, keyed like the vue-i18n messages in
// src/i18n/index.ts (a spec keeps the two in step). Each is loaded on demand,
// so only the locale in use is downloaded.
export const dayjsLocaleLoaders: Record<string, () => Promise<LocaleModule>> = {
  'en-AU': () => import('dayjs/locale/en-au'),
  'en-GB': () => import('dayjs/locale/en-gb'),
  'en-IE': () => import('dayjs/locale/en-ie'),
  'en-NZ': () => import('dayjs/locale/en-nz'),
  // dayjs's built-in English, not dayjs/locale/en: that copy would replace it
  // and drop the English formats the localizedFormat plugin adds to it.
  'en-US': async () => ({ default: dayjs.Ls.en }),
  'sv-SE': () => import('dayjs/locale/sv'),
};

/**
 * The app language a requested locale ends up in, resolved the way vue-i18n
 * resolves its messages: the exact locale, then its bare language, then the
 * fallback. Dates then use the same language as the text around them.
 */
export function resolveAppLocale(
  requested: string,
  available: string[],
  fallback: string
): string {
  if (available.includes(requested)) return requested;
  const language = requested.split('-')[0];
  if (available.includes(language)) return language;
  return fallback;
}

/**
 * Load the dayjs locale for an app locale and make it the global default, so
 * every dayjs format and relative time uses it. Resolves to the dayjs locale
 * now in use. If the locale can't be loaded (e.g. its chunk fails to
 * download), dayjs keeps its current locale rather than breaking the caller.
 */
export async function setDateLocale(
  appLocale: string,
  fallback: string,
  loaders: Record<string, () => Promise<LocaleModule>> = dayjsLocaleLoaders
): Promise<string> {
  const resolved = resolveAppLocale(appLocale, Object.keys(loaders), fallback);
  try {
    const { default: locale } = await loaders[resolved]();
    return dayjs.locale(locale);
  } catch (error) {
    console.warn(`Could not load the date locale for ${resolved}`, error);
    return dayjs.locale();
  }
}

export default dayjs;
