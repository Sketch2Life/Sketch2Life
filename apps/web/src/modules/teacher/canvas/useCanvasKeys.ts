import { useCallback, useRef } from "react";
import type { KeyboardEvent } from "react";
import { shortcutId } from "./shortcutMap";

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
  onEdit?: () => void;
  onToggleLock?: () => void;
  onCopyStyle?: () => void;
  onPasteStyle?: () => void;
  /** False while the editor is read-only. */
  enabled?: boolean;
}

export function isTyping(target: EventTarget | null): boolean {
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
    if (h.enabled === false || event.defaultPrevented || event.nativeEvent?.isComposing || isTyping(event.target)) return;
    const action = shortcutId(event);
    const run = (fn?: () => void) => {
      if (!fn) return;
      event.preventDefault();
      fn();
    };
    switch (action) {
      case "delete": run(h.onDelete); break;
      case "escape": if (h.onDeselect() === true) event.preventDefault(); break;
      case "nudge":
      case "nudgeFar": {
        const [x, y] = ARROWS[event.key];
        const step = action === "nudgeFar" ? 10 : 1;
        run(() => h.onNudge(x * step, y * step));
        break;
      }
      case "edit": if (event.target === event.currentTarget) run(h.onEdit); break;
      case "copyStyle": run(h.onCopyStyle); break;
      case "pasteStyle": run(h.onPasteStyle); break;
      case "lock": run(h.onToggleLock); break;
      case "duplicate": run(h.onDuplicate); break;
      case "selectAll": run(h.onSelectAll); break;
      case "copy": run(h.onCopy); break;
      case "cut": run(h.onCut); break;
      case "paste": run(h.onPaste); break;
      case "front":
      case "back":
      case "forward":
      case "backward":
        if (h.onReorder) run(() => h.onReorder?.(action.toUpperCase() as ReorderTo));
        break;
    }
  }, []);
}
