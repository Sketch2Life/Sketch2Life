import { describe, expect, it } from "vitest";
import { blocksToCanvas, canConvert } from "../blocksToCanvas";

describe("blocksToCanvas", () => {
  it("keeps title, words and a circled photo as separate movable elements", () => {
    const { elements } = blocksToCanvas({
      title: "Thân cá", body_text: "", layout: "PHOTO_TEXT",
      blocks: [
        { type: "PHOTO", photo_id: "p1", aspect: 1, marks: [{ x: 0.1, y: 0.2, w: 0.5, h: 0.4, label: "Thân", color: "blue" }] },
        { type: "BULLETS", items: ["Vẽ hình bầu dục", ""] },
      ],
    });
    expect(elements.map((el) => el.type)).toEqual(["TEXT", "TEXT", "IMAGE", "SHAPE", "TEXT"]);
    expect(elements[1]).toMatchObject({ text: "• Vẽ hình bầu dục" });
    expect(elements[3]).toMatchObject({ shape: "ELLIPSE", fill: "none", stroke: "#2F6FD6" });
    for (const el of elements) expect(el.x + el.w).toBeLessThanOrEqual(1280);
  });

  it("keeps drawing steps as a tool, and body text when there is no text block", () => {
    const { elements } = blocksToCanvas({ title: "Vẽ", body_text: "Cùng vẽ", layout: "DRAW_STEPS", blocks: [{ type: "DRAW_STEPS", steps: [{ text: "", strokes: [] }] }] });
    expect(elements.map((el) => el.type)).toEqual(["TEXT", "TEXT", "WIDGET"]);
  });

  it("leaves a slide with a catalogue drawing alone", () => {
    expect(canConvert({ title: "", body_text: "", layout: "TEXT", media: { kind: "SVG_CATALOG" } })).toBe(false);
    expect(canConvert({ title: "", body_text: "", layout: "FREE" })).toBe(false);
  });
});
