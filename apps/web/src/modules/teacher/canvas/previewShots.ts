import type { CanvasBlock } from "./canvasTypes";

/*
 * Sharp pictures of slides for the hover preview, drawn only when asked for, two at a time, and kept. `key` names the
 * content (a lesson slide builds new ids every time, so the canvas itself cannot be the key).
 */

const KEPT = 40;
const AT_ONCE = 2;

interface Job { url: Promise<string | null>; wanted: number; started: boolean; cancel(): void }

const cache = new Map<string, Job>();
const waiting: (() => Promise<void>)[] = [];
let running = 0;

function pump() {
  while (running < AT_ONCE && waiting.length) {
    running += 1;
    void waiting.shift()!().finally(() => { running -= 1; pump(); });
  }
}

/** Asks for one picture (null when it cannot be drawn). `release` when nobody looks any more: a waiting one is dropped. */
export function requestShot(key: string, canvas: CanvasBlock, occurrenceId: string, width: number): { url: Promise<string | null>; release(): void } {
  const id = `${occurrenceId}:${width}:${key}`;
  let job = cache.get(id);
  if (!job) {
    let done: (url: string | null) => void = () => {};
    const url = new Promise<string | null>((resolve) => { done = resolve; });
    const task = async () => {
      created.started = true;
      try {
        const { renderSnapshot } = await import("./thumbnailRender");
        const blob = await renderSnapshot(canvas, occurrenceId, width);
        if (!blob) throw new Error("empty");
        done(URL.createObjectURL(blob));
      } catch {
        cache.delete(id);
        done(null);
      }
    };
    const created: Job = {
      url, wanted: 0, started: false,
      cancel() {
        const at = waiting.indexOf(task);
        if (at >= 0) waiting.splice(at, 1);
        cache.delete(id);
        done(null);
      },
    };
    job = created;
    cache.set(id, job);
    waiting.push(task);
    pump();
    for (const [old, entry] of cache) {
      if (cache.size <= KEPT) break;
      if (entry.wanted || old === id || !entry.started) continue;
      cache.delete(old);
      void entry.url.then((gone) => { if (gone) URL.revokeObjectURL(gone); });
    }
  }
  const mine = job;
  mine.wanted += 1;
  let released = false;
  return {
    url: mine.url,
    release() {
      if (released) return;
      released = true;
      mine.wanted -= 1;
      if (!mine.wanted && !mine.started) mine.cancel();
    },
  };
}

export function resetShotsForTests() {
  cache.clear();
  waiting.length = 0;
  running = 0;
}
