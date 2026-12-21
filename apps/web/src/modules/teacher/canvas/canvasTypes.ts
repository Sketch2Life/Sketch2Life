/** Free-form canvas slides (FEAT-120). Mirrors CanvasBlockV1 in the backend contract. No konva import here. */
import type { SlideBlock } from "../../../shared/slides/slideBlocks";

export const STAGE_W = 1280;
export const STAGE_H = 720;
export const MAX_ELEMENTS = 60;
/** One sentence for every place that refuses a 61st element. */
export const CANVAS_FULL_NOTICE = `Slide đã đủ ${MAX_ELEMENTS} phần tử. Hãy xóa bớt trước khi thêm.`;
/** Editor-only (never serialised): a paste is refused outside a free slide. */
export const PASTE_NEEDS_FREE_NOTICE = "Hãy chọn một slide tự do để dán.";
/** Editor-only (never serialised): a lock lives in this editing session only; the server has no such field. */
export const LOCK_HINT = "Khóa trong lần chỉnh sửa này";

export type CanvasFont = "SANS" | "ROUNDED" | "SERIF";
export type CanvasAlign = "left" | "center" | "right";
export type CanvasShapeKind = "RECT" | "ELLIPSE" | "TRIANGLE" | "STAR" | "LINE" | "ARROW";
export type CanvasWidgetBlock = Extract<SlideBlock, { type: "DRAW_STEPS" | "QUESTIONS" | "VOCAB" | "CLIP" | "PHOTO" }>;

export interface CanvasBase { id: string; x: number; y: number; w: number; h: number; rotation: number }
export interface CanvasText extends CanvasBase {
  type: "TEXT"; text: string; font: CanvasFont; font_size: number; bold: boolean; italic: boolean; align: CanvasAlign; color: string;
}
export interface CanvasShape extends CanvasBase {
  type: "SHAPE"; shape: CanvasShapeKind; fill: string; stroke: string; stroke_width: number; radius: number;
}
export interface CanvasImage extends CanvasBase { type: "IMAGE"; asset_ref?: string; photo_id?: string; alt_text: string }
export interface CanvasVideo extends CanvasBase { type: "VIDEO"; url: string }
export interface CanvasWidget extends CanvasBase { type: "WIDGET"; block: CanvasWidgetBlock }
export type CanvasElement = CanvasText | CanvasShape | CanvasImage | CanvasVideo | CanvasWidget;
export interface CanvasBlock { type: "CANVAS"; background: string; elements: CanvasElement[] }

const ELEMENT_TYPES = new Set(["TEXT", "SHAPE", "IMAGE", "VIDEO", "WIDGET"]);
const WIDGET_TYPES = new Set(["DRAW_STEPS", "QUESTIONS", "VOCAB", "CLIP", "PHOTO"]);

const rec = (value: unknown): value is Record<string, unknown> => Boolean(value && typeof value === "object" && !Array.isArray(value));
const finite = (value: unknown): value is number => typeof value === "number" && Number.isFinite(value);

export function isCanvasBlock(block: SlideBlock): block is CanvasBlock {
  return block.type === "CANVAS";
}

export function canvasOf(slide: { blocks?: SlideBlock[] }): CanvasBlock | null {
  return slide.blocks?.find(isCanvasBlock) ?? null;
}

const FONTS = new Set(["SANS", "ROUNDED", "SERIF"]);
const ALIGNS = new Set(["left", "center", "right"]);
const SHAPES = new Set(["RECT", "ELLIPSE", "TRIANGLE", "STAR", "LINE", "ARROW"]);
const hex = (value: unknown): value is string => typeof value === "string" && /^#[0-9A-Fa-f]{6}$/.test(value);
const hexOrNone = (value: unknown): value is string => value === "none" || hex(value);

export function isWidgetBlock(block: unknown): block is CanvasWidgetBlock {
  if (!rec(block)) return false;
  switch (block.type) {
    case "VOCAB": case "QUESTIONS": return Array.isArray(block.items);
    case "DRAW_STEPS": return Array.isArray(block.steps);
    case "PHOTO": return typeof block.photo_id === "string";
    case "CLIP": return typeof block.video_id === "string";
    default: return false;
  }
}

/** Structural check: known type, string id, finite geometry and rotation, the fields a renderer reads. Field limits are enforced by the server. */
export function isCanvasElement(value: unknown): value is CanvasElement {
  if (!rec(value) || typeof value.type !== "string" || !ELEMENT_TYPES.has(value.type)) return false;
  if (typeof value.id !== "string" || !value.id) return false;
  if (!finite(value.x) || !finite(value.y) || !finite(value.w) || !finite(value.h) || !finite(value.rotation)) return false;
  switch (value.type) {
    case "TEXT":
      return typeof value.text === "string" && FONTS.has(value.font as string) && ALIGNS.has(value.align as string)
        && finite(value.font_size) && typeof value.bold === "boolean" && typeof value.italic === "boolean" && hex(value.color);
    case "SHAPE":
      return SHAPES.has(value.shape as string) && hexOrNone(value.fill) && hexOrNone(value.stroke)
        && finite(value.stroke_width) && finite(value.radius);
    case "IMAGE":
      return (typeof value.asset_ref === "string") !== (typeof value.photo_id === "string")
        && (value.alt_text === undefined || typeof value.alt_text === "string");
    case "VIDEO":
      return typeof value.url === "string";
    default:
      return isWidgetBlock(value.block);
  }
}
