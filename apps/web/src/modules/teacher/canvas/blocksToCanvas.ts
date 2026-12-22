/** Turns a block slide into a free slide, laid out like the block view, so everything on it can be dragged and edited. */
import type { PhotoMark, SlideBlock } from "../../../shared/slides/slideBlocks";
import { newId } from "./canvasModel";
import { MAX_ELEMENTS, type CanvasBlock, type CanvasElement, type CanvasText, type CanvasWidgetBlock } from "./canvasTypes";

export interface BlockSlide {
  title: string;
  body_text: string;
  layout?: string;
  blocks?: SlideBlock[];
  media?: { kind: string; asset_ref?: string; url?: string; alt_text?: string } | null;
}

const RINGS: Record<string, string> = { red: "#D6453D", blue: "#2F6FD6", green: "#2F9A52", purple: "#7A4FC9", orange: "#E08A1E", pink: "#D2559B" };
const INK = "#1F2937";
const MAX_TEXT = 600;

/** A drawing from the SVG catalogue or AI has no canvas element, so such a slide stays as it is. */
export const canConvert = (slide: BlockSlide) => slide.layout !== "FREE" && (!slide.media || slide.media.kind === "IMAGE" || slide.media.kind === "VIDEO_EMBED");

const text = (value: string, x: number, y: number, w: number, h: number, patch: Partial<CanvasText> = {}): CanvasText => ({
  id: newId(), type: "TEXT", x, y, w, h, rotation: 0, text: value.slice(0, MAX_TEXT), font: "ROUNDED", font_size: 32,
  bold: false, italic: false, align: "left", color: INK, ...patch,
});

function wordsOf(block: SlideBlock): string {
  if (block.type === "TEXT") return block.text;
  if (block.type === "BULLETS") return block.items.filter(Boolean).map((item) => `• ${item}`).join("\n");
  if (block.type === "SAFETY") return ["Lưu ý an toàn", ...block.items.filter(Boolean).map((item) => `• ${item}`)].join("\n");
  return "";
}

const linesOf = (value: string, width: number, size: number) =>
  value.split("\n").reduce((sum, line) => sum + Math.max(1, Math.ceil((line.length * size * 0.55) / width)), 0);

export function blocksToCanvas(slide: BlockSlide): CanvasBlock {
  const blocks = slide.blocks ?? [];
  const elements: CanvasElement[] = [];
  const isMedia = (block: SlideBlock) => block.type === "PHOTO" || block.type === "CLIP" || block.type === "DRAW_STEPS";
  const media = blocks.filter(isMedia);
  const rest = blocks.filter((block) => !isMedia(block) && block.type !== "CANVAS" && (wordsOf(block) || block.type === "QUESTIONS" || block.type === "VOCAB"));
  if (!rest.length && slide.body_text) rest.push({ type: "TEXT", text: slide.body_text });
  const hasMedia = media.length > 0 || Boolean(slide.media);
  const cover = !rest.length && !hasMedia;

  if (slide.title) elements.push(cover
    ? text(slide.title, 64, 250, 1152, 220, { font_size: 80, bold: true, align: "center" })
    : text(slide.title, 64, 48, 1152, 96, { font_size: 56, bold: true, align: slide.layout === "TITLE" ? "center" : "left" }));

  const top = slide.title ? 168 : 48;
  const height = 672 - top;
  const split = rest.length > 0 && hasMedia;
  const left = { x: 64, w: split ? 540 : 1152 };
  const right = { x: split ? 660 : 64, w: split ? 556 : 1152 };

  if (rest.length) {
    let size = 36;
    const need = (at: number) => rest.reduce((sum, block) => sum + (wordsOf(block) ? linesOf(wordsOf(block), left.w, at) * at * 1.3 + 16 : 240), 0);
    while (size > 18 && need(size) > height) size -= 2;
    const scale = Math.min(1, height / need(size));
    let y = top;
    for (const block of rest) {
      const words = wordsOf(block);
      const h = Math.max(40, Math.round((words ? linesOf(words, left.w, size) * size * 1.3 + 16 : 240) * scale));
      elements.push(words
        ? text(words, left.x, y, left.w, h, { font_size: size })
        : { id: newId(), type: "WIDGET", x: left.x, y, w: left.w, h, rotation: 0, block: block as CanvasWidgetBlock });
      y += h;
    }
  }

  // A clip is only a button: it gets a low strip, and the pictures share the rest of the column.
  const CLIP_H = 104;
  const clips = media.filter((block) => block.type === "CLIP").length;
  const cells = media.length - clips + (slide.media ? 1 : 0);
  const cell = cells ? (height - clips * CLIP_H) / cells : 0;
  let cursor = top;
  const take = (size: number) => { const at = cursor; cursor += size; return Math.round(at); };
  const fit = (aspect: number) => {
    const at = take(cell);
    const boxH = cell - 8;
    let w = right.w;
    let h = w / aspect;
    if (h > boxH) { h = boxH; w = h * aspect; }
    return { x: Math.round(right.x + (right.w - w) / 2), y: Math.round(at + (boxH - h) / 2), w: Math.round(w), h: Math.round(h), rotation: 0 };
  };

  media.forEach((block) => {
    if (block.type !== "PHOTO") {
      const size = block.type === "CLIP" ? CLIP_H : cell;
      elements.push({ id: newId(), type: "WIDGET", x: right.x, y: take(size), w: right.w, h: Math.round(size - 8), rotation: 0, block: block as CanvasWidgetBlock });
      return;
    }
    const marks: PhotoMark[] = block.marks ?? [];
    const labels = [...new Set(marks.map((mark) => mark.label).filter(Boolean))].join(" · ");
    const note = [labels, block.caption].filter(Boolean).join("\n");
    const box = fit(block.aspect && block.aspect > 0 ? block.aspect : 1);
    if (note) box.h = Math.max(80, box.h - 64);
    elements.push({ id: newId(), type: "IMAGE", ...box, photo_id: block.photo_id, alt_text: block.caption || labels || slide.title });
    marks.forEach((mark, at) => elements.push({
      id: newId(), type: "SHAPE", shape: "ELLIPSE", rotation: 0, fill: "none", stroke: RINGS[mark.color ?? ""] ?? Object.values(RINGS)[at % 6], stroke_width: 6, radius: 0,
      x: Math.round(box.x + mark.x * box.w), y: Math.round(box.y + mark.y * box.h), w: Math.max(8, Math.round(mark.w * box.w)), h: Math.max(8, Math.round(mark.h * box.h)),
    }));
    if (note) elements.push(text(note, right.x, box.y + box.h + 8, right.w, 56, { font_size: 24, align: "center" }));
  });

  const attached = slide.media;
  if (attached?.kind === "IMAGE" && attached.asset_ref) elements.push({ id: newId(), type: "IMAGE", ...fit(4 / 3), asset_ref: attached.asset_ref, alt_text: attached.alt_text ?? "" });
  if (attached?.kind === "VIDEO_EMBED" && attached.url) elements.push({ id: newId(), type: "VIDEO", ...fit(16 / 9), url: attached.url });

  return { type: "CANVAS", background: "#FFFFFF", elements: elements.slice(0, MAX_ELEMENTS) };
}
