import { useEffect, useRef, useState } from 'react';
import type { ParentApplicationModule } from '../../application/ports/ParentApplicationModule';
import { readRunContents, runContentKey, type RunContent } from '../../application/parentRunContent';
import { requireLiveStoryRun } from '../../application/storyRunResult';
import type { ParentStoryRunSummary } from '../../domain/types';

type Store = { owner: string | null; entries: Record<string, RunContent | null> };

/**
 * The content of the sessions shown in the history, by run id. A missing id is still being read, null could not be
 * read. Held in memory for one signed-in account only.
 */
export function useRunContents(
  application: ParentApplicationModule,
  runs: ParentStoryRunSummary[],
  visible: boolean,
  owner: string | null,
): { contents: Record<string, RunContent | null>; retry: () => void } {
  const [store, setStore] = useState<Store>({ owner, entries: {} });
  const [attempt, setAttempt] = useState(0);
  const asking = useRef(new Set<string>());
  const entries = store.owner === owner ? store.entries : {};

  useEffect(() => {
    setStore((current) => current.owner === owner ? current : { owner, entries: {} });
  }, [owner]);

  // A session that is being deleted leaves memory at once.
  useEffect(() => {
    const gone = runs.filter((run) => run.deleting).map((run) => `${run.run_id}:`);
    if (!gone.length) return;
    setStore((current) => ({
      owner: current.owner,
      entries: Object.fromEntries(Object.entries(current.entries).filter(([key]) => !gone.some((prefix) => key.startsWith(prefix)))),
    }));
  }, [runs]);

  useEffect(() => {
    if (!visible || !owner) return;
    const wanted = runs.filter((run) => !run.deleting && !entries[runContentKey(run)]
      && !asking.current.has(`${owner}:${runContentKey(run)}`));
    wanted.forEach((run) => asking.current.add(`${owner}:${runContentKey(run)}`));
    void readRunContents(
      wanted,
      async (runId) => requireLiveStoryRun(await application.learning.getRunV1(runId)).story_run,
      (key, content) => {
        asking.current.delete(`${owner}:${key}`);
        // An answer for an account that has signed out is dropped.
        setStore((current) => current.owner === owner ? { owner, entries: { ...current.entries, [key]: content } } : current);
      },
    );
    // `entries` is read, not watched: a failed read must not be asked again until the list or the attempt changes.
  }, [runs, visible, owner, attempt]);

  const contents: Record<string, RunContent | null> = {};
  for (const run of runs) {
    const key = runContentKey(run);
    if (!run.deleting && key in entries) contents[run.run_id] = entries[key] ?? null;
  }
  return {
    contents,
    retry: () => {
      setStore((current) => ({
        owner: current.owner,
        entries: Object.fromEntries(Object.entries(current.entries).filter(([, content]) => content !== null)),
      }));
      setAttempt((value) => value + 1);
    },
  };
}
