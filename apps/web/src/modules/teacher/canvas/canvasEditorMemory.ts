import type { CanvasElement, CanvasImage, CanvasShape, CanvasText } from "./canvasTypes";
import { clearElementClipboard, readClipboardPayload, readElementClipboard, writeElementClipboard, type ElementClipboardReason } from "./elementClipboard";
export { ELEMENT_CLIPBOARD_TYPE } from "./elementClipboard";

const PASTE_STEP = 20;
let copiedAt = 0;
let cut = false;
const counts = new Map<string, number>();
type ElementStyle = Pick<CanvasText, "type" | "font" | "font_size" | "color" | "bold" | "italic" | "align" | "opacity"
  | "font_family" | "underline" | "strike" | "uppercase" | "letter_spacing" | "line_height" | "effect" | "effect_color">
  | Pick<CanvasShape, "type" | "fill" | "stroke" | "stroke_width" | "radius" | "opacity">
  | Pick<CanvasImage, "type" | "stroke" | "stroke_width" | "radius" | "opacity">;
let elementStyle: ElementStyle | null = null;

/** The look of an element, never its words, picture, crop, flip, place or size. */
export function elementStyleOf(element: CanvasText | CanvasShape | CanvasImage): ElementStyle {
  if (element.type === "TEXT") {
    // Unset options are copied too (as undefined), so pasting also switches them off on the target.
    const { type, font, font_size, color, bold, italic, align, opacity, font_family, underline, strike, uppercase, letter_spacing, line_height, effect, effect_color } = element;
    return { type, font, font_size, color, bold, italic, align, opacity, font_family, underline, strike, uppercase, letter_spacing, line_height, effect, effect_color };
  }
  if (element.type === "IMAGE") {
    const { type, stroke, stroke_width, radius, opacity } = element;
    return { type, stroke, stroke_width, radius, opacity };
  }
  const { type, fill, stroke, stroke_width, radius, opacity } = element;
  return { type, fill, stroke, stroke_width, radius, opacity };
}

export function copyElementStyle(element: CanvasText | CanvasShape | CanvasImage): void {
  elementStyle = elementStyleOf(element);
}

export const readElementStyle = () => elementStyle;
const locks = new Map<string, Set<string>>();

export function copyToClipboard(elements: CanvasElement[], options: { cut?: boolean; source?: string; occurrenceId?: string } = {}): void {
  if (!elements.length) return;
  const time = Math.max(Date.now(), copiedAt + 1);
  writeElementClipboard({
    v: 1, kind: "sketch2life-elements", occurrenceId: options.occurrenceId ?? "", slideId: options.source ?? "",
    copiedAt: time, elements,
  });
  copiedAt = time;
  cut = Boolean(options.cut);
  counts.clear();
}

export function hasClipboard(): boolean {
  const result = readClipboardPayload();
  return result.ok || result.reason !== "EMPTY";
}

export function clipboardRefusal(slideId = "", occurrenceId = ""): ElementClipboardReason | null {
  const result = readElementClipboard({ slideId, occurrenceId });
  return result.ok ? null : result.reason;
}

function syncOffsets(): void {
  const result = readClipboardPayload();
  if (!result.ok || result.payload.copiedAt === copiedAt) return;
  copiedAt = result.payload.copiedAt;
  cut = false;
  counts.clear();
}

export function readClipboard(target = "", occurrenceId = ""): { elements: CanvasElement[]; offset: number } | null {
  const result = readElementClipboard({ slideId: target, occurrenceId });
  if (!result.ok) return null;
  syncOffsets();
  const count = counts.get(JSON.stringify([occurrenceId, target])) ?? 0;
  return { elements: result.elements, offset: result.samePlace ? (count + (cut ? 0 : 1)) * PASTE_STEP : 0 };
}

export function notePasted(target = "", occurrenceId = ""): void {
  syncOffsets();
  const key = JSON.stringify([occurrenceId, target]);
  counts.set(key, (counts.get(key) ?? 0) + 1);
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
  clearElementClipboard();
  copiedAt = 0;
  cut = false;
  counts.clear();
  elementStyle = null;
  locks.clear();
}
