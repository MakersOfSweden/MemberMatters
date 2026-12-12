import { describe, it, expect } from 'vitest';
import { createI18n } from 'vue-i18n';
import enAU from './en-AU';
import enUS from './en-US';

type Messages = { [key: string]: string | Messages };

function leafPaths(messages: Messages, prefix = ''): string[] {
  return Object.entries(messages).flatMap(([key, value]) =>
    typeof value === 'string'
      ? [prefix + key]
      : leafPaths(value, `${prefix}${key}.`)
  );
}

describe('en-US', () => {
  it('only overrides keys that en-AU has', () => {
    const auKeys = new Set(leafPaths(enAU as Messages));

    expect(
      leafPaths(enUS as Messages).filter((key) => !auKeys.has(key))
    ).toEqual([]);
  });

  it('falls back to en-AU key by key, as the app configures vue-i18n', () => {
    // Mirrors src/boot/i18n.ts.
    const i18n = createI18n({
      locale: 'en-US',
      fallbackLocale: 'en-AU',
      messages: { 'en-AU': enAU, 'en-US': enUS },
      legacy: false,
      fallbackWarn: false,
      missingWarn: false,
    });
    const t = i18n.global.t;

    expect(t('access.authorised')).toBe('Authorized');
    // A sibling key en-US doesn't override comes from en-AU.
    expect(t('access.grantAccess')).toBe('Grant Access');
    expect(t('access.grantedBy', { name: 'Ada' })).toBe('Granted by Ada');
  });
});
