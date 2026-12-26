import { describe, it, expect } from 'vitest';
import { inSequence } from './inSequence';

describe('inSequence', () => {
  it('starts each task only once the previous one has finished', async () => {
    const events: string[] = [];
    const task = async (item: string) => {
      events.push(`start ${item}`);
      await new Promise((resolve) => setTimeout(resolve, 5));
      events.push(`end ${item}`);
    };

    await inSequence(['a', 'b', 'c'], task);

    expect(events).toEqual([
      'start a',
      'end a',
      'start b',
      'end b',
      'start c',
      'end c',
    ]);
  });

  it('carries on past a failure and counts the failures', async () => {
    const done: number[] = [];
    const task = async (n: number) => {
      if (n % 2 === 0) throw new Error(`no ${n}`);
      done.push(n);
    };

    expect(await inSequence([1, 2, 3, 4, 5], task)).toBe(2);
    expect(done).toEqual([1, 3, 5]);
  });

  it('does nothing for no items', async () => {
    expect(await inSequence([], async () => undefined)).toBe(0);
  });
});
