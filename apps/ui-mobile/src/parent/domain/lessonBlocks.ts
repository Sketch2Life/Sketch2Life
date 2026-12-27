// FEAT-118: a lesson as view-only slides made of blocks. The shapes match the web (apps/web/src/shared/slides/slideBlocks.ts).
import type { GuidePhotoMarkV1 } from './svgGuide';

export type LessonSlideLayout = 'TEXT' | 'TITLE' | 'PHOTO_TEXT' | 'OBSERVE' | 'DRAW_STEPS' | 'CLIP' | 'QUESTIONS' | 'VOCAB' | 'SAFETY' | 'FREE';
type PlainLessonSlideBlock =
  | Readonly<{ type: 'TEXT'; text: string }>
  | Readonly<{ type: 'BULLETS'; items: ReadonlyArray<string> }>
  | Readonly<{ type: 'PHOTO'; photo_id: string; aspect?: number; marks?: ReadonlyArray<GuidePhotoMarkV1>; caption?: string; credit?: string }>
  | Readonly<{ type: 'CLIP'; video_id: string; label?: string; credit?: string }>
  | Readonly<{ type: 'DRAW_STEPS'; steps: ReadonlyArray<Readonly<{ text: string; strokes: ReadonlyArray<ReadonlyArray<readonly [number, number]>> }>> }>
  | Readonly<{ type: 'QUESTIONS'; items: ReadonlyArray<Readonly<{ text: string; answer?: string }>> }>
  | Readonly<{ type: 'VOCAB'; items: ReadonlyArray<Readonly<{ term: string; plain: string }>> }>
  | Readonly<{ type: 'SAFETY'; items: ReadonlyArray<string> }>;

// FEAT-120: a free-form slide is one CANVAS block of positioned elements on a 1280 x 720 stage (apps/web/src/modules/teacher/canvas/canvasTypes.ts).
export type CanvasFont = 'SANS' | 'ROUNDED' | 'SERIF';
export type CanvasAlign = 'left' | 'center' | 'right';
export type CanvasShapeKind = 'RECT' | 'ELLIPSE' | 'TRIANGLE' | 'STAR' | 'LINE' | 'ARROW';
export type CanvasWidgetBlock = Extract<PlainLessonSlideBlock, { type: 'DRAW_STEPS' | 'QUESTIONS' | 'VOCAB' | 'CLIP' | 'PHOTO' }>;
type CanvasBase = Readonly<{ id: string; x: number; y: number; w: number; h: number; rotation: number; opacity?: number }>;
// FEAT-121: every styling option is optional. `font_family` is not read here: `font` is the face this app can draw.
export type CanvasTextStyle = Readonly<{ underline?: boolean; strike?: boolean; uppercase?: boolean; letter_spacing?: number; line_height?: number; effect?: 'SHADOW' | 'HIGHLIGHT'; effect_color?: string }>;
export type CanvasPictureStyle = Readonly<{ crop?: Readonly<{ x: number; y: number; w: number; h: number }>; flip_x?: boolean; flip_y?: boolean; radius?: number; stroke?: string; stroke_width?: number }>;
export type CanvasText = CanvasBase & Readonly<{ type: 'TEXT'; text: string; font: CanvasFont; font_size: number; bold: boolean; italic: boolean; align: CanvasAlign; color: string }> & CanvasTextStyle;
export type CanvasShape = CanvasBase & Readonly<{ type: 'SHAPE'; shape: CanvasShapeKind; fill: string; stroke: string; stroke_width: number; radius: number }>;
export type CanvasImage = CanvasBase & Readonly<{ type: 'IMAGE'; asset_ref?: string; photo_id?: string; alt_text?: string }> & CanvasPictureStyle;
export type CanvasVideo = CanvasBase & Readonly<{ type: 'VIDEO'; url: string }>;
export type CanvasWidget = CanvasBase & Readonly<{ type: 'WIDGET'; block: CanvasWidgetBlock }>;
export type CanvasElement = CanvasText | CanvasShape | CanvasImage | CanvasVideo | CanvasWidget;
export type CanvasBlock = Readonly<{ type: 'CANVAS'; background: string; elements: ReadonlyArray<CanvasElement> }>;
export type LessonSlideBlock = PlainLessonSlideBlock | CanvasBlock;
export type LessonBlockSlide = Readonly<{ title: string; layout: LessonSlideLayout; blocks: ReadonlyArray<LessonSlideBlock> }>;
export type LessonBlockSlides = Readonly<{ lessonId: string; subjectId: string | null; slides: ReadonlyArray<LessonBlockSlide> }>;

const LAYOUTS = new Set(['TEXT', 'TITLE', 'PHOTO_TEXT', 'OBSERVE', 'DRAW_STEPS', 'CLIP', 'QUESTIONS', 'VOCAB', 'SAFETY', 'FREE']);
const BLOCKS = new Set(['TEXT', 'BULLETS', 'PHOTO', 'CLIP', 'DRAW_STEPS', 'QUESTIONS', 'VOCAB', 'SAFETY', 'CANVAS']);
const isRecord = (value: unknown): value is Record<string, unknown> => typeof value === 'object' && value !== null && !Array.isArray(value);

export function isCanvasBlock(block: LessonSlideBlock): block is CanvasBlock {
  return block.type === 'CANVAS';
}

const finite = (value: unknown): value is number => typeof value === 'number' && Number.isFinite(value);
const hex = (value: unknown): value is string => typeof value === 'string' && /^#[0-9A-Fa-f]{6}$/.test(value);
const hexOrNone = (value: unknown): value is string => value === 'none' || hex(value);

function isWidgetBlock(block: unknown): block is CanvasWidgetBlock {
  if (!isRecord(block)) return false;
  switch (block.type) {
    case 'VOCAB': case 'QUESTIONS': return Array.isArray(block.items);
    case 'DRAW_STEPS': return Array.isArray(block.steps);
    case 'PHOTO': return typeof block.photo_id === 'string';
    case 'CLIP': return typeof block.video_id === 'string';
    default: return false;
  }
}

/** The fields a renderer reads: a known type, a string id, finite geometry and rotation. Anything else is skipped, never drawn. */
export function isCanvasElement(value: unknown): value is CanvasElement {
  if (!isRecord(value) || typeof value.type !== 'string' || typeof value.id !== 'string' || !value.id) return false;
  if (!finite(value.x) || !finite(value.y) || !finite(value.w) || !finite(value.h) || !finite(value.rotation)) return false;
  switch (value.type) {
    case 'TEXT':
      return typeof value.text === 'string' && ['SANS', 'ROUNDED', 'SERIF'].includes(value.font as string) && ['left', 'center', 'right'].includes(value.align as string)
        && finite(value.font_size) && typeof value.bold === 'boolean' && typeof value.italic === 'boolean' && hex(value.color);
    case 'SHAPE':
      return ['RECT', 'ELLIPSE', 'TRIANGLE', 'STAR', 'LINE', 'ARROW'].includes(value.shape as string) && hexOrNone(value.fill) && hexOrNone(value.stroke) && finite(value.stroke_width) && finite(value.radius);
    case 'IMAGE':
      return (typeof value.asset_ref === 'string') !== (typeof value.photo_id === 'string') && (value.alt_text === undefined || typeof value.alt_text === 'string');
    case 'VIDEO': return typeof value.url === 'string';
    case 'WIDGET': return isWidgetBlock(value.block);
    default: return false;
  }
}

const within = (value: unknown, min: number, max: number) => finite(value) && value >= min && value <= max;
const isBool = (value: unknown) => typeof value === 'boolean';
function isCrop(value: unknown): boolean {
  if (!isRecord(value)) return false;
  const { x, y, w, h } = value;
  return within(x, 0, 1) && within(y, 0, 1) && within(w, 0.05, 1) && within(h, 0.05, 1)
    && (x as number) + (w as number) <= 1 + 1e-9 && (y as number) + (h as number) <= 1 + 1e-9;
}
type Rules = Record<string, (value: unknown) => boolean>;
const opacityRule: Rules = { opacity: (v) => within(v, 0, 1) };
const TEXT_RULES: Rules = {
  ...opacityRule, font_family: (v) => typeof v === 'string', underline: isBool, strike: isBool, uppercase: isBool, letter_spacing: (v) => within(v, -5, 50),
  line_height: (v) => within(v, 0.8, 3), effect: (v) => v === 'SHADOW' || v === 'HIGHLIGHT', effect_color: hex,
};
const PICTURE_RULES: Rules = {
  ...opacityRule, crop: isCrop, flip_x: isBool, flip_y: isBool, radius: (v) => within(v, 0, 200), stroke: hexOrNone, stroke_width: (v) => within(v, 0, 24),
};

/** Drops a styling option that is null or not valid; the element itself is always kept. */
function cleanStyle(element: CanvasElement): CanvasElement {
  const rules = element.type === 'TEXT' ? TEXT_RULES : element.type === 'IMAGE' ? PICTURE_RULES : opacityRule;
  return Object.fromEntries(Object.entries(element).filter(([key, value]) => !(key in rules) || rules[key]!(value))) as CanvasElement;
}

/** A canvas block with only the elements this app can draw; a block with no element list is dropped. */
function readCanvasBlock(block: Record<string, unknown>): CanvasBlock | null {
  if (!Array.isArray(block.elements)) return null;
  return { type: 'CANVAS', background: hex(block.background) ? block.background : '#FFFFFF', elements: block.elements.filter(isCanvasElement).map(cleanStyle) };
}

/** Reads the server's answer. A block it does not know (a newer server) is skipped, so an older app still shows the rest. */
export function readLessonBlockSlides(value: unknown): LessonBlockSlides | null {
  if (!isRecord(value) || value.contract !== 'ParentLessonSlidesV1' || typeof value.lesson_id !== 'string' || !Array.isArray(value.slides)) return null;
  const slides: LessonBlockSlide[] = [];
  for (const raw of value.slides) {
    if (!isRecord(raw) || typeof raw.title !== 'string' || !Array.isArray(raw.blocks)) return null;
    const blocks: LessonSlideBlock[] = [];
    for (const block of raw.blocks) {
      if (!isRecord(block) || typeof block.type !== 'string' || !BLOCKS.has(block.type)) continue;
      if (block.type !== 'CANVAS') { blocks.push(block as LessonSlideBlock); continue; }
      const canvas = readCanvasBlock(block);
      if (canvas) blocks.push(canvas);
    }
    slides.push({ title: raw.title, layout: (typeof raw.layout === 'string' && LAYOUTS.has(raw.layout) ? raw.layout : 'TEXT') as LessonSlideLayout, blocks });
  }
  return slides.length ? { lessonId: value.lesson_id, subjectId: typeof value.subject_id === 'string' ? value.subject_id : null, slides } : null;
}
