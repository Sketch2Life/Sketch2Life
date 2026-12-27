/**
 * Turning a picked lesson deck into slides of the deck being edited (FEAT-120). Pure, no konva: the slides page
 * imports this eagerly while the dialog itself loads on demand.
 */
import { newId } from "./canvasModel";
import type { CanvasBlock, CanvasText } from "./canvasTypes";

export const MAX_SLIDE_NAME = 80;

/** The slide's name in the rail: its top-most text (the heading), on one line, at most 80 characters. */
export function deckSlideName(canvas: CanvasBlock): string {
  const texts = canvas.elements.filter((el): el is CanvasText => el.type === "TEXT" && el.text.trim() !== "");
  if (!texts.length) return "";
  const top = texts.reduce((best, el) => (el.y < best.y ? el : best));
  return Array.from(top.text.replace(/\s+/g, " ").trim()).slice(0, MAX_SLIDE_NAME).join("").trim();
}

/** A deep copy with a fresh id on every element, so two insertions never share element ids. */
export function freshCanvas(canvas: CanvasBlock): CanvasBlock {
  const copy = structuredClone(canvas);
  return { ...copy, elements: copy.elements.map((el) => ({ ...el, id: newId() })) };
}
