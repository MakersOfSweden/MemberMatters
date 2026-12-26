// Shared by the admin member lists' "Export CSV" and "Copy Email List" so both
// tabs export exactly the rows on screen, in the same shape.

// The sync build: the default csv-stringify entry is a Node stream Transform,
// which crashes in the browser bundle ("Cannot read properties of undefined
// (reading 'call')"), so Export CSV never produced a file.
import { stringify } from 'csv-stringify/sync';
import { MemberProfile } from 'types/member';
import enAU from '../i18n/en-AU';
import { ApiDate } from '../mixins/formatMixin';
import dayjs from './dayjs';
import {
  signupStepState,
  SignupStep,
  SignupStepStateName,
} from './signupSteps';

export interface CsvColumn<T> {
  header: string;
  value: (row: T) => string | number | null | undefined;
}

// One checkbox in the export dialog. Most fill one column; the signup steps
// fill one per step.
export interface ExportField<T> {
  key: string;
  label: string;
  columns: CsvColumn<T>[];
  // Ticked until the admin has exported once on this device.
  checked: boolean;
}

function exportField<T>(
  key: string,
  label: string,
  value: CsvColumn<T>['value'],
  checked = false
): ExportField<T> {
  return { key, label, columns: [{ header: label, value }], checked };
}

// A fixed English format rather than formatDate's, which follows the browser
// language: the same export then reads the same whoever downloads it.
const exportDate = (date: ApiDate | null) =>
  date ? dayjs(date).locale('en').format('D MMM YYYY, h:mm a') : '';

// What either tab of the members page can export. The admin UI is English, so
// the labels and status values are English whatever the browser language.
export function memberExportFields<T extends MemberProfile>(
  collectVehicleRegistrationPlate: boolean
): ExportField<T>[] {
  return [
    exportField('id', 'ID', (m) => m.id, true),
    exportField('name', 'Name', (m) => m.name.full, true),
    exportField('email', 'Email', (m) => m.email, true),
    exportField('phone', 'Phone', (m) => m.phone, true),
    exportField(
      'state',
      'Membership state',
      (m) => enAU.adminTools.memberStatusString[m.state] ?? m.state,
      true
    ),
    exportField(
      'subscriptionStatus',
      'Payment status',
      (m) =>
        enAU.adminTools.subscriptionStatusString[m.subscriptionStatus] ??
        m.subscriptionStatus
    ),
    exportField('screenName', 'Screen name', (m) => m.screenName),
    exportField('registrationDate', 'Registration date', (m) =>
      exportDate(m.registrationDate)
    ),
    exportField('lastSeen', 'Last seen', (m) => exportDate(m.lastSeen)),
    exportField('lastInduction', 'Last induction', (m) =>
      exportDate(m.lastInduction)
    ),
    exportField('termsAcceptedAt', 'Terms accepted', (m) =>
      exportDate(m.termsAcceptedAt)
    ),
    ...(collectVehicleRegistrationPlate
      ? [
          exportField<T>(
            'vehicleRegistrationPlate',
            'Vehicle plate',
            (m) => m.vehicleRegistrationPlate
          ),
        ]
      : []),
  ];
}

const STEP_HEADERS: Record<SignupStep, string> = {
  payment: enAU.membershipStatusCard.payment,
  terms: enAU.signup.termsAcceptance,
  induction: enAU.signup.induction,
  accessCard: enAU.signup.accessCard,
};

const STEP_STATES: Record<SignupStepStateName, string> = {
  complete: enAU.signupProgress.complete,
  pending: enAU.signupProgress.pending,
  outstanding: enAU.signupProgress.required,
};

interface SignupStepsRow {
  requiredSteps: string[] | null;
  subscriptionStatus: string;
}

export function signupStepsField<T extends SignupStepsRow>(
  steps: SignupStep[]
): ExportField<T> {
  return {
    key: 'signupSteps',
    label: 'Signup steps',
    columns: steps.map((step) => ({
      header: STEP_HEADERS[step],
      value: (row: T) =>
        STEP_STATES[
          signupStepState(step, row.requiredSteps, row.subscriptionStatus)
        ],
    })),
    checked: true,
  };
}

// The ticked fields' columns, in the order the dialog lists the fields.
export function pickedColumns<T>(
  fields: ExportField<T>[],
  picked: string[]
): CsvColumn<T>[] {
  return fields
    .filter((field) => picked.includes(field.key))
    .flatMap((field) => field.columns);
}

// The picks saved by the last export on this device, minus fields that are no
// longer offered (a feature switched off); the defaults if none are left.
export function initialPicks<T>(
  fields: ExportField<T>[],
  saved: unknown
): string[] {
  const known = Array.isArray(saved)
    ? fields.map((field) => field.key).filter((key) => saved.includes(key))
    : [];
  return known.length
    ? known
    : fields.filter((field) => field.checked).map((field) => field.key);
}

// What the export dialog asks; also what is remembered for the next export.
export interface ExportChoices {
  fields: string[];
  excludeOptedOut: boolean;
  escaped: boolean;
}

// The dialog's starting state: the last export's choices on this device, or
// the defaults for anything not saved.
export function initialExportChoices<T>(
  fields: ExportField<T>[],
  saved: unknown,
  excludeOptedOutByDefault: boolean
): ExportChoices {
  const prefs = (saved && typeof saved === 'object' ? saved : {}) as Record<
    string,
    unknown
  >;
  return {
    fields: initialPicks(fields, prefs.fields),
    excludeOptedOut:
      typeof prefs.excludeOptedOut === 'boolean'
        ? prefs.excludeOptedOut
        : excludeOptedOutByDefault,
    // Double-clicking the file into Excel is the common case.
    escaped: typeof prefs.escaped === 'boolean' ? prefs.escaped : true,
  };
}

// A header row, then one row per member. Missing values become empty cells
// rather than the string "null".
export function buildCsvRows<T>(
  rows: T[],
  columns: CsvColumn<T>[]
): string[][] {
  return [
    columns.map((column) => column.header),
    ...rows.map((row) =>
      columns.map((column) => {
        const value = column.value(row);
        return value === null || value === undefined ? '' : String(value);
      })
    ),
  ];
}

// `escaped` is the dialog's "CSV with escaped fields", for opening in a
// spreadsheet. Members type their own names, so a cell starting with = + - @
// gets a leading ' rather than running as a formula; the byte-order mark makes
// Excel read the file as UTF-8 instead of mangling å, ä and ö.
export function toCsv<T>(
  rows: T[],
  columns: CsvColumn<T>[],
  { escaped = false } = {}
): string {
  const csv = stringify(buildCsvRows(rows, columns), {
    escape_formulas: escaped,
  });
  return escaped ? `\uFEFF${csv}` : csv;
}

interface EmailExportable {
  email: string;
  excludeFromEmailExport: boolean;
}

// Members an admin has opted out of email exports are left off.
export function emailExportMembers<T extends EmailExportable>(rows: T[]): T[] {
  return rows.filter((row) => !row.excludeFromEmailExport);
}

export function memberEmailList(rows: EmailExportable[]): string {
  return emailExportMembers(rows)
    .map((row) => row.email)
    .join(',');
}
