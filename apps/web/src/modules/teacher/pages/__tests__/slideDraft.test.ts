import { describe, expect, it } from "vitest";
import { BackendApiError } from "../../../../shared/api/backendApi";
import type { PresentationRevision } from "../../../../shared/api/teacherPresentationApi";
import { DECK_LIMIT_BYTES, MAX_DECK_BYTES, deckBytes, deckTooLarge, isDeckTooLargeError, isDraftSlide, serverJson, storedDeckBytes } from "../slideDraft";

type Slide = PresentationRevision["slides"][number];

describe("deck size as the server measures it", () => {
  it("matches the backend's _jsonb_sized after Pydantic model_dump for every element kind", () => {
    // Reference: the same deck through CanvasBlockV1/QuestionsBlockV1.model_dump(mode="json"), _checked_canvas and
    // _jsonb_sized in the backend gives 1350 bytes (computed with the backend code, see task-12-report.md).
    const deck = [
      { blocks: [{ type: "CANVAS", background: "#FFF9EC", elements: [
        { id: "t1", type: "TEXT", x: 100, y: 20.5, w: 400, h: 80, rotation: 0, text: "Chào cả lớp", font: "ROUNDED", font_size: 40, bold: true, italic: false, align: "center", color: "#1F2937" },
        { id: "s1", type: "SHAPE", shape: "RECT", x: 0, y: 0, w: 240, h: 160, rotation: -15, fill: "#CCCCCC", stroke: "none", stroke_width: 0, radius: 12 },
        { id: "i1", type: "IMAGE", x: 10, y: 10, w: 300, h: 200, rotation: 0, photo_id: "p1" },
        { id: "v1", type: "VIDEO", x: 10, y: 10, w: 640, h: 360, rotation: 0, url: "https://youtu.be/dQw4w9WgXcQ" },
        { id: "w1", type: "WIDGET", x: 10, y: 10, w: 560, h: 400, rotation: 0, block: { type: "PHOTO", photo_id: "p2", marks: [{ x: 0.1, y: 0.2, w: 0.3, h: 0.4, label: "Tai" }] } },
        { id: "w2", type: "WIDGET", x: 10, y: 10, w: 560, h: 400, rotation: 0, block: { type: "DRAW_STEPS", steps: [{ text: "Vẽ", strokes: [[[1, 2], [3, 4.5]]] }] } },
      ] }] },
      { blocks: [{ type: "QUESTIONS", items: [{ text: "Con gì?" }] }] },
    ] as unknown as Partial<Slide>[];
    expect(storedDeckBytes(deck)).toBe(1350);
  });

  it("writes block numbers as Python floats and slide-level numbers as ints", () => {
    expect(serverJson({ position: 2, blocks: [{ x: 100, y: 0.5 }] })).toBe('{"position": 2, "blocks": [{"x": 100.0, "y": 0.5}]}');
  });

  it("blocks a deck of shapes that is under 1 MiB as compact JSON but over it once the server adds floats and defaults", () => {
    const shapes = (slide: number) => Array.from({ length: 60 }, (_, at) => ({
      id: `s${slide}e${at}`, type: "SHAPE", shape: "RECT", x: 100, y: 20, w: 240, h: 160, rotation: 0, fill: "#CCCCCC", stroke: "none", stroke_width: 0, radius: 0,
    }));
    const slides = Array.from({ length: 95 }, (_, index) => ({
      slide_id: `slide-${index}`, position: index + 1, title: "", body_text: "", media: null, media_state: null, layout: "FREE",
      blocks: [{ type: "CANVAS", background: "#FFFFFF", elements: shapes(index) }],
    })) as unknown as Slide[];
    const bytes = (text: string) => new TextEncoder().encode(text).length;
    expect(bytes(JSON.stringify(slides))).toBeLessThan(MAX_DECK_BYTES);
    // The first estimate (Python separators, client numbers, no model_dump defaults) let this deck through:
    // renaming "blocks" switches the float rule off without changing the length.
    expect(bytes(serverJson(JSON.parse(JSON.stringify(slides).replace(/"blocks":/g, '"blockz":'))))).toBeLessThan(MAX_DECK_BYTES);
    expect(deckBytes(slides)).toBeGreaterThan(MAX_DECK_BYTES);
    expect(deckTooLarge(slides)).toBe(true);
    expect(deckTooLarge(slides.slice(0, 80))).toBe(false);
  });

  it("keeps a margin below the cap for slide-level fields the client cannot see exactly", () => {
    expect(DECK_LIMIT_BYTES).toBe(MAX_DECK_BYTES - 32 * 1024);
  });

  it("recognises the server's size refusals", () => {
    expect(isDeckTooLargeError(new BackendApiError("x", "INVALID_REQUEST", 400, undefined, [{ field: "operations", code: "OUT_OF_RANGE" }]))).toBe(true);
    expect(isDeckTooLargeError(new BackendApiError("x", "MEDIA_TOO_LARGE", 413))).toBe(true);
    expect(isDeckTooLargeError(new BackendApiError("x", "INVALID_REQUEST", 400, undefined, [{ field: "operations[3]", code: "OUT_OF_RANGE" }]))).toBe(false);
    expect(isDeckTooLargeError(new BackendApiError("x", "INVALID_REQUEST", 422))).toBe(false);
    expect(isDeckTooLargeError(new Error("x"))).toBe(false);
  });
});

describe("browser draft guard", () => {
  const canvas = { type: "CANVAS", background: "#FFFFFF", elements: [] };
  const base = { slide_id: "s", position: 1, title: "", body_text: "", media: null, media_state: null };

  it("accepts an old block slide and a FREE slide with one canvas", () => {
    expect(isDraftSlide(base)).toBe(true);
    expect(isDraftSlide({ ...base, layout: "TEXT", blocks: [{ type: "TEXT", text: "a" }] })).toBe(true);
    expect(isDraftSlide({ ...base, layout: "FREE", blocks: [canvas] })).toBe(true);
  });

  it("rejects a CANVAS block on a slide that is not FREE, and a FREE slide without exactly one canvas", () => {
    expect(isDraftSlide({ ...base, layout: "TEXT", blocks: [canvas] })).toBe(false);
    expect(isDraftSlide({ ...base, blocks: [canvas] })).toBe(false);
    expect(isDraftSlide({ ...base, layout: "FREE", blocks: [canvas, canvas] })).toBe(false);
    expect(isDraftSlide({ ...base, layout: "FREE", blocks: [] })).toBe(false);
  });

  it("rejects missing fields and broken canvas elements", () => {
    expect(isDraftSlide({ ...base, title: 3 })).toBe(false);
    expect(isDraftSlide({ ...base, layout: "FREE", blocks: [{ ...canvas, elements: [{ id: "x", type: "TEXT", x: 0 }] }] })).toBe(false);
    expect(isDraftSlide(null)).toBe(false);
    expect(isDraftSlide([])).toBe(false);
  });
});
