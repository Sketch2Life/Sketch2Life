import { useEffect, useRef, useState } from 'react';
import type { ParentApplicationModule } from '../../application/ports/ParentApplicationModule';
import type { RunContent } from '../../application/parentRunContent';
import type { ParentStoryRunSummary } from '../../domain/types';

type Store = { owner: string | null; entries: Record<string, string | null> };

const COVER_LIMIT = 6;

/**
 * FEAT-118: memory-only scene-1 cover stills for recent completed videos on Home.
 * Held strictly in RAM for one signed-in account and cleared on sign-out or deletion.
 */
export function useRunCovers(
  application: ParentApplicationModule,
  runs: ParentStoryRunSummary[],
  contents: Record<string, RunContent | null>,
  visible: boolean,
  owner: string | null,
): Record<string, string> {
  const [store, setStore] = useState<Store>({ owner, entries: {} });
  const asking = useRef(new Set<string>());
  const entries = store.owner === owner ? store.entries : {};

  useEffect(() => {
    setStore((current) => (current.owner === owner ? current : { owner, entries: {} }));
  }, [owner]);

  // Evict covers for runs that are being deleted immediately.
  useEffect(() => {
    const gone = runs.filter((run) => run.deleting).map((run) => `${run.run_id}:`);
    if (!gone.length) return;
    setStore((current) => ({
      owner: current.owner,
      entries: Object.fromEntries(
        Object.entries(current.entries).filter(([key]) => !gone.some((prefix) => key.startsWith(prefix))),
      ),
    }));
  }, [runs]);

  useEffect(() => {
    if (!visible || !owner) return;
    const candidates = runs
      .filter((run) => run.run_state === 'COMPLETED' && !run.deleting)
      .slice(0, COVER_LIMIT)
      .map((run) => ({ run, revisionId: contents[run.run_id]?.storyRevisionId ?? null }))
      .filter((item): item is { run: ParentStoryRunSummary; revisionId: string } => Boolean(item.revisionId))
      .filter((item) => {
        const key = `${item.run.run_id}:${item.revisionId}`;
        return !(key in entries) && !asking.current.has(`${owner}:${key}`);
      });

    if (!candidates.length) return;
    candidates.forEach((item) => asking.current.add(`${owner}:${item.run.run_id}:${item.revisionId}`));

    const queue = [...candidates];
    const worker = async (): Promise<void> => {
      for (let item = queue.shift(); item; item = queue.shift()) {
        const key = `${item.run.run_id}:${item.revisionId}`;
        let cover: string | null = null;
        try {
          const stills = await application.learning.getSceneStillsV1(item.run.run_id, item.revisionId);
          cover = stills[1] ?? Object.values(stills)[0] ?? null;
        } catch {
          // Graceful fallback to curated topic illustration on HomeScreen.
        } finally {
          asking.current.delete(`${owner}:${key}`);
        }
        setStore((current) => (
          current.owner === owner
            ? { owner, entries: { ...current.entries, [key]: cover } }
            : current
        ));
      }
    };

    void Promise.all(Array.from({ length: Math.min(2, queue.length) }, worker));
  }, [application, runs, contents, visible, owner]);

  const covers: Record<string, string> = {};
  for (const run of runs) {
    const revisionId = contents[run.run_id]?.storyRevisionId;
    if (!run.deleting && revisionId) {
      const uri = entries[`${run.run_id}:${revisionId}`];
      if (uri) covers[run.run_id] = uri;
    }
  }
  return covers;
}
