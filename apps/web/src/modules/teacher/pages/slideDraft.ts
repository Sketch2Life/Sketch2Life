/**
 * Pure helpers for the slides page (FEAT-120): the browser-draft guard and the deck-size estimate.
 * No React here, so both are unit-tested on their own.
 */
import { BackendApiError } from "../../../shared/api/backendApi";
import type { PresentationRevision } from "../../../shared/api/teacherPresentationApi";
import { parseVideoUrl } from "../../../shared/slides/videoUrl";
import { isSlideBlock, type SlideBlock } from "../../../shared/slides/slideBlocks";

type DeckSlide = PresentationRevision["slides"][number];

/**
 * A slide read back from the browser draft: the fields the page reads, and blocks (free-slide canvases included)
 * that pass the shared guard. A CANVAS block belongs only to a FREE slide (exactly one), as the server requires.
 */
export function isDraftSlide(value: unknown): value is DeckSlide {
  if (!value || typeof value !== "object" || Array.isArray(value)) return false;
  const slide = value as Record<string, unknown>;
  if (typeof slide.slide_id !== "string" || typeof slide.title !== "string" || typeof slide.body_text !== "string") return false;
  if (slide.blocks !== undefined && !(Array.isArray(slide.blocks) && slide.blocks.every(isSlideBlock))) return false;
  const canvases = Array.isArray(slide.blocks) ? (slide.blocks as SlideBlock[]).filter((block) => block.type === "CANVAS").length : 0;
  return slide.layout === "FREE" ? canvases === 1 : canvases === 0;
}

/** The server's cap on the slides of one presentation, in bytes. */
export const MAX_DECK_BYTES = 1_048_576;
/**
 * Where the client stops a save. The block and canvas part of the estimate is exact (see `deckBytes`); the
 * slide-level fields (media, ids, state) are counted from the client copy, which can differ from the server's by a
 * few hundred bytes per slide. 32 KiB of margin covers that for 100 slides.
 */
export const DECK_LIMIT_BYTES = MAX_DECK_BYTES - 32 * 1024;
export const DECK_TOO_LARGE = "Bộ slide vượt quá giới hạn 1 MiB. Hãy bớt chữ hoặc phần tử trên slide rồi lưu.";

const utf8Length = (text: string) => new TextEncoder().encode(text).length;
const rec = (value: unknown): value is Record<string, unknown> => Boolean(value && typeof value === "object" && !Array.isArray(value));

/**
 * One block as the server stores it. The router runs Pydantic `model_dump(mode="json")`, which writes every field
 * with its default or null (contracts/schemas/lesson_presentations.py) and normalises video links.
 */
function storedBlock(block: unknown): unknown {
  if (!rec(block)) return block;
  switch (block.type) {
    case "PHOTO": return {
      aspect: 1, caption: "", credit: "", ...block,
      marks: Array.isArray(block.marks) ? block.marks.map((mark) => (rec(mark) ? { note: "", color: null, ...mark } : mark)) : [],
    };
    case "CLIP": return { label: "", credit: "", ...block };
    case "QUESTIONS": return { ...block, items: Array.isArray(block.items) ? block.items.map((item) => (rec(item) ? { answer: "", ...item } : item)) : block.items };
    case "CANVAS": return { ...block, elements: Array.isArray(block.elements) ? block.elements.map(storedElement) : block.elements };
    default: return block;
  }
}

function storedElement(el: unknown): unknown {
  if (!rec(el)) return el;
  const base = { rotation: 0, ...el };
  switch (el.type) {
    case "TEXT": return { font: "SANS", font_size: 32, bold: false, italic: false, align: "left", color: "#000000", ...base };
    case "SHAPE": return { fill: "#CCCCCC", stroke: "none", stroke_width: 0, radius: 0, ...base };
    case "IMAGE": return { asset_ref: null, photo_id: null, alt_text: "", ...base };
    case "VIDEO": {
      const parsed = typeof el.url === "string" ? parseVideoUrl(el.url) : null;
      const url = !parsed ? el.url : parsed.provider === "YOUTUBE" ? `https://www.youtube-nocookie.com/embed/${parsed.video_id}` : `https://player.vimeo.com/video/${parsed.video_id}`;
      return { ...base, url };
    }
    case "WIDGET": return { ...base, block: storedBlock(el.block) };
    default: return base;
  }
}

/** A number as Python writes it: every number inside blocks is a Pydantic float, so 100 is "100.0". */
function pyNumber(value: number, float: boolean): string {
  if (!Number.isFinite(value)) return "null";
  return float && Number.isInteger(value) ? `${value}.0` : String(value);
}

/** Python `json.dumps(value, ensure_ascii=False, sort_keys=True)`: ", " and ": " separators. */
export function serverJson(value: unknown, inBlocks = false): string {
  if (typeof value === "number") return pyNumber(value, inBlocks);
  if (Array.isArray(value)) return `[${value.map((item) => serverJson(item === undefined ? null : item, inBlocks)).join(", ")}]`;
  if (rec(value)) {
    return `{${Object.entries(value).filter(([, item]) => item !== undefined).map(([key, item]) => `${JSON.stringify(key)}: ${serverJson(item, inBlocks || key === "blocks")}`).join(", ")}}`;
  }
  return JSON.stringify(value) ?? "null";
}

/**
 * Bytes of the deck as the server measures it after `model_dump`: blocks get their defaults and float numbers,
 * then Python's separators. Slide-level fields are the client's copy (covered by the margin in DECK_LIMIT_BYTES).
 */
export function deckBytes(slides: readonly DeckSlide[]): number {
  const compact = utf8Length(JSON.stringify(slides));
  // Floats, defaults and separators at most triple a compact deck; a small deck needs no exact count.
  return compact * 3 < DECK_LIMIT_BYTES ? compact : storedDeckBytes(slides);
}

/** The exact count for blocks: what `_jsonb_sized` gives for the same slides after `model_dump` (tested against it). */
export function storedDeckBytes(slides: readonly Partial<DeckSlide>[]): number {
  const stored = slides.map((slide) => (Array.isArray(slide.blocks) ? { ...slide, blocks: slide.blocks.map(storedBlock) } : slide));
  return utf8Length(serverJson(stored));
}

export const deckTooLarge = (slides: readonly DeckSlide[]) => deckBytes(slides) > DECK_LIMIT_BYTES;

/**
 * The save was refused for size: the domain cap (400 INVALID_REQUEST, field "operations", OUT_OF_RANGE) or the
 * request-body cap on the revisions route (413).
 */
export function isDeckTooLargeError(cause: unknown): boolean {
  if (!(cause instanceof BackendApiError)) return false;
  if (cause.status === 413) return true;
  return cause.code === "INVALID_REQUEST" && cause.fieldErrors.some((item) => item.field === "operations" && item.code === "OUT_OF_RANGE");
}
