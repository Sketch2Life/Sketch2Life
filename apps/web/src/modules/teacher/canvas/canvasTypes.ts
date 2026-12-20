/** Free-form canvas slides (FEAT-120). Mirrors CanvasBlockV1 in the backend contract. No konva import here. */
import type { SlideBlock } from "../../../shared/slides/slideBlocks";

export const STAGE_W = 1280;
export const STAGE_H = 720;
export const MAX_ELEMENTS = 60;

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

/** Structural check: known type, string id, finite geometry. Field limits are enforced by the server. */
export function isCanvasElement(value: unknown): value is CanvasElement {
  if (!rec(value) || typeof value.type !== "string" || !ELEMENT_TYPES.has(value.type)) return false;
  if (typeof value.id !== "string" || !value.id) return false;
  if (!finite(value.x) || !finite(value.y) || !finite(value.w) || !finite(value.h)) return false;
  if (value.rotation !== undefined && !finite(value.rotation)) return false;
  switch (value.type) {
    case "TEXT":
      return typeof value.text === "string" && (value.font_size === undefined || finite(value.font_size));
    case "SHAPE":
      return typeof value.shape === "string"
        && (value.stroke_width === undefined || finite(value.stroke_width))
        && (value.radius === undefined || finite(value.radius));
    case "IMAGE":
      return (typeof value.asset_ref === "string") !== (typeof value.photo_id === "string");
    case "VIDEO":
      return typeof value.url === "string";
    default:
      return rec(value.block) && typeof value.block.type === "string" && WIDGET_TYPES.has(value.block.type);
  }
}
