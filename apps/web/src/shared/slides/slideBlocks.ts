import { isCanvasElement, type CanvasBlock } from "../../modules/teacher/canvas/canvasTypes";

/** Lesson slides made of blocks (FEAT-118). The same shapes are used by the Teacher editor and the Parent view. */

export type SlideLayout = "TEXT" | "TITLE" | "PHOTO_TEXT" | "OBSERVE" | "DRAW_STEPS" | "CLIP" | "QUESTIONS" | "VOCAB" | "SAFETY" | "FREE";
export type PhotoMark = { x: number; y: number; w: number; h: number; label: string; note?: string; color?: string | null };
export type SlideBlock =
  | { type: "TEXT"; text: string }
  | { type: "BULLETS"; items: string[] }
  | { type: "PHOTO"; photo_id: string; aspect?: number; marks?: PhotoMark[]; caption?: string; credit?: string }
  | { type: "CLIP"; video_id: string; label?: string; credit?: string }
  | { type: "DRAW_STEPS"; steps: { text: string; strokes: [number, number][][] }[] }
  | { type: "QUESTIONS"; items: { text: string; answer?: string }[] }
  | { type: "VOCAB"; items: { term: string; plain: string }[] }
  | { type: "SAFETY"; items: string[] }
  | CanvasBlock;
export type SlideBlockType = SlideBlock["type"];

export const MAX_BLOCKS = 8;
export const LAYOUT_LABELS: Record<SlideLayout, string> = {
  TEXT: "Chữ",
  TITLE: "Mở đầu",
  PHOTO_TEXT: "Ảnh và chữ",
  OBSERVE: "Quan sát",
  DRAW_STEPS: "Vẽ từng bước",
  CLIP: "Clip",
  QUESTIONS: "Câu hỏi",
  VOCAB: "Từ mới",
  SAFETY: "An toàn",
  FREE: "Tự do",
};
export const LAYOUTS = Object.keys(LAYOUT_LABELS) as SlideLayout[];
export const BLOCK_LABELS: Record<SlideBlockType, string> = {
  TEXT: "Đoạn chữ",
  BULLETS: "Gạch đầu dòng",
  PHOTO: "Ảnh có khoanh vòng",
  CLIP: "Clip",
  DRAW_STEPS: "Vẽ từng bước",
  QUESTIONS: "Câu hỏi",
  VOCAB: "Từ mới",
  SAFETY: "An toàn",
  CANVAS: "Trang tự do",
};
/** The blocks a teacher can add by hand: the ones made of plain text. */
export const ADDABLE_BLOCKS: SlideBlockType[] = ["TEXT", "BULLETS", "QUESTIONS", "VOCAB", "SAFETY"];

const record = (value: unknown): value is Record<string, unknown> => Boolean(value && typeof value === "object" && !Array.isArray(value));
const BLOCK_TYPES = new Set<string>(Object.keys(BLOCK_LABELS));

export function isSlideLayout(value: unknown): value is SlideLayout {
  return typeof value === "string" && (LAYOUTS as string[]).includes(value);
}

export function isSlideBlock(value: unknown): value is SlideBlock {
  if (!record(value) || typeof value.type !== "string" || !BLOCK_TYPES.has(value.type)) return false;
  if (value.type === "CANVAS") {
    return typeof value.background === "string" && Array.isArray(value.elements) && value.elements.length <= 60 && value.elements.every(isCanvasElement);
  }
  return true;
}

export function newBlock(type: SlideBlockType): SlideBlock | null {
  switch (type) {
    case "TEXT": return { type, text: "" };
    case "BULLETS": return { type, items: [""] };
    case "QUESTIONS": return { type, items: [{ text: "", answer: "" }] };
    case "VOCAB": return { type, items: [{ term: "", plain: "" }] };
    case "SAFETY": return { type, items: [""] };
    default: return null;
  }
}

const lines = (text: string) => text.split(/\r?\n/);
const nonEmpty = (items: string[]) => items.map((item) => item.trim()).filter(Boolean);

/** The text a teacher edits for one block, one item per line; "left | right" for pairs. null for a block without a text form. */
export function blockToText(block: SlideBlock): string | null {
  switch (block.type) {
    case "TEXT": return block.text;
    case "BULLETS": case "SAFETY": return block.items.join("\n");
    case "QUESTIONS": return block.items.map((item) => (item.answer ? `${item.text} | ${item.answer}` : item.text)).join("\n");
    case "VOCAB": return block.items.map((item) => `${item.term} | ${item.plain}`).join("\n");
    default: return null;
  }
}

export function textToBlock(block: SlideBlock, text: string): SlideBlock {
  switch (block.type) {
    case "TEXT": return { type: "TEXT", text: text.slice(0, 1200) };
    case "BULLETS": return { type: "BULLETS", items: lines(text).slice(0, 12).map((item) => item.slice(0, 300)) };
    case "SAFETY": return { type: "SAFETY", items: lines(text).slice(0, 8).map((item) => item.slice(0, 300)) };
    case "QUESTIONS": return {
      type: "QUESTIONS",
      items: lines(text).slice(0, 8).map((line) => {
        const [question, ...rest] = line.split("|");
        return { text: question.trim().slice(0, 300), answer: rest.join("|").trim().slice(0, 300) };
      }),
    };
    case "VOCAB": return {
      type: "VOCAB",
      items: lines(text).slice(0, 12).map((line) => {
        const [term, ...rest] = line.split("|");
        return { term: term.trim().slice(0, 60), plain: rest.join("|").trim().slice(0, 300) };
      }),
    };
    default: return block;
  }
}

/** A block with nothing in it is dropped before saving, so a half-added block never blocks a save. */
export function cleanBlocks(blocks: readonly SlideBlock[]): SlideBlock[] {
  const out: SlideBlock[] = [];
  for (const block of blocks) {
    if (block.type === "TEXT") { if (block.text.trim()) out.push({ ...block, text: block.text.trim() }); }
    else if (block.type === "BULLETS" || block.type === "SAFETY") { const items = nonEmpty(block.items); if (items.length) out.push({ ...block, items }); }
    else if (block.type === "QUESTIONS") { const items = block.items.filter((item) => item.text.trim()).map((item) => ({ text: item.text.trim(), answer: (item.answer ?? "").trim() })); if (items.length) out.push({ type: "QUESTIONS", items }); }
    else if (block.type === "VOCAB") { const items = block.items.filter((item) => item.term.trim()).map((item) => ({ term: item.term.trim(), plain: item.plain.trim() })); if (items.length) out.push({ type: "VOCAB", items }); }
    else out.push(block);
  }
  return out.slice(0, MAX_BLOCKS);
}
