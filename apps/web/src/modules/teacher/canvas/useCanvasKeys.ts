import { useCallback, useRef } from "react";
import type { KeyboardEvent } from "react";

export interface CanvasKeyHandlers {
  onDelete: () => void;
  onNudge: (dx: number, dy: number) => void;
  onDuplicate: () => void;
  onDeselect: () => void;
  onReorder?: (to: "FORWARD" | "BACKWARD") => void;
  /** False while nothing is selected or the editor is read-only. */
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
    if (key === "Delete" || key === "Backspace") { event.preventDefault(); h.onDelete(); return; }
    if (key === "Escape") { h.onDeselect(); return; }
    if (ARROWS[key] && !mod && !event.altKey) {
      const step = event.shiftKey ? 10 : 1;
      event.preventDefault();
      h.onNudge(ARROWS[key][0] * step, ARROWS[key][1] * step);
      return;
    }
    if (mod && (key === "d" || key === "D")) { event.preventDefault(); h.onDuplicate(); return; }
    if (mod && key === "]" && h.onReorder) { event.preventDefault(); h.onReorder("FORWARD"); return; }
    if (mod && key === "[" && h.onReorder) { event.preventDefault(); h.onReorder("BACKWARD"); }
  }, []);
}
