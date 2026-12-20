/** FEAT-120: the maths for drawing a free-form canvas slide on a phone. Pure: no React, no native modules. */
import { isCanvasElement, type CanvasBlock, type CanvasElement, type CanvasFont } from './lessonBlocks';

export const STAGE_W = 1280;
export const STAGE_H = 720;
export const MAX_CANVAS_ELEMENTS = 60;
/** Room kept beside the turned card for the close button, in px. */
export const LANDSCAPE_BAR = 56;

const size = (value: unknown): number => (typeof value === 'number' && Number.isFinite(value) && value > 0 ? value : 0);

/** The same maths as the web `fitStage`: the 1280 x 720 stage fitted inside the container, centred. */
export function fitCanvas(container: { w: number; h: number }): { scale: number; offsetX: number; offsetY: number } {
  const w = size(container?.w);
  const h = size(container?.h);
  const scale = Math.max(Math.min(w / STAGE_W, h / STAGE_H), 0.01);
  return { scale, offsetX: (w - STAGE_W * scale) / 2, offsetY: (h - STAGE_H * scale) / 2 };
}

/**
 * The card turned sideways. `frame` is the unrotated layout box (long edge x short edge), placed so that its centre is the
 * screen centre; turned 90 degrees about that centre it covers the portrait screen exactly. `card` is the 16:9 slide inside the
 * frame, leaving LANDSCAPE_BAR for the close button. A screen that is already wide is not turned.
 */
export function landscapeSize(screen: { width: number; height: number }): {
  rotate: 0 | 90;
  frame: { width: number; height: number; left: number; top: number };
  card: { width: number; height: number };
} {
  const sw = size(screen?.width);
  const sh = size(screen?.height);
  const long = Math.max(sw, sh);
  const short = Math.min(sw, sh);
  const width = Math.min(long, Math.max(short - LANDSCAPE_BAR, 0) * (16 / 9));
  return {
    rotate: sh > sw ? 90 : 0,
    frame: { width: long, height: short, left: (sw - long) / 2, top: (sh - short) / 2 },
    card: { width, height: (width * 9) / 16 },
  };
}

/** Where an element sits in the card, in px. A zero or negative size is lifted to 1 stage unit, as the web does. */
export function elementFrame(el: { x: number; y: number; w: number; h: number }, fit: { scale: number; offsetX: number; offsetY: number }) {
  return {
    left: fit.offsetX + el.x * fit.scale,
    top: fit.offsetY + el.y * fit.scale,
    width: Math.max(1, el.w) * fit.scale,
    height: Math.max(1, el.h) * fit.scale,
  };
}

/** A widget is laid out at stage size and shrunk about its centre; this is the inner box that centres on the outer one. */
export function scaledInnerBox(w: number, h: number, scale: number) {
  return { left: -(w - w * scale) / 2, top: -(h - h * scale) / 2, width: w, height: h, scale };
}

/** Five-point star, first point straight up: outer radius min(w,h)/2, inner radius half of it (as the web). */
export function starPoints(w: number, h: number): string {
  const outer = Math.min(w, h) / 2;
  const inner = outer / 2;
  const points: string[] = [];
  for (let i = 0; i < 10; i += 1) {
    const radius = i % 2 === 0 ? outer : inner;
    const angle = -Math.PI / 2 + (i * Math.PI) / 5;
    points.push(`${round(w / 2 + radius * Math.cos(angle))},${round(h / 2 + radius * Math.sin(angle))}`);
  }
  return points.join(' ');
}

const round = (value: number) => Math.round(value * 1000) / 1000;

/** Arrow head at the right end of the line, with the web pointer size max(10, 3 x stroke width). */
export function arrowHead(w: number, h: number, strokeWidth: number): string {
  const pointer = Math.max(10, strokeWidth * 3);
  return `${w},${h / 2} ${w - pointer},${h / 2 - pointer / 2} ${w - pointer},${h / 2 + pointer / 2}`;
}

const FONT_FAMILY: Record<'android' | 'ios', Record<CanvasFont, string>> = {
  android: { SANS: 'sans-serif', ROUNDED: 'sans-serif-medium', SERIF: 'serif' },
  ios: { SANS: 'System', ROUNDED: 'Arial Rounded MT Bold', SERIF: 'Georgia' },
};
export function canvasFontFamily(font: CanvasFont, os: string): string {
  const table = os === 'ios' ? FONT_FAMILY.ios : FONT_FAMILY.android;
  return table[font] ?? table.SANS;
}

const EMBED_URL = /^https:\/\/(?:www\.youtube-nocookie\.com\/embed\/[A-Za-z0-9_-]{11}|player\.vimeo\.com\/video\/[0-9]{1,12})$/;
/** The server stores normalised embed links. Anything else in slide data is never opened. */
export function safeVideoUrl(url: unknown): string | null {
  return typeof url === 'string' && EMBED_URL.test(url) ? url : null;
}

/** The elements this app can draw, in stacking order, at most 60. */
export function readableElements(block: CanvasBlock): CanvasElement[] {
  const list = Array.isArray(block?.elements) ? block.elements : [];
  return list.filter(isCanvasElement).slice(0, MAX_CANVAS_ELEMENTS);
}
