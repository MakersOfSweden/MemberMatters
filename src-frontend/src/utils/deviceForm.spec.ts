import { describe, it, expect } from 'vitest';
import { keepFormFields } from './deviceForm';

describe('keepFormFields', () => {
  it('keeps what is on screen and takes everything else fresh', () => {
    const shown = {
      id: 3,
      name: 'Lathe (half-typed',
      description: 'Back room',
      offline: false,
      authorisedMembers: [],
    };
    const fresh = {
      id: 3,
      name: 'Lathe',
      description: 'Back room',
      offline: true,
      authorisedMembers: [{ userId: 7 }],
    };

    expect(keepFormFields(fresh, shown)).toEqual({
      id: 3,
      name: 'Lathe (half-typed',
      description: 'Back room',
      offline: true,
      authorisedMembers: [{ userId: 7 }],
    });
  });

  it('takes a form field fresh when the shown device lacks it', () => {
    expect(keepFormFields({ id: 1, hiddenToMembers: true }, { id: 1 })).toEqual(
      {
        id: 1,
        hiddenToMembers: true,
      }
    );
  });
});
