// Runs the task for each item one after another rather than all at once.
// On SQLite, MemberMatters' default database, two requests writing at the
// same moment fail with "database is locked" instead of waiting their turn.
// Carries on past a failure, and resolves to how many failed.
export async function inSequence<T>(
  items: T[],
  task: (item: T) => Promise<unknown>
): Promise<number> {
  let failed = 0;
  for (const item of items) {
    try {
      await task(item);
    } catch {
      failed += 1;
    }
  }
  return failed;
}
