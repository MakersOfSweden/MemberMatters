// A snapshot's `data` is either a breakdown by state (members, subscriptions)
// or by type (memberbucks transactions), or a single value (balances).
// The backend only lists the states it counted, so a state can be missing
// from some snapshots: e.g. no 'active' subscriptions until months in.
export interface MetricsBreakdownEntry {
  state?: string | null;
  type?: string | null;
  total: number;
}

export interface MetricsSnapshot {
  date: string;
  data: MetricsBreakdownEntry[] | { value: number };
}

export interface MetricsSeries {
  key: string;
  data: (number | null)[];
}

const VALUE_KEY = 'value';

const entryKey = (entry: MetricsBreakdownEntry | null | undefined) =>
  entry?.state || entry?.type || null;

const snapshotKeys = (snapshot: MetricsSnapshot): string[] =>
  Array.isArray(snapshot.data)
    ? snapshot.data.map(entryKey).filter((key): key is string => !!key)
    : [VALUE_KEY];

const pointFor = (snapshot: MetricsSnapshot, key: string): number | null => {
  if (Array.isArray(snapshot.data)) {
    const entry = snapshot.data.find((e) => entryKey(e) === key);
    return entry ? entry.total : null;
  }
  return key === VALUE_KEY ? snapshot.data.value : null;
};

// One chart series per state seen in any snapshot, in first-seen order. Each
// series has exactly one point per snapshot, null where the snapshot doesn't
// list that state, so every point lines up with its own date on the x-axis.
export function buildMetricsSeries(
  snapshots: MetricsSnapshot[]
): MetricsSeries[] {
  const keys = new Set(snapshots.flatMap(snapshotKeys));
  return [...keys].map((key) => ({
    key,
    data: snapshots.map((snapshot) => pointFor(snapshot, key)),
  }));
}

// The y-axis label formatter. ApexCharts' shared tooltip also calls it for a
// series with no point at the hovered date, so it has to accept null.
export function formatCount(val: number | null | undefined): string {
  return typeof val === 'number' ? val.toFixed(0) : '';
}
