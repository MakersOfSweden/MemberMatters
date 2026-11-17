// The browser build: the package's default entry is the Node stream API,
// which does nothing in a browser bundle.
import { stringify } from 'csv-stringify/browser/esm/sync';
import type { MemberProfile } from 'types/member';

// Flat rows, because csv-stringify's `columns` option reads top-level keys
// only: `'name.full'` is a key lookup, not a nested path.
export function membersToCsv(members: MemberProfile[]): string {
  return stringify(
    members.map((member) => [member.name.full, member.email, member.state])
  );
}
