import { describe, it, expect } from 'vitest';
import { fieldErrorKeys } from './fieldErrors';

describe('fieldErrorKeys', () => {
  it('lists every key of every field, in order', () => {
    expect(
      fieldErrorKeys({
        new: ['error.passwordTooShort', 'error.passwordTooCommon'],
        mobile: ['validation.invalidPhone'],
      })
    ).toEqual([
      'error.passwordTooShort',
      'error.passwordTooCommon',
      'validation.invalidPhone',
    ]);
  });

  it('accepts a field with a single key rather than a list', () => {
    expect(fieldErrorKeys({ mobile: 'error.fieldRequired' })).toEqual([
      'error.fieldRequired',
    ]);
  });

  it('gives each key once', () => {
    expect(
      fieldErrorKeys({
        password: ['error.passwordInvalid'],
        email: ['error.passwordInvalid', 'error.fieldRequired'],
      })
    ).toEqual(['error.passwordInvalid', 'error.fieldRequired']);
  });

  it.each([
    ['no body', undefined],
    ['a null body', null],
    ['an empty body', {}],
    ['an HTML error page', '<html>Bad Request</html>'],
    ['a bare list', ['error.fieldRequired']],
  ])('finds no keys in %s', (_, data) => {
    expect(fieldErrorKeys(data)).toEqual([]);
  });

  it('skips values that are not keys', () => {
    expect(
      fieldErrorKeys({ new: ['error.passwordTooShort', 3, null], detail: {} })
    ).toEqual(['error.passwordTooShort']);
  });
});
