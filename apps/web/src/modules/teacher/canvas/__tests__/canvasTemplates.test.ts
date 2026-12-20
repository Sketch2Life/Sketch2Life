import { describe, expect, it } from "vitest";
import { CANVAS_TEMPLATES } from "../canvasTemplates";
import { isCanvasBlock, isCanvasElement, MAX_ELEMENTS } from "../canvasTypes";

const HEX = /^#[0-9A-Fa-f]{6}$/;
const within = (v: number, lo: number, hi: number) => v >= lo && v <= hi;
const lum = (hex: string) => {
  const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
};
const contrast = (a: string, b: string) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };

describe("CANVAS_TEMPLATES", () => {
  it("has the ten required templates in order", () => {
    expect(CANVAS_TEMPLATES.map((t) => t.id)).toEqual(["blank", "title", "title-photo", "two-columns", "big-picture", "observe", "steps", "vocab-cards", "question", "safety"]);
    expect(CANVAS_TEMPLATES.find((t) => t.id === "blank")!.name).toBe("Trống");
  });

  for (const template of CANVAS_TEMPLATES) {
    describe(template.id, () => {
      const block = template.build();
      it("is a valid canvas inside backend limits", () => {
        expect(isCanvasBlock(block)).toBe(true);
        expect(block.background).toMatch(HEX);
        expect(block.elements.length).toBeLessThanOrEqual(MAX_ELEMENTS);
        expect(new Set(block.elements.map((e) => e.id)).size).toBe(block.elements.length);
        for (const el of block.elements) {
          expect(isCanvasElement(el)).toBe(true);
          expect(within(el.x, -1280, 2560) && within(el.y, -1280, 2560)).toBe(true);
          expect(el.w > 0 && el.w <= 2560 && el.h > 0 && el.h <= 2560).toBe(true);
          // stays on the stage
          expect(el.x >= 0 && el.y >= 0 && el.x + el.w <= 1280 && el.y + el.h <= 720).toBe(true);
          if (el.type === "TEXT") {
            expect(el.text.length).toBeLessThanOrEqual(600);
            expect(within(el.font_size, 8, 200)).toBe(true);
            expect(el.color).toMatch(HEX);
          }
          if (el.type === "SHAPE") {
            expect(within(el.stroke_width, 0, 24) && within(el.radius, 0, 200)).toBe(true);
            for (const c of [el.fill, el.stroke]) expect(c === "none" || HEX.test(c)).toBe(true);
          }
          expect(el.type === "IMAGE" || el.type === "VIDEO" || el.type === "WIDGET").toBe(false);
        }
      });

      it("fits text in its box (rough) and keeps it readable", () => {
        for (const el of block.elements) {
          if (el.type !== "TEXT") continue;
          const perLine = Math.max(1, Math.floor(el.w / (el.font_size * 0.6)));
          const lines = Math.ceil(el.text.length / perLine);
          expect(lines * el.font_size * 1.25).toBeLessThanOrEqual(el.h);
        }
        // contrast against the shape under the text, else the background
        block.elements.forEach((el, i) => {
          if (el.type !== "TEXT") return;
          let bg = block.background;
          for (let j = 0; j < i; j++) {
            const s = block.elements[j];
            if (s.type === "SHAPE" && s.fill !== "none" && s.x <= el.x && s.y <= el.y && s.x + s.w >= el.x + el.w && s.y + s.h >= el.y + el.h) bg = s.fill;
          }
          expect(contrast(el.color, bg)).toBeGreaterThanOrEqual(4.5);
        });
      });

      it("gives fresh ids on every build", () => {
        const other = template.build();
        const ids = new Set(block.elements.map((e) => e.id));
        expect(other.elements.some((e) => ids.has(e.id))).toBe(false);
        expect(other.elements.length).toBe(block.elements.length);
      });
    });
  }
});
