import { useCallback, useState } from "react";

type History<T> = { present: T; past: T[]; future: T[]; mergeKey: string | null; at: number };

const LIMIT = 100;
const MERGE_WINDOW_MS = 1200;

/**
 * A value with undo and redo (FEAT-119).
 * `set` records a step. Typing in one field passes the same `merge` key, so a run of keystrokes is one step.
 * `reset` replaces the value without a step: used when the server sends a new version.
 */
export function useSlideHistory<T>(initial: T) {
  const [state, setState] = useState<History<T>>({ present: initial, past: [], future: [], mergeKey: null, at: 0 });

  const set = useCallback((next: T | ((current: T) => T), options?: { merge?: string }) => {
    setState((current) => {
      const value = typeof next === "function" ? (next as (current: T) => T)(current.present) : next;
      if (Object.is(value, current.present)) return current;
      const now = Date.now();
      const merge = Boolean(options?.merge) && options?.merge === current.mergeKey && now - current.at < MERGE_WINDOW_MS;
      return {
        present: value,
        past: merge ? current.past : [...current.past, current.present].slice(-LIMIT),
        future: [],
        mergeKey: options?.merge ?? null,
        at: now,
      };
    });
  }, []);

  const reset = useCallback((value: T) => setState({ present: value, past: [], future: [], mergeKey: null, at: 0 }), []);

  const undo = useCallback(() => setState((current) => {
    if (current.past.length === 0) return current;
    const previous = current.past[current.past.length - 1];
    return { present: previous, past: current.past.slice(0, -1), future: [current.present, ...current.future], mergeKey: null, at: 0 };
  }), []);

  const redo = useCallback(() => setState((current) => {
    if (current.future.length === 0) return current;
    const [next, ...rest] = current.future;
    return { present: next, past: [...current.past, current.present], future: rest, mergeKey: null, at: 0 };
  }), []);

  return { value: state.present, set, reset, undo, redo, canUndo: state.past.length > 0, canRedo: state.future.length > 0 };
}
