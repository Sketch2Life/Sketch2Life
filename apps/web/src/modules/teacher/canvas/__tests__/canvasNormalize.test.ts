import { beforeEach, describe, expect, it } from "vitest";
import { clearEditorMemory, copyElementStyle, copyToClipboard, readClipboard, readElementStyle } from "../canvasEditorMemory";
import { duplicateElement } from "../canvasModel";
import { isCanvasElement, normalizeBlocks, normalizeElement, type CanvasElement, type CanvasImage, type CanvasShape, type CanvasText } from "../canvasTypes";
import { copySlides, readSlides, SLIDE_CLIPBOARD_KEY } from "../slideClipboard";

const box = { x: 10, y: 20, w: 300, h: 100, rotation: 15 };
const text: CanvasText = { id: "t", type: "TEXT", ...box, text: "Chào", font: "SANS", font_size: 32, bold: false, italic: false, align: "left", color: "#000000" };
const image: CanvasImage = { id: "i", type: "IMAGE", ...box, asset_ref: "upl_abc", alt_text: "" };
const shape: CanvasShape = { id: "s", type: "SHAPE", ...box, shape: "RECT", fill: "#CCCCCC", stroke: "none", stroke_width: 0, radius: 0 };
const styledText: CanvasText = {
  ...text, opacity: 0.5, font_family: "LORA", underline: true, strike: true, uppercase: true, letter_spacing: 3, line_height: 2, effect: "SHADOW", effect_color: "#112233",
};
const styledImage: CanvasImage = { ...image, opacity: 0.4, crop: { x: 0.7, y: 0, w: 0.3, h: 0.5 }, flip_x: true, flip_y: true, radius: 24, stroke: "#FF0000", stroke_width: 4 };

/** What the server sends for an element that uses none of the new options. */
const nullText = { ...text, opacity: null, font_family: null, underline: null, strike: null, uppercase: null, letter_spacing: null, line_height: null, effect: null, effect_color: null };
const nullImage = { ...image, photo_id: null, opacity: null, crop: null, flip_x: null, flip_y: null, radius: null, stroke: null, stroke_width: null };
const norm = (value: unknown) => normalizeElement(value as CanvasElement);
const json = (value: unknown) => JSON.stringify(norm(value));
const reversed = (value: object) => Object.fromEntries(Object.entries(value).reverse());

beforeEach(() => { clearEditorMemory(); window.localStorage.removeItem(SLIDE_CLIPBOARD_KEY); });

describe("normalizeElement (FEAT-121)", () => {
  it("writes null, omitted, default-valued and reordered elements the same way", () => {
    const defaults = { ...text, opacity: 1, underline: false, strike: false, uppercase: false, letter_spacing: 0, line_height: 1.25, font_family: "BE_VIETNAM_PRO" };
    for (const same of [nullText, defaults, reversed(nullText)]) expect(json(same)).toBe(json(text));
    const plain = { ...image, opacity: 1, crop: { x: 0, y: 0, w: 1, h: 1 }, flip_x: false, flip_y: false, radius: 0, stroke: "none", stroke_width: 0 };
    for (const same of [nullImage, plain, reversed(nullImage)]) expect(json(same)).toBe(json(image));
    expect(json({ ...shape, opacity: null })).toBe(json(shape));
    expect(json({ ...text, effect: "HIGHLIGHT", effect_color: "#fef08a" })).toBe(json({ ...text, effect: "HIGHLIGHT" }));
  });

  it("keeps every required field, the rotation, the alt text and the chosen options", () => {
    expect(norm(nullText)).toEqual(text);
    expect(norm(nullImage)).toEqual(image);
    expect(norm(shape)).toEqual(shape); // a shape's stroke "none", width 0 and radius 0 are required, not defaults
    expect(norm(styledText)).toEqual(styledText);
    expect(norm(styledImage)).toEqual(styledImage);
    expect(Object.values(norm(nullText))).not.toContain(null);
  });

  it("drops a new option of the wrong type or range, never the element", () => {
    const bad = {
      ...text, opacity: 2, font_family: "COMIC", underline: "yes", strike: 1, uppercase: {}, letter_spacing: 99, line_height: "2", effect: "GLOW", effect_color: "red",
    };
    expect(isCanvasElement(bad)).toBe(true);
    expect(norm(bad)).toEqual(text);
    for (const crop of [{ x: 0.5, y: 0, w: 0.6, h: 1 }, { x: 0, y: 0, w: 0.01, h: 1 }, { x: 0, y: 0, w: 1 }, "all"]) {
      expect(norm({ ...image, crop, flip_x: "1", radius: 201, stroke: "blue", stroke_width: 25 })).toEqual(image);
    }
  });

  it("leaves other blocks alone and cleans canvas blocks", () => {
    const blocks = normalizeBlocks([{ type: "TEXT", text: "a" }, { type: "CANVAS", background: "#FFFFFF", elements: [nullText as unknown as CanvasElement] }]);
    expect(blocks).toEqual([{ type: "TEXT", text: "a" }, { type: "CANVAS", background: "#FFFFFF", elements: [text] }]);
  });
});

describe("the new options survive copying", () => {
  it("element duplicate and element clipboard", () => {
    const copy = duplicateElement({ type: "CANVAS", background: "#FFFFFF", elements: [styledImage] }, "i");
    expect(copy.canvas.elements[1]).toMatchObject({ crop: styledImage.crop, flip_x: true, radius: 24, stroke: "#FF0000", opacity: 0.4 });
    copyToClipboard([styledText, styledImage]);
    expect(readClipboard()!.elements).toEqual([styledText, styledImage]);
    copyToClipboard([nullText as unknown as CanvasElement]);
    expect(readClipboard()!.elements).toEqual([text]);
  });

  it("slide copy and paste", () => {
    expect(copySlides([{ type: "CANVAS", background: "#FFFFFF", elements: [styledText, styledImage] }]).ok).toBe(true);
    const read = readSlides();
    expect(read.ok && read.slides[0].elements.map(({ id: _id, ...rest }) => rest)).toEqual([styledText, styledImage].map(({ id: _id, ...rest }) => rest));
  });

  it("copy style carries every option, and switches off the ones the source does not use", () => {
    copyElementStyle(styledText);
    const pasted = norm({ ...text, id: "other", ...readElementStyle() });
    expect(pasted).toEqual({ ...styledText, id: "other" });
    copyElementStyle(text);
    expect(norm({ ...styledText, ...readElementStyle() })).toEqual(text);
    copyElementStyle({ ...shape, opacity: 0.3 });
    expect(norm({ ...shape, ...readElementStyle() })).toEqual({ ...shape, opacity: 0.3 });
  });
});
