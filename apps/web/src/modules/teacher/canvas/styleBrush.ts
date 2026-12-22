/** The copy-style brush: what may be pasted on what, and which element a press lands on. Pure. */
import type { CanvasElement } from "./canvasTypes";

export type BrushKind = "TEXT" | "SHAPE" | "LINE" | "IMAGE";

/** A line's look (a stroke only) would blank a closed shape and the other way round: they are two kinds. */
export function brushKind(el: CanvasElement): BrushKind | null {
  if (el.type === "TEXT" || el.type === "IMAGE") return el.type;
  if (el.type !== "SHAPE") return null;
  return el.shape === "LINE" || el.shape === "ARROW" ? "LINE" : "SHAPE";
}

export const BRUSH_TARGET: Record<BrushKind, string> = { TEXT: "một ô chữ", SHAPE: "một hình", LINE: "một đường hoặc mũi tên", IMAGE: "một ảnh" };

/** The topmost element under a slide point (later elements are drawn on top; boxes turn about their centre). */
export function elementAt(elements: readonly CanvasElement[], point: { x: number; y: number }): CanvasElement | null {
  for (let i = elements.length - 1; i >= 0; i -= 1) {
    const el = elements[i];
    const dx = point.x - el.x - el.w / 2;
    const dy = point.y - el.y - el.h / 2;
    const angle = (el.rotation * Math.PI) / 180;
    // A thin line still gets a band that can be hit.
    if (Math.abs(dx * Math.cos(angle) + dy * Math.sin(angle)) <= el.w / 2 && Math.abs(dy * Math.cos(angle) - dx * Math.sin(angle)) <= Math.max(el.h / 2, 10)) return el;
  }
  return null;
}
