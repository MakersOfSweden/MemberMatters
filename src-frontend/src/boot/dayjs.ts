import { defineBoot } from '#q-app';
import { i18n } from './i18n';
import { fallbackLocale } from '../i18n';
import { setDateLocale } from '../utils/dayjs';

// Dates follow the app's language (vue-i18n's locale, which starts as the
// browser's). Awaited, so the first render already uses the right locale.
export default defineBoot(async () => {
  await setDateLocale(i18n.global.locale.value, fallbackLocale);
});
