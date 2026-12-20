import { describe, expect, it } from "vitest";
import { CANVAS_FULL_NOTICE, canvasOf, isCanvasBlock, isCanvasElement, MAX_ELEMENTS, STAGE_H, STAGE_W, type CanvasBlock } from "../canvasTypes";
import { isSlideBlock, isSlideLayout, LAYOUT_LABELS, ADDABLE_BLOCKS, blockToText, type SlideBlock } from "../../../../shared/slides/slideBlocks";
import { isPresentationRevision } from "../../../../shared/api/teacherPresentationApi";

const geo = { x: 10, y: 20, w: 300, h: 100, rotation: 0 };
const text = { id: "e1", type: "TEXT", text: "Xin chào", font: "SANS", font_size: 32, bold: false, italic: false, align: "left", color: "#000000", ...geo };
const shape = { id: "e2", type: "SHAPE", shape: "RECT", fill: "#CCCCCC", stroke: "none", stroke_width: 0, radius: 0, ...geo };
const image = { id: "e3", type: "IMAGE", asset_ref: "upl_abc", alt_text: "", ...geo };
const video = { id: "e4", type: "VIDEO", url: "https://www.youtube.com/watch?v=abc", ...geo };
const widget = { id: "e5", type: "WIDGET", block: { type: "VOCAB", items: [{ term: "a", plain: "b" }] }, ...geo };

const canvas = (elements: unknown[]): CanvasBlock => ({ type: "CANVAS", background: "#FFFFFF", elements } as CanvasBlock);
const hash = "a".repeat(64);
const revision = (blocks: unknown[]) => ({
  contract: "LessonPresentationRevisionV1", revision_no: 1, base_revision_no: null, state: "DRAFT", aspect_ratio: "16:9",
  source_state: "CURRENT", stale_reasons: [], plan_revision_no: 1, plan_content_hash: hash, content_hash: hash,
  slides: [{ slide_id: "s1", position: 1, title: "t", body_text: "", media: null, media_state: null, layout: "FREE", blocks, notes: "" }],
  created_at: "2026-01-01T00:00:00Z", readied_at: null,
});

describe("canvas types", () => {
  it("exposes the stage constants", () => {
    expect([STAGE_W, STAGE_H, MAX_ELEMENTS]).toEqual([1280, 720, 60]);
  });

  it("accepts one element of each type", () => {
    for (const el of [text, shape, image, video, widget]) expect(isCanvasElement(el)).toBe(true);
  });

  it("rejects NaN, unknown type, missing id and bad image sources", () => {
    expect(isCanvasElement({ ...text, x: Number.NaN })).toBe(false);
    expect(isCanvasElement({ ...text, w: Infinity })).toBe(false);
    expect(isCanvasElement({ ...text, type: "BLOB" })).toBe(false);
    const { id: _id, ...noId } = text;
    expect(isCanvasElement(noId)).toBe(false);
    expect(isCanvasElement({ ...image, photo_id: "pho_1" })).toBe(false);
    expect(isCanvasElement({ ...image, asset_ref: undefined })).toBe(false);
    expect(isCanvasElement({ ...widget, block: { type: "TEXT", text: "x" } })).toBe(false);
    expect(isCanvasElement(null)).toBe(false);
  });

  it("rejects a widget without its minimum payload", () => {
    for (const block of [{ type: "VOCAB" }, { type: "QUESTIONS" }, { type: "DRAW_STEPS" }, { type: "PHOTO" }, { type: "CLIP" }]) {
      expect(isCanvasElement({ ...widget, block })).toBe(false);
    }
    expect(isCanvasElement({ ...widget, block: { type: "PHOTO", photo_id: "p1" } })).toBe(true);
    expect(isCanvasElement({ ...widget, block: { type: "CLIP", video_id: "v1" } })).toBe(true);
    expect(isCanvasElement({ ...widget, block: { type: "DRAW_STEPS", steps: [] } })).toBe(true);
    expect(isCanvasElement({ ...widget, block: { type: "QUESTIONS", items: [] } })).toBe(true);
  });

  it("rejects bad text, shape, video and rotation fields", () => {
    const { rotation: _r, ...noRotation } = text;
    for (const bad of [
      noRotation, { ...text, rotation: Number.NaN },
      { ...text, font: "COMIC" }, { ...text, align: "justify" }, { ...text, color: "red" }, { ...text, color: undefined },
      { ...text, bold: "yes" }, { ...text, italic: undefined }, { ...text, font_size: Number.NaN }, { ...text, font_size: undefined },
      { ...shape, shape: "BLOB" }, { ...shape, fill: undefined }, { ...shape, fill: "blue" }, { ...shape, stroke: "#12" },
      { ...shape, stroke_width: Number.NaN }, { ...shape, radius: undefined },
      { ...video, url: undefined }, { ...video, url: 5 },
    ]) expect(isCanvasElement(bad)).toBe(false);
    expect(isCanvasElement({ ...shape, fill: "none", stroke: "#AABBCC" })).toBe(true);
  });

  it("canvasOf returns the CANVAS block or null", () => {
    const block = canvas([text]);
    expect(canvasOf({ blocks: [{ type: "TEXT", text: "a" }, block] })).toBe(block);
    expect(canvasOf({ blocks: [{ type: "TEXT", text: "a" }] })).toBeNull();
    expect(canvasOf({})).toBeNull();
    expect(isCanvasBlock(block)).toBe(true);
  });

  it("slide block guard and layouts know FREE and CANVAS", () => {
    expect(isSlideBlock(canvas([text, shape]))).toBe(true);
    expect(isSlideBlock({ type: "CANVAS", background: "#FFFFFF" })).toBe(false);
    expect(isSlideBlock(canvas([{ ...text, x: Number.NaN }]))).toBe(false);
    expect(isSlideLayout("FREE")).toBe(true);
    expect(LAYOUT_LABELS.FREE).toBe("Tự do");
    expect(ADDABLE_BLOCKS).not.toContain("CANVAS");
    expect(blockToText(canvas([]) as SlideBlock)).toBeNull();
  });

  it("API parser accepts a FREE slide and rejects a non-finite element", () => {
    expect(isPresentationRevision(revision([canvas([text, shape, image, video, widget])]))).toBe(true);
    expect(isPresentationRevision(revision([canvas([{ ...text, y: Number.NaN }])]))).toBe(false);
  });
});

describe("CANVAS_FULL_NOTICE", () => {
  it("is one sentence naming the limit", () => {
    expect(CANVAS_FULL_NOTICE).toBe("Slide đã đủ 60 phần tử. Hãy xóa bớt trước khi thêm.");
  });
});
