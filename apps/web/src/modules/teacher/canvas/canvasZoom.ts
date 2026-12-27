/**
 * FEAT-120 Task 25: zoom and pan of the slide workspace, as pure helpers. The stage stays 1280x720 logical; the
 * editor scales it by `pct / 100` and places its top-left corner at `pan` (screen px, relative to the workspace).
 */
import { STAGE_H, STAGE_W } from "./canvasTypes";

export const ZOOM_PRESETS = [10, 25, 50, 75, 100, 125, 150, 200, 300, 400] as const;
export const ZOOM_MIN = 10;
export const ZOOM_MAX = 400;
/** At least this much of the slide (screen px, per axis) always stays inside the workspace. */
export const PAN_KEEP = 64;

export interface Point { x: number; y: number }
export interface Size { w: number; h: number }
export interface Rect { left: number; top: number; width: number; height: number }

const EPS = 0.01;
export const clampZoom = (pct: number) => Math.min(ZOOM_MAX, Math.max(ZOOM_MIN, Number.isFinite(pct) ? pct : 100));

/** The next preset above `pct` (a fitted 56.25% goes to 75%), never above 400. */
export function zoomIn(pct: number): number {
  return ZOOM_PRESETS.find((p) => p > pct + EPS) ?? ZOOM_MAX;
}

/** The preset below `pct` (a fitted 56.25% goes to 50%), never below 10. */
export function zoomOut(pct: number): number {
  return [...ZOOM_PRESETS].reverse().find((p) => p < pct - EPS) ?? ZOOM_MIN;
}

/** The percent that fits the whole slide in a box, `pad` px of workspace kept around it; within 10..400. */
export function fitZoom(boxW: number, boxH: number, pad: number): number {
  const w = Math.max(0, boxW - 2 * pad) / STAGE_W;
  const h = Number.isFinite(boxH) ? Math.max(0, boxH - 2 * pad) / STAGE_H : w;
  return clampZoom(Math.min(w, h) * 100);
}

/** One axis: the slide's start stays within [keep - content, viewport - keep]; centred if that range is empty. */
function clampAxis(at: number, viewport: number, content: number): number {
  const keep = Math.min(PAN_KEEP, content);
  const lo = keep - content;
  const hi = viewport - keep;
  if (lo > hi) return (viewport - content) / 2;
  return Math.min(hi, Math.max(lo, at));
}

/** Keeps at least 64px (or the whole slide, if smaller) of the slide inside the viewport on each axis. */
export function clampPan(pan: Point, viewport: Size, content: Size): Point {
  return { x: clampAxis(pan.x, viewport.w, content.w), y: clampAxis(pan.y, viewport.h, content.h) };
}

/** The pan that centres the slide in the viewport. */
export function centredPan(viewport: Size, content: Size): Point {
  return { x: (viewport.w - content.w) / 2, y: (viewport.h - content.h) / 2 };
}

/**
 * Zooming from `pct` to `next` around `anchor` (viewport px): the slide point under the anchor stays under it.
 * Returns the new pan (not clamped).
 */
export function zoomAt(pct: number, next: number, anchor: Point, pan: Point): Point {
  const k = next / pct;
  return { x: anchor.x - (anchor.x - pan.x) * k, y: anchor.y - (anchor.y - pan.y) * k };
}

/** A screen point in the viewport to stage units. */
export function viewportToStage(point: Point, pan: Point, pct: number): Point {
  const s = pct / 100;
  return { x: (point.x - pan.x) / s, y: (point.y - pan.y) / s };
}

/** Ctrl+wheel and pinch: a smooth factor (a mouse notch of 100 is about 22%), within 10..400. */
export function wheelZoom(pct: number, deltaY: number): number {
  const step = Math.max(-200, Math.min(200, deltaY));
  return clampZoom(pct * Math.exp(-step * 0.0025));
}

const GRID = 256;

/**
 * The part of the scaled slide the Konva canvases cover (px, in slide-box coordinates): what is visible in the
 * viewport plus a margin, snapped to a 256px grid so panning resizes the canvases rarely. At 400% the slide is
 * 5120x2880 px; drawing all of it would need several 15-60 MP canvases. Unknown viewport (no layout): the whole slide.
 */
export function stageWindow(viewport: Size, pan: Point, content: Size, margin = GRID): Rect {
  if (viewport.w <= 0 || viewport.h <= 0) return { left: 0, top: 0, width: content.w, height: content.h };
  const span = (start: number, size: number, total: number) => {
    const a = Math.max(0, Math.floor((-start - margin) / GRID) * GRID);
    const b = Math.min(total, Math.ceil((size - start + margin) / GRID) * GRID);
    return b > a ? [a, b - a] : [0, Math.min(total, 1)];
  };
  const [left, width] = span(pan.x, viewport.w, content.w);
  const [top, height] = span(pan.y, viewport.h, content.h);
  return { left, top, width: Math.round(width), height: Math.round(height) };
}

/** The last view of an editor kind (per lesson and layout), so the next slide opens at the same zoom and pan. */
export interface ZoomView { zoom: number | null; pan: Point | null }
const views = new Map<string, ZoomView>();
export const recallView = (key: string): ZoomView | undefined => views.get(key);
export function rememberView(key: string, view: ZoomView): void {
  // At "fit" the pan goes back to the centre on the next slide.
  views.set(key, view.zoom === null ? { zoom: null, pan: null } : view);
}
export const forgetViews = () => views.clear();
