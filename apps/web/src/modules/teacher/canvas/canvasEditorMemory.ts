/**
 * Editor-only memory for canvas slides (FEAT-120 Task 20). Never serialised, never sent to the server, lost on reload.
 * No konva here: the slides page imports it to refuse a paste into a block slide without loading the editor.
 */
import { STAGE_H, STAGE_W, type CanvasElement } from "./canvasTypes";

const PASTE_STEP = 16;

/** `base` is the first step (0 after a cut, 1 after a copy); `target` is the slide the last paste went to. */
interface ClipboardState { elements: CanvasElement[]; base: number; pastes: number; target: string | undefined; right: number; bottom: number }

let clipboard: ClipboardState | null = null;
const locks = new Map<string, Set<string>>();

/**
 * Keeps deep copies; shared by every slide of the page. A cut pastes in place first, a copy 16 further each time.
 * `source` is the slide copied from: repeated pastes there keep stepping.
 */
export function copyToClipboard(elements: CanvasElement[], options: { cut?: boolean; source?: string } = {}): void {
  if (elements.length === 0) return;
  const base = options.cut ? 0 : 1;
  clipboard = {
    elements: structuredClone(elements), base, pastes: base, target: options.source,
    right: Math.max(...elements.map((el) => el.x + el.w)), bottom: Math.max(...elements.map((el) => el.y + el.h)),
  };
}

/** The step for the next paste into `target`: back to the first step on another slide, or when the copies would leave the stage. */
function stepFor(state: ClipboardState, target: string | undefined): number {
  const n = state.target === target ? state.pastes : state.base;
  const offset = n * PASTE_STEP;
  return n > state.base && (state.right + offset > STAGE_W || state.bottom + offset > STAGE_H) ? state.base : n;
}

export function hasClipboard(): boolean {
  return clipboard !== null && clipboard.elements.length > 0;
}

/** A fresh deep copy and the offset for the next paste into `target`. Call notePasted once the paste is in. */
export function readClipboard(target?: string): { elements: CanvasElement[]; offset: number } | null {
  if (!clipboard) return null;
  return { elements: structuredClone(clipboard.elements), offset: stepFor(clipboard, target) * PASTE_STEP };
}

export function notePasted(target?: string): void {
  if (!clipboard) return;
  clipboard.pastes = stepFor(clipboard, target) + 1;
  clipboard.target = target;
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
