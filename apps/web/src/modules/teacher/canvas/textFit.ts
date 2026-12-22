/** Grows text boxes so a styled or edited text still wraps between words (FEAT-121). Lazy chunk only: uses konva. */
import { Text as KonvaText } from "konva/lib/shapes/Text.js";
import { konvaTextProps } from "./canvasFonts";
import type { CanvasBlock, CanvasText } from "./canvasTypes";

const MAX_HEIGHT = 2560;
/** A change of any of these can change where the lines break or how tall they are. */
const LAYOUT = ["text", "font", "font_family", "font_size", "bold", "italic", "letter_spacing", "line_height", "uppercase"] as const;

/** Height of the word-wrapped text in stage units, as the stage draws it. Its faces must be loaded. 0: cannot measure. */
export function textHeight(el: CanvasText): number {
  try {
    const node = new KonvaText({ ...konvaTextProps(el), width: el.w, wrap: "word" });
    const height = Math.ceil(node.height());
    node.destroy();
    return height;
  } catch {
    return 0;
  }
}

/** A box just made from a preset, tall enough for its words from the start: no second write when it opens. */
export function fitNewText(el: CanvasText): CanvasText {
  const h = Math.min(MAX_HEIGHT, textHeight(el));
  return h > el.h ? { ...el, h } : el;
}

/**
 * The boxes of `after` whose text was restyled, retyped or made narrower grow to hold it. They never shrink, and a box
 * nobody touched is left as saved. Returns `after` itself when nothing grows.
 */
export function fitTexts(before: CanvasBlock, after: CanvasBlock): CanvasBlock {
  let grown = false;
  const elements = after.elements.map((el) => {
    if (el.type !== "TEXT") return el;
    const old = before.elements.find((e) => e.id === el.id);
    if (old?.type !== "TEXT" || (el.w >= old.w && LAYOUT.every((key) => old[key] === el[key]))) return el;
    const h = Math.min(MAX_HEIGHT, textHeight(el));
    if (h <= el.h) return el;
    grown = true;
    return { ...el, h };
  });
  return grown ? { ...after, elements } : after;
}
