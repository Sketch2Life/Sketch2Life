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
  at ? { x: pos(at.x), y: pos(at.y) } : { x: pos(Math.round((STAGE_W - w) / 2)), y: pos(Math.round((STAGE_H - h) / 2)) };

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

export function newShape(shape: CanvasShape["shape"]): CanvasShape {
  const linear = shape === "LINE" || shape === "ARROW";
  const w = linear ? 320 : 240;
  const h = linear ? MIN_SIZE : 160;
  return {
    id: newId(), type: "SHAPE", shape, ...centred(w, h), w, h, rotation: 0,
    fill: linear ? "none" : "#CCCCCC", stroke: linear ? "#1F2937" : "none", stroke_width: linear ? 6 : 0, radius: 0,
  };
}

export function newImage(source: { asset_ref: string } | { photo_id: string }, alt: string, aspect: number): CanvasImage {
  const ratio = Number.isFinite(aspect) && aspect > 0 ? aspect : 1;
  let w = 480;
  let h = w / ratio;
  if (h > 480) { h = 480; w = h * ratio; }
  w = Math.max(MIN_SIZE, Math.round(w));
  h = Math.max(MIN_SIZE, Math.round(h));
  const base = { id: newId(), type: "IMAGE" as const, ...centred(w, h), w, h, rotation: 0, alt_text: alt ?? "" };
  return "asset_ref" in source ? { ...base, asset_ref: source.asset_ref } : { ...base, photo_id: source.photo_id };
}

export function newVideo(url: string): CanvasVideo {
  const w = 640, h = 360;
  return { id: newId(), type: "VIDEO", ...centred(w, h), w, h, rotation: 0, url };
}

export function newWidget(block: CanvasWidget["block"]): CanvasWidget {
  const w = 560, h = 400;
  return { id: newId(), type: "WIDGET", ...centred(w, h), w, h, rotation: 0, block };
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

export function fitStage(container: { w: number; h: number }): { scale: number; offsetX: number; offsetY: number } {
  const size = (v: number) => (typeof v === "number" && Number.isFinite(v) && v > 0 ? v : 0);
  const w = size(container?.w);
  const h = size(container?.h);
  const scale = Math.max(Math.min(w / STAGE_W, h / STAGE_H), 0.01);
  return { scale, offsetX: (w - STAGE_W * scale) / 2, offsetY: (h - STAGE_H * scale) / 2 };
}
