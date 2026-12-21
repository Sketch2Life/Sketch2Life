import { useCallback, useRef } from "react";
import type { KeyboardEvent } from "react";

export type ReorderTo = "FORWARD" | "BACKWARD" | "FRONT" | "BACK";

export interface CanvasKeyHandlers {
  onDelete: () => void;
  onNudge: (dx: number, dy: number) => void;
  onDuplicate: () => void;
  /** Escape. Returns true when it cleared something (a selection, a menu): the key is then consumed (default prevented),
   * so outer Escapes (closing the full-screen editor) wait for the next press. */
  onDeselect: () => boolean | void;
  /** Ctrl+] / Ctrl+[ one step; with Alt, to the front / back. */
  onReorder?: (to: ReorderTo) => void;
  onSelectAll?: () => void;
  onCopy?: () => void;
  onCut?: () => void;
  onPaste?: () => void;
  /** False while the editor is read-only. */
  enabled?: boolean;
}

function isTyping(target: EventTarget | null): boolean {
  const el = target as HTMLElement | null;
  if (!el || !el.tagName) return false;
  const tag = el.tagName.toUpperCase();
  return tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || el.isContentEditable === true;
}

const ARROWS: Record<string, [number, number]> = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };

/** Returns a keydown handler for the stage container. Ignores keys while the user types in a field. */
export function useCanvasKeys(handlers: CanvasKeyHandlers): (event: KeyboardEvent) => void {
  const ref = useRef(handlers);
  ref.current = handlers;
  return useCallback((event: KeyboardEvent) => {
    const h = ref.current;
    if (h.enabled === false || isTyping(event.target)) return;
    const mod = event.ctrlKey || event.metaKey;
    const key = event.key;
    const run = (fn?: () => void) => {
      if (!fn) return false;
      event.preventDefault();
      fn();
      return true;
    };
    if (key === "Delete" || key === "Backspace") { run(h.onDelete); return; }
    if (key === "Escape") { if (h.onDeselect() === true) event.preventDefault(); return; }
    if (ARROWS[key] && !mod && !event.altKey) {
      const step = event.shiftKey ? 10 : 1;
      event.preventDefault();
      h.onNudge(ARROWS[key][0] * step, ARROWS[key][1] * step);
      return;
    }
    if (!mod) return;
    const lower = key.length === 1 ? key.toLowerCase() : key;
    if (lower === "d") { run(h.onDuplicate); return; }
    if (lower === "a" && !event.altKey) { run(h.onSelectAll); return; }
    if (lower === "c" && !event.altKey) { run(h.onCopy); return; }
    if (lower === "x" && !event.altKey) { run(h.onCut); return; }
    if (lower === "v" && !event.altKey) { run(h.onPaste); return; }
    const reorder = h.onReorder;
    if (key === "]" && reorder) { run(() => reorder(event.altKey ? "FRONT" : "FORWARD")); return; }
    if (key === "[" && reorder) run(() => reorder(event.altKey ? "BACK" : "BACKWARD"));
  }, []);
}
