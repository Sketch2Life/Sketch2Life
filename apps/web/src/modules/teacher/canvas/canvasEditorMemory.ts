/**
 * Editor-only memory for canvas slides (FEAT-120 Task 20). Never serialised, never sent to the server, lost on reload.
 * No konva here: the slides page imports it to refuse a paste into a block slide without loading the editor.
 */
import { STAGE_H, STAGE_W, type CanvasElement } from "./canvasTypes";

const PASTE_STEP = 16;
/** Each time the offsets wrap back, the run shifts by this much, so a wrapped copy never sits exactly on an earlier one. */
const WRAP_PHASE = 4;
const PHASES = 4;

/** `base` is the first step (0 after a cut, 1 after a copy); `counts` holds how many pastes each slide has had. */
interface ClipboardState { elements: CanvasElement[]; base: number; counts: Map<string, number>; right: number; bottom: number }

let clipboard: ClipboardState | null = null;
const locks = new Map<string, Set<string>>();

/** Keeps deep copies; shared by every slide of the page. A cut pastes in place first, a copy 16 further each time. */
export function copyToClipboard(elements: CanvasElement[], options: { cut?: boolean; source?: string } = {}): void {
  if (elements.length === 0) return;
  clipboard = {
    elements: structuredClone(elements), base: options.cut ? 0 : 1, counts: new Map(),
    right: Math.max(...elements.map((el) => el.x + el.w)), bottom: Math.max(...elements.map((el) => el.y + el.h)),
  };
}

const slideOf = (target: string | undefined) => target ?? "";

/**
 * Offset of the n-th paste (n counted per slide, from `base`). Steps of 16 while the copies stay on the 1280×720
 * stage; then back to the first step, shifted 4 per wrap, so no paste lands exactly on an earlier one.
 */
function offsetFor(state: ClipboardState, n: number): number {
  const first = state.base * PASTE_STEP;
  const room = Math.min(STAGE_W - state.right, STAGE_H - state.bottom) - (PHASES - 1) * WRAP_PHASE - first;
  const steps = room >= 0 ? Math.floor(room / PASTE_STEP) + 1 : 1;
  const i = n - state.base;
  return first + (i % steps) * PASTE_STEP + (Math.floor(i / steps) % PHASES) * WRAP_PHASE;
}

export function hasClipboard(): boolean {
  return clipboard !== null && clipboard.elements.length > 0;
}

/** A fresh deep copy and the offset for the next paste into `target` (a slide id). Call notePasted once the paste is in. */
export function readClipboard(target?: string): { elements: CanvasElement[]; offset: number } | null {
  if (!clipboard) return null;
  const n = clipboard.counts.get(slideOf(target)) ?? clipboard.base;
  return { elements: structuredClone(clipboard.elements), offset: offsetFor(clipboard, n) };
}

export function notePasted(target?: string): void {
  if (!clipboard) return;
  const key = slideOf(target);
  clipboard.counts.set(key, (clipboard.counts.get(key) ?? clipboard.base) + 1);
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
