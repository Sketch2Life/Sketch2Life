import { freshCanvas, MAX_SLIDE_NAME } from "./deckInsert";
import { isCanvasElement, MAX_ELEMENTS, normalizeCanvas, type CanvasBlock } from "./canvasTypes";

export const SLIDE_CLIPBOARD_KEY = "sketch2life.slides.clipboard";
export const MAX_CLIPBOARD_BYTES = 512 * 1024;
const MAX_SLIDES = 100;

export const CLIPBOARD_MESSAGES = {
  EMPTY: "Chưa có slide được sao chép.",
  CORRUPT: "Không đọc được dữ liệu slide đã sao chép.",
  NEWER_VERSION: "Dữ liệu slide cần phiên bản mới hơn của trình soạn.",
  TOO_LARGE: "Bộ slide sao chép vượt giới hạn 512 KiB hoặc 100 slide.",
  UNAVAILABLE: "Trình duyệt không cấp quyền lưu bộ nhớ tạm cho slide.",
};

type Failure = { ok: false; reason: keyof typeof CLIPBOARD_MESSAGES };
type ReadResult = Failure | { ok: true; slides: CanvasBlock[]; titles: string[]; occurrenceId?: string };
type CopyResult = Failure | { ok: true; count: number };

const validCanvas = (value: unknown): value is CanvasBlock => {
  const slide = value as Partial<CanvasBlock> | null;
  return Boolean(slide && slide.type === "CANVAS" && typeof slide.background === "string"
    && /^#[\da-f]{6}$/i.test(slide.background) && Array.isArray(slide.elements)
    && slide.elements.length <= MAX_ELEMENTS && slide.elements.every(isCanvasElement));
};
const byteLength = (value: string) => new TextEncoder().encode(value).byteLength;
const titleOf = (value: string) => value.slice(0, MAX_SLIDE_NAME);

export function copySlides(slides: CanvasBlock[], titles: string[] = [], occurrenceId?: string): CopyResult {
  if (!slides.length) return { ok: false, reason: "EMPTY" };
  if (slides.length > MAX_SLIDES) return { ok: false, reason: "TOO_LARGE" };
  if (!slides.every(validCanvas)) return { ok: false, reason: "CORRUPT" };
  const payload = JSON.stringify({ v: 1, kind: "sketch2life-slides", slides, titles: titles.slice(0, slides.length).map(titleOf), occurrenceId });
  if (byteLength(payload) > MAX_CLIPBOARD_BYTES) return { ok: false, reason: "TOO_LARGE" };
  try {
    window.localStorage.setItem(SLIDE_CLIPBOARD_KEY, payload);
    return { ok: true, count: slides.length };
  } catch {
    return { ok: false, reason: "UNAVAILABLE" };
  }
}

export function readSlides(): ReadResult {
  let raw: string | null;
  try {
    raw = window.localStorage.getItem(SLIDE_CLIPBOARD_KEY);
  } catch {
    return { ok: false, reason: "UNAVAILABLE" };
  }
  if (!raw) return { ok: false, reason: "EMPTY" };
  if (byteLength(raw) > MAX_CLIPBOARD_BYTES) return { ok: false, reason: "TOO_LARGE" };
  try {
    const data = JSON.parse(raw);
    if (data?.kind !== "sketch2life-slides") return { ok: false, reason: "CORRUPT" };
    if (Number.isInteger(data.v) && data.v > 1) return { ok: false, reason: "NEWER_VERSION" };
    if (data.v !== 1 || !Array.isArray(data.slides)) return { ok: false, reason: "CORRUPT" };
    if (!data.slides.length) return { ok: false, reason: "EMPTY" };
    if (data.slides.length > MAX_SLIDES) return { ok: false, reason: "TOO_LARGE" };
    if (!data.slides.every(validCanvas)) return { ok: false, reason: "CORRUPT" };
    const titles = Array.isArray(data.titles) ? data.titles.slice(0, data.slides.length) : [];
    return {
      ok: true,
      slides: data.slides.map((slide: CanvasBlock) => freshCanvas(normalizeCanvas(slide))),
      titles: titles.map((value: unknown) => typeof value === "string" ? titleOf(value) : ""),
      occurrenceId: typeof data.occurrenceId === "string" ? data.occurrenceId : undefined,
    };
  } catch {
    return { ok: false, reason: "CORRUPT" };
  }
}
