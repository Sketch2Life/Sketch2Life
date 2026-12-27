import { beforeEach, describe, expect, it, vi } from "vitest";
import { newShape, newText } from "../canvasModel";
import type { CanvasBlock, CanvasText } from "../canvasTypes";
import { fitTexts, textHeight } from "../textFit";

// jsdom has no canvas: every glyph is 10 px wide, so wrapping is Konva's own and the numbers are exact.
beforeEach(() => {
  const known: Record<string, unknown> = {
    measureText: (s: string) => ({ width: s.length * 10, fontBoundingBoxAscent: 8, fontBoundingBoxDescent: 2 }),
    getImageData: () => ({ data: new Uint8ClampedArray(4) }),
  };
  const context = new Proxy(known, { get: (target, key: string) => target[key] ?? (() => {}), set: () => true });
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(context as unknown as CanvasRenderingContext2D);
});

const t = (patch: Partial<CanvasText> = {}): CanvasText => ({ ...newText(), id: "t", text: "aaaa bbbb cccc", w: 100, h: 50, font_size: 40, ...patch });
const block = (...elements: CanvasBlock["elements"]): CanvasBlock => ({ type: "CANVAS", background: "#FFFFFF", elements });
const heightAfter = (before: CanvasText, after: CanvasText) => (fitTexts(block(before), block(after)).elements[0] as CanvasText).h;

describe("text fitting", () => {
  it("measures the word-wrapped height, with letter spacing, line height and capitals", () => {
    expect(textHeight(t())).toBe(100); // "aaaa bbbb" (90) + "cccc"
    expect(textHeight(t({ line_height: 2 }))).toBe(160);
    expect(textHeight(t({ letter_spacing: 5 }))).toBe(150); // no two words share a line
  });

  it.each([
    ["font", { font_family: "LORA" as const }], ["size", { font_size: 48 }], ["bold", { bold: true }], ["italic", { italic: true }],
    ["letter spacing", { letter_spacing: 5 }], ["line height", { line_height: 2 }], ["capitals", { uppercase: true }],
    ["the text", { text: "aaaa bbbb cccc dddd" }], ["a narrower box", { w: 90 }],
  ])("grows the box when %s changes", (_what, patch) => {
    const after = t(patch);
    expect(heightAfter(t(), after)).toBe(textHeight(after));
    expect(textHeight(after)).toBeGreaterThan(50);
  });

  it("never shrinks, keeps the width, and leaves untouched or merely moved texts alone", () => {
    expect(heightAfter(t({ h: 400 }), t({ h: 400, font_size: 20 }))).toBe(400);
    expect(fitTexts(block(t()), block(t({ font_size: 48 }))).elements[0].w).toBe(100);
    const old = t({ id: "old" });
    const moved = block({ ...old, x: 3, color: "#000000" }, newShape("RECT"));
    expect(fitTexts(block(old), moved)).toBe(moved);
    const wider = block({ ...old, w: 200 });
    expect(fitTexts(block(old), wider)).toBe(wider);
  });
});
