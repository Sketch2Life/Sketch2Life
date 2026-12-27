import { isCanvasElement, MAX_ELEMENTS, normalizeElement, type CanvasElement } from "./canvasTypes";

export const ELEMENT_CLIPBOARD_TYPE = "application/x-sketch2life-elements";
export const ELEMENT_CLIPBOARD_KEY = "sketch2life.elements.clipboard";
const MAX_BYTES = 256 * 1024;

export interface ElementClipboardPayload {
  v: 1;
  kind: "sketch2life-elements";
  occurrenceId: string;
  slideId: string;
  copiedAt: number;
  elements: CanvasElement[];
}

export type ClipboardTarget = Pick<ElementClipboardPayload, "occurrenceId" | "slideId">;
export type ElementClipboardReason = "EMPTY" | "CORRUPT" | "NEWER_VERSION" | "TOO_LARGE" | "FOREIGN_ASSET";
type Refusal = { ok: false; reason: ElementClipboardReason };
const bytes = (value: string) => new TextEncoder().encode(value).byteLength;
let fallback: string | null = null;

export const ELEMENT_CLIPBOARD_MESSAGES: Record<ElementClipboardReason, string> = {
  EMPTY: "Chưa có phần tử nào được sao chép.",
  CORRUPT: "Không đọc được phần tử đã sao chép.",
  NEWER_VERSION: "Phần tử đã sao chép cần phiên bản trình soạn mới hơn.",
  TOO_LARGE: "Phần tử đã sao chép vượt quá 256 KB.",
  FOREIGN_ASSET: "Ảnh tải lên chỉ dùng được trong buổi dạy gốc. Không thể dán phần tử chứa ảnh này.",
};

export function writeElementClipboard(payload: ElementClipboardPayload): void {
  const encoded = JSON.stringify(payload);
  if (bytes(encoded) > MAX_BYTES) throw new Error("TOO_LARGE");
  fallback = encoded;
  try { localStorage.setItem(ELEMENT_CLIPBOARD_KEY, encoded); } catch { /* In-memory copy while storage is unavailable. */ }
}

export function readClipboardPayload(): { ok: true; payload: ElementClipboardPayload } | Refusal {
  let raw: string | null;
  try { raw = localStorage.getItem(ELEMENT_CLIPBOARD_KEY); } catch { raw = fallback; }
  if (!raw) return { ok: false, reason: "EMPTY" };
  if (raw.length > MAX_BYTES || bytes(raw) > MAX_BYTES) return { ok: false, reason: "TOO_LARGE" };
  try {
    const value = JSON.parse(raw) as Partial<ElementClipboardPayload> | null;
    if (value?.kind !== "sketch2life-elements") return { ok: false, reason: "CORRUPT" };
    if (typeof value.v === "number" && value.v > 1) return { ok: false, reason: "NEWER_VERSION" };
    if (value.v !== 1 || typeof value.occurrenceId !== "string" || typeof value.slideId !== "string" ||
      typeof value.copiedAt !== "number" || !Number.isFinite(value.copiedAt) || !Array.isArray(value.elements) ||
      !value.elements.length || value.elements.length > MAX_ELEMENTS || !value.elements.every(isCanvasElement)) {
      return { ok: false, reason: "CORRUPT" };
    }
    const payload = value as ElementClipboardPayload;
    return { ok: true, payload: { ...payload, elements: payload.elements.map(normalizeElement) } };
  } catch {
    return { ok: false, reason: "CORRUPT" };
  }
}

export function readElementClipboard(target: ClipboardTarget): { ok: true; elements: CanvasElement[]; samePlace: boolean } | Refusal {
  const result = readClipboardPayload();
  if (!result.ok) return result;
  const { payload } = result;
  if (payload.occurrenceId !== target.occurrenceId && payload.elements.some((element) => element.type === "IMAGE" && element.asset_ref)) {
    return { ok: false, reason: "FOREIGN_ASSET" };
  }
  return { ok: true, elements: payload.elements, samePlace: payload.occurrenceId === target.occurrenceId && payload.slideId === target.slideId };
}

export function clearElementClipboard(): void {
  fallback = null;
  try { localStorage.removeItem(ELEMENT_CLIPBOARD_KEY); } catch { /* Storage is unavailable. */ }
}
