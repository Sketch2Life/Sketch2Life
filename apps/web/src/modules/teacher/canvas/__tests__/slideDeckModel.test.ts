import { describe, expect, it } from "vitest";
import type { PresentationRevision } from "../../../../shared/api/teacherPresentationApi";
import type { CanvasBlock } from "../canvasTypes";
import { duplicateSlideContent } from "../slideDeckModel";

type Slide = PresentationRevision["slides"][number];
const canvas: CanvasBlock = {
  type: "CANVAS",
  background: "#FFFFFF",
  elements: [{ id: "e1", type: "TEXT", x: 10, y: 10, w: 200, h: 80, rotation: 0, text: "Chào", font: "SANS", font_size: 32, bold: false, italic: false, align: "left", color: "#000000" }],
};

const slide = (n: number, extra: Partial<Slide> = {}) => ({ slide_id: `s${n}`, position: n, title: `Tiêu đề ${n}`, body_text: "", media: null, media_state: null, ...extra }) satisfies Slide;
describe("duplicateSlideContent", () => {
  it("gives a FREE slide fresh element ids and a deep copy", () => {
    const original = slide(3, { layout: "FREE", blocks: [canvas] }) as unknown as { blocks: CanvasBlock[] };
    const copy = duplicateSlideContent(original as never, "local-x") as unknown as { slide_id: string; blocks: CanvasBlock[] };
    expect(copy.slide_id).toBe("local-x");
    expect(copy.blocks[0].elements[0].id).not.toBe("e1");
    expect(copy.blocks[0].elements[0]).toMatchObject({ text: "Chào", x: 10 });
    copy.blocks[0].elements[0].x = 999;
    expect(original.blocks[0].elements[0].x).toBe(10);
    expect(canvas.elements[0].id).toBe("e1");
  });

  it("deep-copies legacy slides and drops media", () => {
    const block = { type: "TEXT" as const, text: "a" };
    const original = slide(1, {
      blocks: [block],
      media: { kind: "IMAGE", asset_ref: "upl_test", alt_text: "Ảnh", media_type: "image/png", width: 32, height: 32, placement: "FULL" },
    });
    const copy = duplicateSlideContent(original, "local-y") as unknown as { blocks: { text: string }[]; media: unknown };
    expect(copy.media).toBeNull();
    copy.blocks[0].text = "changed";
    expect(block.text).toBe("a");
  });
});
