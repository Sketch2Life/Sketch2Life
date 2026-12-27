/** Pure geometry and edit operations for free-form canvas slides (FEAT-120). No React, no konva. */
import { TEXT_PRESETS, type TextPreset } from "./canvasFonts";
import {
  MAX_ELEMENTS, STAGE_H, STAGE_W,
  type CanvasBlock, type CanvasElement, type CanvasImage, type CanvasShape, type CanvasText, type CanvasVideo, type CanvasWidget,
} from "./canvasTypes";

export interface Box { x: number; y: number; w: number; h: number }
export interface RotatedBox extends Box { rotation: number }

const MIN_SIZE = 8;
const SIZE_MAX = 2560;
const POS_MIN = -STAGE_W;
const POS_MAX = STAGE_W * 2;
const DUPLICATE_OFFSET = 24;

export function newId(): string {
  const c = (globalThis as { crypto?: Crypto }).crypto;
  if (c?.randomUUID) return c.randomUUID();
  const part = () => Math.random().toString(36).slice(2, 10).padEnd(8, "0");
  return `${part()}-${part()}-${Date.now().toString(36)}`.slice(0, 36);
}

/** NaN falls back; +/-Infinity are kept so `between` maps them to the bounds. */
const num = (value: number, fallback: number) => (typeof value === "number" && !Number.isNaN(value) ? value : fallback);
const between = (value: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, value));
const pos = (value: number) => between(num(value, 0), POS_MIN, POS_MAX);

const centred = (w: number, h: number, at?: { x: number; y: number }) =>
  at ? { x: pos(at.x - w / 2), y: pos(at.y - h / 2) } : { x: pos(Math.round((STAGE_W - w) / 2)), y: pos(Math.round((STAGE_H - h) / 2)) };

const TEXT_BOX: Record<TextPreset, { w: number; h: number }> = {
  heading: { w: 800, h: 96 },
  subheading: { w: 640, h: 64 },
  body: { w: 560, h: 48 },
};

export function newText(at?: { x: number; y: number }, preset: TextPreset = "body"): CanvasText {
  const { w, h } = TEXT_BOX[preset];
  const { font_size, bold } = TEXT_PRESETS[preset];
  return {
    id: newId(), type: "TEXT", ...centred(w, h, at), w, h, rotation: 0,
    text: "Gõ nội dung", font: "SANS", font_size, bold, italic: false, align: "left", color: "#1F2937",
  };
}

export function newShape(shape: CanvasShape["shape"], at?: { x: number; y: number }): CanvasShape {
  const linear = shape === "LINE" || shape === "ARROW";
  const w = linear ? 320 : 240;
  const h = linear ? MIN_SIZE : 160;
  return {
    id: newId(), type: "SHAPE", shape, ...centred(w, h, at), w, h, rotation: 0,
    fill: linear ? "none" : "#CCCCCC", stroke: linear ? "#1F2937" : "none", stroke_width: linear ? 6 : 0, radius: 0,
  };
}

export function newImage(source: { asset_ref: string } | { photo_id: string }, alt: string, aspect: number, at?: { x: number; y: number }): CanvasImage {
  const ratio = Number.isFinite(aspect) && aspect > 0 ? aspect : 1;
  let w = 480;
  let h = w / ratio;
  if (h > 480) { h = 480; w = h * ratio; }
  w = Math.max(MIN_SIZE, Math.round(w));
  h = Math.max(MIN_SIZE, Math.round(h));
  const base = { id: newId(), type: "IMAGE" as const, ...centred(w, h, at), w, h, rotation: 0, alt_text: alt ?? "" };
  return "asset_ref" in source ? { ...base, asset_ref: source.asset_ref } : { ...base, photo_id: source.photo_id };
}

export function newVideo(url: string, at?: { x: number; y: number }): CanvasVideo {
  const w = 640, h = 360;
  return { id: newId(), type: "VIDEO", ...centred(w, h, at), w, h, rotation: 0, url };
}

export function newWidget(block: CanvasWidget["block"], at?: { x: number; y: number }): CanvasWidget {
  const w = 560, h = 400;
  return { id: newId(), type: "WIDGET", ...centred(w, h, at), w, h, rotation: 0, block };
}

export function addElement(canvas: CanvasBlock, element: CanvasElement): CanvasBlock {
  if (canvas.elements.length >= MAX_ELEMENTS) throw new Error("CANVAS_FULL");
  return { ...canvas, elements: [...canvas.elements, element] };
}

function sanitize(el: CanvasElement): CanvasElement {
  const box = clampBox(el);
  const out = { ...el, ...box } as CanvasElement;
  if (out.type === "TEXT") out.font_size = Math.round(between(num(out.font_size, 48), 8, 200));
  if (out.type === "SHAPE") {
    out.stroke_width = between(num(out.stroke_width, 0), 0, 24);
    out.radius = between(num(out.radius, 0), 0, 200);
  }
  return out;
}

export function updateElement(canvas: CanvasBlock, id: string, patch: Partial<CanvasElement>): CanvasBlock {
  return {
    ...canvas,
    elements: canvas.elements.map((el) => (el.id === id ? sanitize({ ...el, ...patch, id: el.id, type: el.type } as CanvasElement) : el)),
  };
}

export function removeElement(canvas: CanvasBlock, id: string): CanvasBlock {
  return { ...canvas, elements: canvas.elements.filter((el) => el.id !== id) };
}

export function duplicateElement(canvas: CanvasBlock, id: string): { canvas: CanvasBlock; id: string } {
  const source = canvas.elements.find((el) => el.id === id);
  if (!source) return { canvas, id };
  const copy = {
    ...structuredClone(source),
    id: newId(),
    x: pos(source.x + DUPLICATE_OFFSET),
    y: pos(source.y + DUPLICATE_OFFSET),
  } as CanvasElement;
  return { canvas: addElement(canvas, copy), id: copy.id };
}

export function reorder(canvas: CanvasBlock, id: string, to: "FRONT" | "BACK" | "FORWARD" | "BACKWARD"): CanvasBlock {
  const from = canvas.elements.findIndex((el) => el.id === id);
  if (from < 0) return canvas;
  const last = canvas.elements.length - 1;
  const target = to === "FRONT" ? last : to === "BACK" ? 0 : to === "FORWARD" ? Math.min(last, from + 1) : Math.max(0, from - 1);
  if (target === from) return canvas;
  const elements = [...canvas.elements];
  const [moved] = elements.splice(from, 1);
  elements.splice(target, 0, moved);
  return { ...canvas, elements };
}

/** Below this a drawing widget cannot show its picture and its two step arrows. */
export function minSizeOf(element: CanvasElement): { w: number; h: number } | null {
  return element.type === "WIDGET" && element.block?.type === "DRAW_STEPS" ? { w: 240, h: 200 } : null;
}

/** A resized box, no smaller than its element can be. */
export function atLeast<Box extends { w: number; h: number }>(element: CanvasElement, box: Box): Box {
  const min = minSizeOf(element);
  return min ? { ...box, w: Math.max(min.w, box.w), h: Math.max(min.h, box.h) } : box;
}

export const OVERLAY_NOTICE = "Khung vẽ và video luôn nằm trên cùng";

/**
 * Widgets and videos are HTML above the drawn slide, whatever the order says: the sentence to show when a restacking
 * would have no visible effect (a widget or video moved, or something raised over one that it lies on); else null.
 */
export function overlayNotice(elements: readonly CanvasElement[], ids: readonly string[], move: ArrangeMove): string | null {
  const floats = (element: CanvasElement) => element.type === "WIDGET" || element.type === "VIDEO";
  const moved = elements.filter((element) => ids.includes(element.id));
  if (moved.some(floats)) return OVERLAY_NOTICE;
  if (move !== "front" && move !== "forward") return null;
  const above = elements.filter((element) => floats(element) && !ids.includes(element.id));
  const lies = (a: CanvasElement, b: CanvasElement) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
  return moved.some((element) => above.some((other) => lies(element, other))) ? OVERLAY_NOTICE : null;
}

export function clampBox(box: RotatedBox): RotatedBox {
  const rotation = ((((Number.isFinite(box.rotation) ? box.rotation : 0) + 180) % 360) + 360) % 360 - 180;
  return {
    x: pos(box.x),
    y: pos(box.y),
    w: between(num(box.w, MIN_SIZE), MIN_SIZE, SIZE_MAX),
    h: between(num(box.h, MIN_SIZE), MIN_SIZE, SIZE_MAX),
    rotation,
  };
}

/** Best offset (target - mine) within the threshold, with the target line that produced it. */
function bestSnap(mine: number[], targets: number[], threshold: number): { delta: number; line: number } | null {
  let best: { delta: number; line: number } | null = null;
  for (const m of mine) {
    for (const t of targets) {
      const delta = t - m;
      if (Math.abs(delta) <= threshold && (!best || Math.abs(delta) < Math.abs(best.delta))) best = { delta, line: t };
    }
  }
  return best;
}

export function snapBox(
  box: Box, others: Box[], threshold = 8,
): { x: number; y: number; guides: { vertical: number[]; horizontal: number[] } } {
  const xs = [STAGE_W / 2, 0, STAGE_W];
  const ys = [STAGE_H / 2, 0, STAGE_H];
  for (const o of others) {
    xs.push(o.x, o.x + o.w / 2, o.x + o.w);
    ys.push(o.y, o.y + o.h / 2, o.y + o.h);
  }
  const sx = bestSnap([box.x, box.x + box.w / 2, box.x + box.w], xs, threshold);
  const sy = bestSnap([box.y, box.y + box.h / 2, box.y + box.h], ys, threshold);
  return {
    x: box.x + (sx?.delta ?? 0),
    y: box.y + (sy?.delta ?? 0),
    guides: { vertical: sx ? [sx.line] : [], horizontal: sy ? [sy.line] : [] },
  };
}

/* ---------- Many elements at once (Task 20). Array order is stacking order: the last element is on top. ---------- */

export type AlignMode = "left" | "centerX" | "right" | "top" | "centerY" | "bottom";
export type ArrangeMove = "forward" | "backward" | "front" | "back";

const pick = (elements: CanvasElement[], ids: readonly string[]) => {
  const wanted = new Set(ids);
  return elements.filter((el) => wanted.has(el.id));
};
const withBox = (el: CanvasElement, x: number, y: number) => (el.x === pos(x) && el.y === pos(y) ? el : ({ ...el, x: pos(x), y: pos(y) } as CanvasElement));

/** Union of the unrotated boxes, or null when no listed id exists. */
export function selectionBounds(elements: CanvasElement[], ids: readonly string[]): Box | null {
  const chosen = pick(elements, ids);
  if (chosen.length === 0) return null;
  const x = Math.min(...chosen.map((el) => el.x));
  const y = Math.min(...chosen.map((el) => el.y));
  const right = Math.max(...chosen.map((el) => el.x + el.w));
  const bottom = Math.max(...chosen.map((el) => el.y + el.h));
  return { x, y, w: right - x, h: bottom - y };
}

/** Lines each element's unrotated box up with the page or with the selection's bounds. */
export function alignElements(elements: CanvasElement[], ids: readonly string[], mode: AlignMode, target: "page" | "selection"): CanvasElement[] {
  const frame = target === "page" ? { x: 0, y: 0, w: STAGE_W, h: STAGE_H } : selectionBounds(elements, ids);
  if (!frame) return elements;
  const wanted = new Set(ids);
  return elements.map((el) => {
    if (!wanted.has(el.id)) return el;
    switch (mode) {
      case "left": return withBox(el, frame.x, el.y);
      case "right": return withBox(el, frame.x + frame.w - el.w, el.y);
      case "centerX": return withBox(el, frame.x + (frame.w - el.w) / 2, el.y);
      case "top": return withBox(el, el.x, frame.y);
      case "bottom": return withBox(el, el.x, frame.y + frame.h - el.h);
      default: return withBox(el, el.x, frame.y + (frame.h - el.h) / 2);
    }
  });
}

/** Equal gaps between three or more elements; the outer two stay. Fewer than three: unchanged. */
export function distributeElements(elements: CanvasElement[], ids: readonly string[], axis: "x" | "y"): CanvasElement[] {
  const chosen = pick(elements, ids);
  if (chosen.length < 3) return elements;
  const start = (el: CanvasElement) => (axis === "x" ? el.x : el.y);
  const size = (el: CanvasElement) => (axis === "x" ? el.w : el.h);
  const sorted = [...chosen].sort((a, b) => start(a) - start(b) || ids.indexOf(a.id) - ids.indexOf(b.id));
  const first = sorted[0];
  const last = sorted[sorted.length - 1];
  const span = start(last) + size(last) - start(first);
  const gap = (span - sorted.reduce((sum, el) => sum + size(el), 0)) / (sorted.length - 1);
  const placed = new Map<string, number>();
  let cursor = start(first);
  for (const el of sorted) { placed.set(el.id, cursor); cursor += size(el) + gap; }
  placed.set(last.id, start(last));
  return elements.map((el) => {
    const at = placed.get(el.id);
    if (at === undefined) return el;
    return axis === "x" ? withBox(el, at, el.y) : withBox(el, el.x, at);
  });
}

/** Stacking moves for a set: one step past the next unselected neighbour, or all the way, keeping relative order. */
export function arrangeElements(elements: CanvasElement[], ids: readonly string[], move: ArrangeMove): CanvasElement[] {
  const wanted = new Set(ids);
  let out: CanvasElement[];
  if (move === "front" || move === "back") {
    const chosen = elements.filter((el) => wanted.has(el.id));
    const rest = elements.filter((el) => !wanted.has(el.id));
    out = move === "front" ? [...rest, ...chosen] : [...chosen, ...rest];
  } else {
    out = [...elements];
    if (move === "forward") {
      for (let i = out.length - 2; i >= 0; i--) {
        if (wanted.has(out[i].id) && !wanted.has(out[i + 1].id)) [out[i], out[i + 1]] = [out[i + 1], out[i]];
      }
    } else {
      for (let i = 1; i < out.length; i++) {
        if (wanted.has(out[i].id) && !wanted.has(out[i - 1].id)) [out[i], out[i - 1]] = [out[i - 1], out[i]];
      }
    }
  }
  return out.every((el, i) => el === elements[i]) ? elements : out;
}

/** Deep copies of the listed elements, in stacking order. */
export function copyElements(elements: CanvasElement[], ids: readonly string[]): CanvasElement[] {
  return pick(elements, ids).map((el) => structuredClone(el));
}

/** Adds copies on top with fresh ids, moved by `offset` (clamped). Refuses past 60 elements like addElement. */
export function pasteElements(existing: CanvasElement[], clipboard: CanvasElement[], offset: number): { elements: CanvasElement[]; ids: string[] } {
  if (clipboard.length === 0) return { elements: existing, ids: [] };
  if (existing.length + clipboard.length > MAX_ELEMENTS) throw new Error("CANVAS_FULL");
  const taken = new Set(existing.map((el) => el.id));
  const copies = clipboard.map((el) => {
    let id = newId();
    while (taken.has(id)) id = newId();
    taken.add(id);
    return { ...structuredClone(el), id, x: pos(el.x + offset), y: pos(el.y + offset) } as CanvasElement;
  });
  return { elements: [...existing, ...copies], ids: copies.map((el) => el.id) };
}

export function removeElements(elements: CanvasElement[], ids: readonly string[]): CanvasElement[] {
  const wanted = new Set(ids);
  return elements.filter((el) => !wanted.has(el.id));
}

export function moveElementsBy(elements: CanvasElement[], ids: readonly string[], dx: number, dy: number): CanvasElement[] {
  const wanted = new Set(ids);
  return elements.map((el) => (wanted.has(el.id) ? withBox(el, el.x + num(dx, 0), el.y + num(dy, 0)) : el));
}

/** Moves the listed elements together so their bounds sit in the middle of the page. */
export function centerOnPage(elements: CanvasElement[], ids: readonly string[]): CanvasElement[] {
  const frame = selectionBounds(elements, ids);
  if (!frame) return elements;
  return moveElementsBy(elements, ids, (STAGE_W - frame.w) / 2 - frame.x, (STAGE_H - frame.h) / 2 - frame.y);
}

/** Axis-aligned outline of a box turned about its centre. */
function turnedOutline(el: RotatedBox): Box {
  const r = (num(el.rotation, 0) * Math.PI) / 180;
  const cos = Math.abs(Math.cos(r));
  const sin = Math.abs(Math.sin(r));
  const w = el.w * cos + el.h * sin;
  const h = el.w * sin + el.h * cos;
  return { x: el.x + el.w / 2 - w / 2, y: el.y + el.h / 2 - h / 2, w, h };
}

/** Ids whose turned outline touches the marquee (the same test as Konva.Util.haveIntersection on client rects). */
export function elementsInRect(elements: CanvasElement[], area: Box): string[] {
  return elements.filter((el) => {
    const o = turnedOutline(el);
    return !(o.x > area.x + area.w || o.x + o.w < area.x || o.y > area.y + area.h || o.y + o.h < area.y);
  }).map((el) => el.id);
}

/** The selection without ids that no longer exist; the same array when nothing vanished. */
export function pruneSelection(ids: string[], elements: CanvasElement[]): string[] {
  const present = new Set(elements.map((el) => el.id));
  return ids.every((id) => present.has(id)) ? ids : ids.filter((id) => present.has(id));
}

/** Writes several transformed boxes as one edit; a text's font grows with its own scale factor (rounded, 8..200). */
export function transformElements(elements: CanvasElement[], changes: { id: string; box: RotatedBox; scale: number }[]): CanvasElement[] {
  const byId = new Map(changes.map((c) => [c.id, c]));
  return elements.map((el) => {
    const change = byId.get(el.id);
    if (!change) return el;
    const next = { ...el, ...clampBox(change.box) } as CanvasElement;
    if (next.type === "TEXT") next.font_size = Math.round(between(num(next.font_size * Math.abs(num(change.scale, 1)), next.font_size), 8, 200));
    return sanitize(next);
  });
}

/** Elements may only be pasted into a free slide; a block slide never gets a CANVAS block. */
export function canPasteInto(slide: { layout?: string | null; blocks?: { type: string }[] | null }): boolean {
  if (slide.layout != null) return slide.layout === "FREE";
  return Boolean(slide.blocks?.some((block) => block.type === "CANVAS"));
}

export function fitStage(container: { w: number; h: number }): { scale: number; offsetX: number; offsetY: number } {
  const size = (v: number) => (typeof v === "number" && Number.isFinite(v) && v > 0 ? v : 0);
  const w = size(container?.w);
  const h = size(container?.h);
  const scale = Math.max(Math.min(w / STAGE_W, h / STAGE_H), 0.01);
  return { scale, offsetX: (w - STAGE_W * scale) / 2, offsetY: (h - STAGE_H * scale) / 2 };
}
