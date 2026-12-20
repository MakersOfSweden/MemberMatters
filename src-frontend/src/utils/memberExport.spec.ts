import { describe, expect, it } from 'vitest';
import { MemberProfile } from 'types/member';
import {
  buildCsvRows,
  emailExportMembers,
  ExportField,
  initialExportChoices,
  initialPicks,
  memberEmailList,
  memberExportFields,
  pickedColumns,
  signupStepsField,
  toCsv,
} from './memberExport';

const rows = [
  { name: 'Ada', email: 'ada@example.com', excludeFromEmailExport: false },
  { name: 'Bob', email: 'bob@example.com', excludeFromEmailExport: true },
  { name: 'Cy', email: 'cy@example.com', excludeFromEmailExport: false },
];

describe('buildCsvRows', () => {
  it('starts with a header row and maps each value', () => {
    expect(
      buildCsvRows(rows.slice(0, 1), [
        { header: 'Name', value: (row) => row.name },
        { header: 'Shout', value: (row) => row.name.toUpperCase() },
      ])
    ).toEqual([
      ['Name', 'Shout'],
      ['Ada', 'ADA'],
    ]);
  });

  it('writes missing values as empty cells', () => {
    expect(
      buildCsvRows(rows.slice(0, 1), [
        { header: 'Null', value: () => null },
        { header: 'Undefined', value: () => undefined },
        { header: 'Zero', value: () => 0 },
      ])[1]
    ).toEqual(['', '', '0']);
  });
});

describe('emailExportMembers', () => {
  it('leaves out opted-out members and keeps the rest in order', () => {
    expect(emailExportMembers(rows).map((row) => row.name)).toEqual([
      'Ada',
      'Cy',
    ]);
  });
});

describe('memberEmailList', () => {
  it('leaves out members excluded from email exports', () => {
    expect(memberEmailList(rows)).toBe('ada@example.com,cy@example.com');
  });

  it('is empty for no rows', () => {
    expect(memberEmailList([])).toBe('');
  });
});

describe('toCsv', () => {
  it('quotes values that need it', () => {
    expect(
      toCsv(
        [{ name: 'Smith, "Jo"' }],
        [{ header: 'Name', value: (row) => row.name }]
      )
    ).toBe('Name\n"Smith, ""Jo"""\n');
  });
});

const member = {
  id: 7,
  name: { first: 'Åsa', last: 'Öberg', full: 'Åsa Öberg' },
  email: 'asa@example.com',
  phone: '+46701234567',
  state: 'noob',
  subscriptionStatus: 'cancelling',
  screenName: 'asa',
  registrationDate: '2026-09-24T08:15:00.000Z',
  lastSeen: null,
  lastInduction: null,
  termsAcceptedAt: null,
  vehicleRegistrationPlate: 'ABC 123',
  excludeFromEmailExport: false,
} as unknown as MemberProfile;

const keys = (fields: ExportField<unknown>[]) =>
  fields.map((field) => field.key);

describe('memberExportFields', () => {
  it('ticks ID, name, email, phone and membership state by default', () => {
    expect(initialPicks(memberExportFields(false), undefined)).toEqual([
      'id',
      'name',
      'email',
      'phone',
      'state',
    ]);
  });

  it('writes English headers and status labels', () => {
    const fields = memberExportFields(false);
    const picked = ['id', 'name', 'email', 'phone', 'state'];
    expect(
      toCsv([member], pickedColumns(fields, [...picked, 'subscriptionStatus']))
    ).toBe(
      'ID,Name,Email,Phone,Membership state,Payment status\n' +
        '7,Åsa Öberg,asa@example.com,+46701234567,New Member,Cancelling\n'
    );
  });

  it('leaves dates that never happened empty', () => {
    const [registered, lastSeen] = buildCsvRows(
      [member],
      pickedColumns(memberExportFields(false), ['registrationDate', 'lastSeen'])
    )[1];
    expect(registered).not.toBe('');
    expect(lastSeen).toBe('');
  });

  it('offers the vehicle plate only when signup collects it', () => {
    expect(keys(memberExportFields(false))).not.toContain(
      'vehicleRegistrationPlate'
    );
    expect(keys(memberExportFields(true))).toContain(
      'vehicleRegistrationPlate'
    );
  });
});

describe('signupStepsField', () => {
  it('fills one column per enabled step with its English state', () => {
    const field = signupStepsField(['payment', 'terms', 'induction']);
    expect(
      toCsv(
        [{ requiredSteps: ['induction'], subscriptionStatus: 'pending' }],
        field.columns
      )
    ).toBe(
      'Payment,Terms & Conditions,Induction\nPending,Complete,Outstanding\n'
    );
  });
});

const fields: ExportField<{ a: string }>[] = [
  { key: 'one', label: 'One', checked: true, columns: [] },
  {
    key: 'two',
    label: 'Two',
    checked: false,
    columns: [
      { header: 'Two a', value: (row) => row.a },
      { header: 'Two b', value: (row) => row.a },
    ],
  },
  {
    key: 'three',
    label: 'Three',
    checked: false,
    columns: [{ header: 'Three', value: (row) => row.a }],
  },
];

describe('pickedColumns', () => {
  it('keeps the dialog order, whatever order the boxes were ticked in', () => {
    expect(
      pickedColumns(fields, ['three', 'two']).map((column) => column.header)
    ).toEqual(['Two a', 'Two b', 'Three']);
  });
});

describe('initialPicks', () => {
  it('starts from the defaults when nothing is saved', () => {
    expect(initialPicks(fields, undefined)).toEqual(['one']);
    expect(initialPicks(fields, 'garbage')).toEqual(['one']);
  });

  it('restores the last picks, minus fields no longer offered', () => {
    expect(initialPicks(fields, ['three', 'gone', 'two'])).toEqual([
      'two',
      'three',
    ]);
  });

  it('falls back to the defaults when none of the saved picks exist', () => {
    expect(initialPicks(fields, ['gone'])).toEqual(['one']);
  });
});

describe('initialExportChoices', () => {
  it('uses the defaults when nothing is saved', () => {
    expect(initialExportChoices(fields, null, true)).toEqual({
      fields: ['one'],
      excludeOptedOut: true,
    });
    expect(initialExportChoices(fields, 'garbage', false)).toEqual({
      fields: ['one'],
      excludeOptedOut: false,
    });
  });

  it('restores the last export, including an unticked opt-out box', () => {
    expect(
      initialExportChoices(
        fields,
        { fields: ['three'], excludeOptedOut: false },
        true
      )
    ).toEqual({ fields: ['three'], excludeOptedOut: false });
  });

  it('falls back to the default for a choice that was never saved', () => {
    expect(initialExportChoices(fields, { fields: ['two'] }, true)).toEqual({
      fields: ['two'],
      excludeOptedOut: true,
    });
  });
});
