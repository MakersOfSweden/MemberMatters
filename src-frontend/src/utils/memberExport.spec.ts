import { afterEach, describe, expect, it, vi } from 'vitest';
import { MemberProfile } from 'types/member';
import { fallbackLocale } from '../i18n';
import dayjs, { setDateLocale } from './dayjs';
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

  const risky = [
    { value: '=1+1' },
    { value: '+46701234567' },
    { value: '-2' },
    { value: '@SUM(A1)' },
    { value: '=HYPERLINK("https://evil.example","Click")' },
    { value: 'Åsa' },
  ];
  const valueColumn = [
    { header: 'Value', value: (row: { value: string }) => row.value },
  ];

  it('writes pure CSV exactly as stored, with no byte-order mark', () => {
    expect(toCsv(risky, valueColumn)).toBe(
      'Value\n' +
        '=1+1\n' +
        '+46701234567\n' +
        '-2\n' +
        '@SUM(A1)\n' +
        '"=HYPERLINK(""https://evil.example"",""Click"")"\n' +
        'Åsa\n'
    );
  });

  it('escapes formula cells and adds a byte-order mark for spreadsheets', () => {
    expect(toCsv(risky, valueColumn, { escaped: true })).toBe(
      '\uFEFFValue\n' +
        "'=1+1\n" +
        "'+46701234567\n" +
        "'-2\n" +
        "'@SUM(A1)\n" +
        '"\'=HYPERLINK(""https://evil.example"",""Click"")"\n' +
        'Åsa\n'
    );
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

  describe('dates', () => {
    afterEach(() => {
      dayjs.locale('en');
      vi.unstubAllEnvs();
    });

    it.each(['en-AU', 'sv-SE', 'en-US'])(
      'are written the same in a %s browser',
      async (browserLocale) => {
        vi.stubEnv('TZ', 'Europe/Stockholm');
        await setDateLocale(browserLocale, fallbackLocale);
        const member = {
          registrationDate: '2026-05-04T13:05:00.000Z',
        } as unknown as MemberProfile;

        expect(
          buildCsvRows(
            [member],
            pickedColumns(memberExportFields(false), ['registrationDate'])
          )[1]
        ).toEqual(['4 May 2026, 3:05 pm']);
      }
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
      escaped: true,
    });
    expect(initialExportChoices(fields, 'garbage', false)).toEqual({
      fields: ['one'],
      excludeOptedOut: false,
      escaped: true,
    });
  });

  it('restores the last export, including unticked choices', () => {
    const saved = { fields: ['three'], excludeOptedOut: false, escaped: false };
    expect(initialExportChoices(fields, saved, true)).toEqual(saved);
  });

  it('falls back to the default for a choice that was never saved', () => {
    expect(initialExportChoices(fields, { fields: ['two'] }, true)).toEqual({
      fields: ['two'],
      excludeOptedOut: true,
      escaped: true,
    });
  });
});
