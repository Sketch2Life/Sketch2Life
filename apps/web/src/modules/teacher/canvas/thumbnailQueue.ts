/**
 * One slide snapshot at a time, when the browser is idle (requestIdleCallback, else setTimeout), active slide first.
 * A task is cancelled by the function enqueue returns; a running task is never interrupted (its owner ignores the result).
 */
export interface ThumbnailTask {
  run: () => Promise<void> | void;
  /** The slide on screen in the editor: goes before every waiting task. */
  priority?: boolean;
}

interface Entry { task: ThumbnailTask }

const IDLE_TIMEOUT_MS = 500;
const FALLBACK_DELAY_MS = 16;

let pending: Entry[] = [];
let running = false;
let scheduled = false;
/** Bumped by the test reset so a task scheduled before it never runs after it. */
let generation = 0;

type IdleWindow = { requestIdleCallback?: (cb: () => void, options?: { timeout: number }) => number };

function schedule(): void {
  if (running || scheduled || pending.length === 0) return;
  scheduled = true;
  const mine = generation;
  const go = () => {
    if (mine !== generation) return;
    scheduled = false;
    void next();
  };
  const idle = (globalThis as IdleWindow).requestIdleCallback;
  if (typeof idle === "function") idle(go, { timeout: IDLE_TIMEOUT_MS });
  else setTimeout(go, FALLBACK_DELAY_MS);
}

async function next(): Promise<void> {
  const entry = pending.shift();
  if (!entry) return;
  const mine = generation;
  running = true;
  try {
    await entry.task.run();
  } catch {
    // A failed snapshot leaves the placeholder; the next task still runs.
  } finally {
    if (mine === generation) {
      running = false;
      schedule();
    }
  }
}

export const thumbnailQueue = {
  enqueue(task: ThumbnailTask): () => void {
    const entry: Entry = { task };
    if (task.priority) pending.unshift(entry);
    else pending.push(entry);
    schedule();
    return () => {
      const at = pending.indexOf(entry);
      if (at >= 0) pending.splice(at, 1);
    };
  },
  /** Tasks waiting (not counting the one running). */
  size(): number { return pending.length; },
};

/** Test hook: forget every waiting task. */
export function resetThumbnailQueueForTests(): void {
  generation += 1;
  pending = [];
  running = false;
  scheduled = false;
}
