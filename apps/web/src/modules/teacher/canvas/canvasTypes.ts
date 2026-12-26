/** Free-form canvas slides (FEAT-120). Mirrors CanvasBlockV1 in the backend contract. No konva import here. */
import type { SlideBlock } from "../../../shared/slides/slideBlocks";
import { FAMILY_OF_FONT } from "./canvasFonts";

export const STAGE_W = 1280;
export const STAGE_H = 720;
export const MAX_ELEMENTS = 60;
/** One sentence for every place that refuses a 61st element. */
export const TEXT_LIMIT_NOTICE = "Mỗi ô chữ tối đa 600 ký tự";
export const CANVAS_FULL_NOTICE = `Slide đã đủ ${MAX_ELEMENTS} phần tử. Hãy xóa bớt trước khi thêm.`;
/** Editor-only (never serialised): a paste is refused outside a free slide. */
export const PASTE_NEEDS_FREE_NOTICE = "Hãy chọn một slide tự do để dán.";
/** Editor-only (never serialised): a lock lives in this editing session only; the server has no such field. */
export const LOCK_HINT = "Khóa trong lần chỉnh sửa này";

export type CanvasFont = "SANS" | "ROUNDED" | "SERIF";
export type CanvasAlign = "left" | "center" | "right";
export type CanvasShapeKind = "RECT" | "ELLIPSE" | "TRIANGLE" | "STAR" | "LINE" | "ARROW";
export type CanvasWidgetBlock = Extract<SlideBlock, { type: "DRAW_STEPS" | "QUESTIONS" | "VOCAB" | "CLIP" | "PHOTO" }>;

/** The ids the server accepts for `font_family` (FEAT-121). `font` stays the fallback an older client draws. */
export const FONT_FAMILIES = [
  "BE_VIETNAM_PRO", "ROBOTO", "OPEN_SANS", "MONTSERRAT", "NUNITO", "LEXEND", "QUICKSAND", "COMFORTAA", "BALOO_2",
  "LORA", "MERRIWEATHER", "PLAYFAIR_DISPLAY", "NOTO_SERIF", "PATRICK_HAND", "MALI", "ITIM", "DANCING_SCRIPT", "PACIFICO",
] as const;
export type CanvasFontFamily = (typeof FONT_FAMILIES)[number];
export type CanvasEffect = "SHADOW" | "HIGHLIGHT";
/** The part of a picture that shows, as fractions of the whole picture. */
export interface CanvasCrop { x: number; y: number; w: number; h: number }
export const MIN_CROP = 0.05;

export interface CanvasBase { id: string; x: number; y: number; w: number; h: number; rotation: number; opacity?: number }
export interface CanvasText extends CanvasBase {
  type: "TEXT"; text: string; font: CanvasFont; font_size: number; bold: boolean; italic: boolean; align: CanvasAlign; color: string;
  font_family?: CanvasFontFamily; underline?: boolean; strike?: boolean; uppercase?: boolean;
  letter_spacing?: number; line_height?: number; effect?: CanvasEffect; effect_color?: string;
}
export interface CanvasShape extends CanvasBase {
  type: "SHAPE"; shape: CanvasShapeKind; fill: string; stroke: string; stroke_width: number; radius: number;
}
export interface CanvasImage extends CanvasBase {
  type: "IMAGE"; asset_ref?: string; photo_id?: string; alt_text: string;
  crop?: CanvasCrop; flip_x?: boolean; flip_y?: boolean; radius?: number; stroke?: string; stroke_width?: number;
}
export interface CanvasVideo extends CanvasBase { type: "VIDEO"; url?: string; asset_ref?: string }
export interface CanvasWidget extends CanvasBase { type: "WIDGET"; block: CanvasWidgetBlock }
export type CanvasElement = CanvasText | CanvasShape | CanvasImage | CanvasVideo | CanvasWidget;
export interface CanvasBlock { type: "CANVAS"; background: string; elements: CanvasElement[] }

const ELEMENT_TYPES = new Set(["TEXT", "SHAPE", "IMAGE", "VIDEO", "WIDGET"]);

const rec = (value: unknown): value is Record<string, unknown> => Boolean(value && typeof value === "object" && !Array.isArray(value));
const finite = (value: unknown): value is number => typeof value === "number" && Number.isFinite(value);

export function isCanvasBlock(block: SlideBlock): block is CanvasBlock {
  return block.type === "CANVAS";
}

export function canvasOf(slide: { blocks?: SlideBlock[] }): CanvasBlock | null {
  return slide.blocks?.find(isCanvasBlock) ?? null;
}

/** The colours already on these slides, for the colour panel (at most 12). */
export function coloursOf(canvases: readonly CanvasBlock[]): string[] {
  const all = canvases.flatMap((canvas) => [canvas.background, ...(canvas.elements ?? []).flatMap((el) => [
    el.type === "TEXT" ? el.color : null, el.type === "TEXT" && el.effect ? el.effect_color : null,
    el.type === "SHAPE" ? el.fill : null, el.type === "SHAPE" && el.stroke_width ? el.stroke : null,
  ])]);
  return [...new Set(all.filter(hex).map((value) => value.toUpperCase()))].slice(0, 12);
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
      return (typeof value.url === "string") !== (typeof value.asset_ref === "string");
    default:
      return isWidgetBlock(value.block);
  }
}

/** Keys in the order an element is written, so two equal elements always serialise to the same text. */
const KEY_ORDER = [
  "id", "type", "x", "y", "w", "h", "rotation", "opacity",
  "text", "font", "font_family", "font_size", "bold", "italic", "underline", "strike", "uppercase", "letter_spacing", "line_height", "align", "color", "effect", "effect_color",
  "shape", "fill",
  "asset_ref", "photo_id", "alt_text", "crop", "flip_x", "flip_y",
  "stroke", "stroke_width", "radius",
  "url", "block",
];
const rank = (key: string) => { const at = KEY_ORDER.indexOf(key); return at < 0 ? KEY_ORDER.length : at; };
/** The family a text without `font_family` is drawn in. */
const EFFECT_COLOR: Record<CanvasEffect, string> = { SHADOW: "#000000", HIGHLIGHT: "#FEF08A" };

const within = (value: unknown, min: number, max: number): value is number => finite(value) && value >= min && value <= max;
const flag = (value: unknown) => (value === true ? true : undefined);
const numberUnless = (value: unknown, min: number, max: number, fallback: number) => (within(value, min, max) && value !== fallback ? value : undefined);

function cropOf(value: unknown): CanvasCrop | undefined {
  if (!rec(value) || !within(value.x, 0, 1) || !within(value.y, 0, 1) || !within(value.w, MIN_CROP, 1) || !within(value.h, MIN_CROP, 1)) return undefined;
  const { x, y, w, h } = value as unknown as CanvasCrop;
  // Fractions such as 0.7 + 0.3 are not exact, hence the small allowance.
  if (x + w > 1 + 1e-9 || y + h > 1 + 1e-9) return undefined;
  return x === 0 && y === 0 && w === 1 && h === 1 ? undefined : { x, y, w, h };
}

/** The optional styling of one element: only values that are valid and differ from "not set". */
function styleOf(el: Record<string, unknown>): Record<string, unknown> {
  const common = { opacity: numberUnless(el.opacity, 0, 1, 1) };
  if (el.type === "TEXT") {
    const effect = el.effect === "SHADOW" || el.effect === "HIGHLIGHT" ? el.effect : undefined;
    const color = hex(el.effect_color) && !(effect && el.effect_color.toUpperCase() === EFFECT_COLOR[effect]) ? el.effect_color : undefined;
    const family = (FONT_FAMILIES as readonly unknown[]).includes(el.font_family) && el.font_family !== FAMILY_OF_FONT[el.font as CanvasFont] ? el.font_family : undefined;
    return {
      ...common, font_family: family, underline: flag(el.underline), strike: flag(el.strike), uppercase: flag(el.uppercase),
      letter_spacing: numberUnless(el.letter_spacing, -5, 50, 0), line_height: numberUnless(el.line_height, 0.8, 3, 1.25),
      effect, effect_color: color,
    };
  }
  if (el.type === "IMAGE") {
    return {
      ...common, crop: cropOf(el.crop), flip_x: flag(el.flip_x), flip_y: flag(el.flip_y), radius: numberUnless(el.radius, 0, 200, 0),
      stroke: hex(el.stroke) ? el.stroke : undefined, stroke_width: numberUnless(el.stroke_width, 0, 24, 0),
    };
  }
  return common;
}

const TEXT_STYLE = ["font_family", "underline", "strike", "uppercase", "letter_spacing", "line_height", "effect", "effect_color"];
const PICTURE_STYLE = ["crop", "flip_x", "flip_y"];
const BOX_STYLE = ["radius", "stroke", "stroke_width"];
/** The optional keys an element of this type may not carry as they are (a shape's stroke and radius are its own, required). */
const optionalKeys = (type: unknown) => new Set(["opacity", ...TEXT_STYLE, ...PICTURE_STYLE, ...(type === "SHAPE" ? [] : BOX_STYLE)]);

/**
 * One form for an element however it arrived: no null or undefined keys, no optional style that is invalid or only says
 * the default, keys in a fixed order. Required fields are left as they are.
 */
export function normalizeElement<T extends CanvasElement>(element: T): T {
  const source = element as unknown as Record<string, unknown>;
  const optional = optionalKeys(source.type);
  const merged: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(source)) if (!optional.has(key)) merged[key] = value;
  Object.assign(merged, styleOf(source));
  const out: Record<string, unknown> = {};
  for (const key of Object.keys(merged).sort((a, b) => rank(a) - rank(b) || a.localeCompare(b))) {
    if (merged[key] !== null && merged[key] !== undefined) out[key] = merged[key];
  }
  return out as unknown as T;
}

export function normalizeCanvas(canvas: CanvasBlock): CanvasBlock {
  return { type: "CANVAS", background: canvas.background, elements: (canvas.elements ?? []).map(normalizeElement) };
}

/** Every canvas block with its elements normalised; other blocks are passed through. */
export function normalizeBlocks(blocks: readonly SlideBlock[]): SlideBlock[] {
  return blocks.map((block) => (isCanvasBlock(block) ? normalizeCanvas(block) : block));
}

export function normalizeSlide<T extends { blocks?: SlideBlock[] }>(slide: T): T {
  return slide.blocks ? { ...slide, blocks: normalizeBlocks(slide.blocks) } : slide;
}
