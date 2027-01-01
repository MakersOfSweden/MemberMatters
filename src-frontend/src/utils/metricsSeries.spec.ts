import { describe, it, expect } from 'vitest';
import {
  buildMetricsSeries,
  formatCount,
  MetricsBreakdownEntry,
  MetricsSnapshot,
} from './metricsSeries';

const snapshot = (
  date: string,
  data: MetricsBreakdownEntry[] | { value: number }
): MetricsSnapshot => ({ date, data });

describe('buildMetricsSeries', () => {
  it('returns no series when there are no snapshots', () => {
    expect(buildMetricsSeries([])).toEqual([]);
  });

  it('builds one series per state, one point per snapshot', () => {
    const series = buildMetricsSeries([
      snapshot('2026-01-01', [
        { state: 'active', total: 10 },
        { state: 'inactive', total: 3 },
      ]),
      snapshot('2026-02-01', [
        { state: 'active', total: 12 },
        { state: 'inactive', total: 4 },
      ]),
    ]);

    expect(series).toEqual([
      { key: 'active', data: [10, 12] },
      { key: 'inactive', data: [3, 4] },
    ]);
  });

  it('keys a breakdown by type when it has no state', () => {
    const series = buildMetricsSeries([
      snapshot('2026-01-01', [
        { type: 'stripe', total: 5.5 },
        { type: 'card', total: 2 },
      ]),
    ]);

    expect(series).toEqual([
      { key: 'stripe', data: [5.5] },
      { key: 'card', data: [2] },
    ]);
  });

  it('builds a single "value" series from single-value snapshots', () => {
    const series = buildMetricsSeries([
      snapshot('2026-01-01', { value: 100 }),
      snapshot('2026-02-01', { value: 150 }),
    ]);

    expect(series).toEqual([{ key: 'value', data: [100, 150] }]);
  });

  it('skips breakdown entries with neither a state nor a type', () => {
    const series = buildMetricsSeries([
      snapshot('2026-01-01', [
        { state: 'active', total: 10 },
        { total: 99 },
        { state: null, type: null, total: 98 },
      ]),
    ]);

    expect(series).toEqual([{ key: 'active', data: [10] }]);
  });

  it('keeps series in the order their states are first seen', () => {
    const series = buildMetricsSeries([
      snapshot('2026-01-01', [{ state: 'inactive', total: 3 }]),
      snapshot('2026-02-01', [
        { state: 'active', total: 1 },
        { state: 'inactive', total: 3 },
      ]),
    ]);

    expect(series.map((s) => s.key)).toEqual(['inactive', 'active']);
  });

  it('pads a state that first appears in a later snapshot with leading nulls', () => {
    // 'active' only shows up from the third snapshot on. Each point must stay
    // on its own date rather than shifting left onto the first dates.
    const series = buildMetricsSeries([
      snapshot('2026-01-01', [{ state: 'inactive', total: 3 }]),
      snapshot('2026-02-01', [{ state: 'inactive', total: 4 }]),
      snapshot('2026-03-01', [
        { state: 'inactive', total: 4 },
        { state: 'active', total: 7 },
      ]),
      snapshot('2026-04-01', [
        { state: 'inactive', total: 5 },
        { state: 'active', total: 9 },
      ]),
    ]);

    expect(series).toEqual([
      { key: 'inactive', data: [3, 4, 4, 5] },
      { key: 'active', data: [null, null, 7, 9] },
    ]);
  });

  it('fills null where a state disappears from later snapshots', () => {
    const series = buildMetricsSeries([
      snapshot('2026-01-01', [
        { state: 'active', total: 10 },
        { state: 'new', total: 2 },
      ]),
      snapshot('2026-02-01', [{ state: 'active', total: 11 }]),
      snapshot('2026-03-01', [{ state: 'active', total: 12 }]),
    ]);

    expect(series).toEqual([
      { key: 'active', data: [10, 11, 12] },
      { key: 'new', data: [2, null, null] },
    ]);
  });

  it('fills null where a state is missing from a snapshot in the middle', () => {
    const series = buildMetricsSeries([
      snapshot('2026-01-01', [
        { state: 'active', total: 10 },
        { state: 'new', total: 2 },
      ]),
      snapshot('2026-02-01', [{ state: 'active', total: 11 }]),
      snapshot('2026-03-01', [
        { state: 'active', total: 12 },
        { state: 'new', total: 1 },
      ]),
    ]);

    expect(series).toEqual([
      { key: 'active', data: [10, 11, 12] },
      { key: 'new', data: [2, null, 1] },
    ]);
  });

  it('gives every series one point per snapshot when the shapes are mixed', () => {
    const series = buildMetricsSeries([
      snapshot('2026-01-01', { value: 100 }),
      snapshot('2026-02-01', [{ state: 'active', total: 7 }]),
    ]);

    expect(series).toEqual([
      { key: 'value', data: [100, null] },
      { key: 'active', data: [null, 7] },
    ]);
  });
});

describe('formatCount', () => {
  it('rounds a number to a whole count', () => {
    expect(formatCount(12)).toBe('12');
    expect(formatCount(12.6)).toBe('13');
  });

  it('renders a missing point as an empty string instead of throwing', () => {
    // ApexCharts' shared tooltip calls the y formatter for every series at
    // the hovered date, including a series with a null (absent) point there.
    expect(formatCount(null)).toBe('');
    expect(formatCount(undefined)).toBe('');
  });
});
