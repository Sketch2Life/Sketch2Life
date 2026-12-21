/**
 * Editor-only memory for canvas slides (FEAT-120 Task 20). Never serialised, never sent to the server, lost on reload.
 * No konva here: the slides page imports it to refuse a paste into a block slide without loading the editor.
 */
import type { CanvasElement } from "./canvasTypes";

const PASTE_STEP = 16;

interface ClipboardState { elements: CanvasElement[]; pastes: number }

let clipboard: ClipboardState | null = null;
const locks = new Map<string, Set<string>>();

/** Keeps deep copies; shared by every slide of the page. A cut pastes in place first, a copy 16 further each time. */
export function copyToClipboard(elements: CanvasElement[], options: { cut?: boolean } = {}): void {
  if (elements.length === 0) return;
  clipboard = { elements: structuredClone(elements), pastes: options.cut ? 0 : 1 };
}

export function hasClipboard(): boolean {
  return clipboard !== null && clipboard.elements.length > 0;
}

/** A fresh deep copy and the offset for the next paste. Call notePasted once the paste is in. */
export function readClipboard(): { elements: CanvasElement[]; offset: number } | null {
  if (!clipboard) return null;
  return { elements: structuredClone(clipboard.elements), offset: clipboard.pastes * PASTE_STEP };
}

export function notePasted(): void {
  if (clipboard) clipboard.pastes += 1;
}

const NONE: ReadonlySet<string> = new Set();

/** Ids locked on one slide in this editing session ("Khóa trong lần chỉnh sửa này"). */
export function lockedIds(slideId: string): ReadonlySet<string> {
  return locks.get(slideId) ?? NONE;
}

export function isLocked(slideId: string, id: string): boolean {
  return locks.get(slideId)?.has(id) ?? false;
}

export function setLocked(slideId: string, ids: readonly string[], locked: boolean): void {
  const next = new Set(locks.get(slideId) ?? []);
  for (const id of ids) {
    if (locked) next.add(id);
    else next.delete(id);
  }
  locks.set(slideId, next);
}

/** For tests. */
export function clearEditorMemory(): void {
  clipboard = null;
  locks.clear();
}
