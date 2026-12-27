import { describe, expect, it } from "vitest";
import { MAX_ELEMENTS, type CanvasElement, type CanvasShape, type CanvasText } from "../canvasTypes";
import {
  alignElements, arrangeElements, canPasteInto, centerOnPage, copyElements, distributeElements, elementsInRect,
  moveElementsBy, pasteElements, pruneSelection, removeElements, selectionBounds, transformElements,
} from "../canvasModel";

const rect = (id: string, x: number, y: number, w = 100, h = 50, rotation = 0): CanvasShape => ({
  id, type: "SHAPE", shape: "RECT", x, y, w, h, rotation, fill: "#CCCCCC", stroke: "none", stroke_width: 0, radius: 0,
});
const text = (id: string, extra: Partial<CanvasText> = {}): CanvasText => ({
  id, type: "TEXT", x: 10, y: 10, w: 200, h: 60, rotation: 0, text: "Hôm nay", font: "SANS", font_size: 40, bold: false, italic: false, align: "left", color: "#1F2937", ...extra,
});
const ids = (els: CanvasElement[]) => els.map((e) => e.id);
const byId = (els: CanvasElement[], id: string) => els.find((e) => e.id === id)!;
const many = (n: number) => Array.from({ length: n }, (_, i) => rect(`s${i}`, i, i));

describe("alignElements", () => {
  const els = [rect("a", 100, 100, 100, 50), rect("b", 300, 200, 200, 100), rect("c", 50, 400, 50, 50)];

  it("aligns to the selection's edges and centres", () => {
    const left = alignElements(els, ["a", "b"], "left", "selection");
    expect(byId(left, "a").x).toBe(100);
    expect(byId(left, "b").x).toBe(100);
    expect(byId(left, "c")).toBe(els[2]);
    const right = alignElements(els, ["a", "b"], "right", "selection");
    expect(byId(right, "a").x).toBe(400);
    expect(byId(right, "b").x).toBe(300);
    const cx = alignElements(els, ["a", "b"], "centerX", "selection");
    expect(byId(cx, "a").x + 50).toBe(300);
    expect(byId(cx, "b").x + 100).toBe(300);
    const top = alignElements(els, ["a", "b"], "top", "selection");
    expect(byId(top, "b").y).toBe(100);
    const bottom = alignElements(els, ["a", "b"], "bottom", "selection");
    expect(byId(bottom, "a").y).toBe(250);
    const cy = alignElements(els, ["a", "b"], "centerY", "selection");
    expect(byId(cy, "a").y + 25).toBe(200);
  });

  it("aligns one element to the page", () => {
    expect(byId(alignElements(els, ["a"], "left", "page"), "a").x).toBe(0);
    expect(byId(alignElements(els, ["a"], "right", "page"), "a").x).toBe(1180);
    expect(byId(alignElements(els, ["a"], "centerX", "page"), "a").x).toBe(590);
    expect(byId(alignElements(els, ["a"], "top", "page"), "a").y).toBe(0);
    expect(byId(alignElements(els, ["a"], "centerY", "page"), "a").y).toBe(335);
    expect(byId(alignElements(els, ["a"], "bottom", "page"), "a").y).toBe(670);
  });

  it("uses the unrotated box of a rotated element", () => {
    const turned = [rect("r", 300, 300, 200, 50, 45), rect("a", 100, 100, 100, 50)];
    const out = alignElements(turned, ["r", "a"], "left", "selection");
    expect(byId(out, "r").x).toBe(100);
    expect(byId(out, "r").rotation).toBe(45);
    expect(byId(alignElements(turned, ["r"], "left", "page"), "r").x).toBe(0);
  });

  it("leaves the input alone and ignores unknown ids", () => {
    const out = alignElements(els, ["a", "zz"], "left", "page");
    expect(els[0].x).toBe(100);
    expect(byId(out, "a").x).toBe(0);
    expect(alignElements(els, [], "left", "selection")).toEqual(els);
  });
});

describe("distributeElements", () => {
  it("spaces three or more elements evenly between the outer two", () => {
    const els = [rect("a", 0, 0, 100), rect("c", 500, 0, 100), rect("b", 120, 0, 100)];
    const out = distributeElements(els, ["a", "b", "c"], "x");
    expect(byId(out, "a").x).toBe(0);
    expect(byId(out, "c").x).toBe(500);
    expect(byId(out, "b").x).toBe(250);
    const ys = [rect("a", 0, 0, 10, 20), rect("b", 0, 30, 10, 20), rect("c", 0, 200, 10, 20)];
    expect(byId(distributeElements(ys, ["a", "b", "c"], "y"), "b").y).toBe(100);
  });

  it("is a no-op with two elements", () => {
    const els = [rect("a", 0, 0), rect("b", 500, 0)];
    expect(distributeElements(els, ["a", "b"], "x")).toBe(els);
  });
});

describe("arrangeElements (array order is stacking order)", () => {
  const els = ["a", "b", "c", "d"].map((id, i) => rect(id, i, i));
  it("moves one step and to the ends", () => {
    expect(ids(arrangeElements(els, ["b"], "forward"))).toEqual(["a", "c", "b", "d"]);
    expect(ids(arrangeElements(els, ["c"], "backward"))).toEqual(["a", "c", "b", "d"]);
    expect(ids(arrangeElements(els, ["a", "c"], "front"))).toEqual(["b", "d", "a", "c"]);
    expect(ids(arrangeElements(els, ["b", "d"], "back"))).toEqual(["b", "d", "a", "c"]);
    expect(ids(arrangeElements(els, ["a", "b"], "forward"))).toEqual(["c", "a", "b", "d"]);
  });
  it("does nothing at the ends", () => {
    expect(arrangeElements(els, ["d"], "forward")).toBe(els);
    expect(arrangeElements(els, ["a"], "backward")).toBe(els);
    expect(arrangeElements(els, ["c", "d"], "front")).toBe(els);
    expect(arrangeElements(els, ["a", "b"], "back")).toBe(els);
    expect(arrangeElements(els, ["c", "d"], "forward")).toBe(els);
    expect(arrangeElements(els, [], "front")).toBe(els);
  });
});

describe("copy and paste", () => {
  it("copyElements deep-clones in stacking order", () => {
    const els = [text("t"), rect("a", 0, 0), rect("b", 5, 5)];
    const copied = copyElements(els, ["b", "t"]);
    expect(ids(copied)).toEqual(["t", "b"]);
    expect(copied[0]).not.toBe(els[0]);
    (copied[0] as CanvasText).text = "changed";
    expect((els[0] as CanvasText).text).toBe("Hôm nay");
  });

  it("pasteElements gives fresh unique ids, keeps size and offsets position", () => {
    const existing = [rect("a", 100, 100)];
    const clip = copyElements(existing, ["a"]);
    const first = pasteElements(existing, clip, 16);
    expect(first.elements).toHaveLength(2);
    const copy = byId(first.elements, first.ids[0]);
    expect(copy.id).not.toBe("a");
    expect(copy).toMatchObject({ x: 116, y: 116, w: 100, h: 50 });
    const second = pasteElements(first.elements, clip, 32);
    expect(new Set(ids(second.elements)).size).toBe(3);
    expect(byId(second.elements, second.ids[0]).x).toBe(132);
    expect(existing).toHaveLength(1);
  });

  it("pasting the same clipboard twice into one paste never repeats an id", () => {
    const clip = [rect("a", 0, 0), rect("a2", 0, 0)];
    const out = pasteElements([], [...clip, ...clip], 0);
    expect(new Set(out.ids).size).toBe(4);
  });

  it("clamps the offset position to the allowed range", () => {
    const out = pasteElements([], [rect("a", 2550, -1275)], 16);
    expect(out.elements[0]).toMatchObject({ x: 2560, y: -1259 });
  });

  it("refuses to pass 60 elements and changes nothing", () => {
    expect(() => pasteElements(many(59), [rect("x", 0, 0), rect("y", 0, 0)], 16)).toThrow("CANVAS_FULL");
    expect(pasteElements(many(59), [rect("x", 0, 0)], 16).elements).toHaveLength(MAX_ELEMENTS);
    expect(() => pasteElements(many(60), [rect("x", 0, 0)], 16)).toThrow("CANVAS_FULL");
  });

  it("an empty clipboard pastes nothing", () => {
    const existing = [rect("a", 0, 0)];
    expect(pasteElements(existing, [], 16)).toEqual({ elements: existing, ids: [] });
  });
});

describe("remove, move, bounds, marquee", () => {
  it("removeElements drops every listed id", () => {
    expect(ids(removeElements([rect("a", 0, 0), rect("b", 0, 0), rect("c", 0, 0)], ["a", "c"]))).toEqual(["b"]);
  });

  it("moveElementsBy moves the listed ids only and clamps", () => {
    const els = [rect("a", 0, 0), rect("b", 2550, 10)];
    const out = moveElementsBy(els, ["a", "b"], 20, -5);
    expect(byId(out, "a")).toMatchObject({ x: 20, y: -5 });
    expect(byId(out, "b")).toMatchObject({ x: 2560, y: 5 });
    expect(moveElementsBy(els, ["a"], 1, 0)[1]).toBe(els[1]);
  });

  it("selectionBounds is the union of unrotated boxes", () => {
    expect(selectionBounds([rect("a", 10, 20, 100, 50), rect("b", 200, 0, 10, 10)], ["a", "b"])).toEqual({ x: 10, y: 0, w: 200, h: 70 });
    expect(selectionBounds([rect("a", 0, 0)], [])).toBeNull();
  });

  it("centerOnPage moves the group as one", () => {
    const out = centerOnPage([rect("a", 0, 0, 100, 100), rect("b", 200, 0, 100, 100)], ["a", "b"]);
    expect(byId(out, "a")).toMatchObject({ x: 490, y: 310 });
    expect(byId(out, "b")).toMatchObject({ x: 690, y: 310 });
  });

  it("elementsInRect selects only intersecting elements (rotated ones by their turned outline)", () => {
    const els = [rect("in", 100, 100), rect("out", 600, 600), rect("edge", 290, 100), rect("turned", 400, 100, 200, 10, 90)];
    expect(elementsInRect(els, { x: 50, y: 50, w: 250, h: 100 })).toEqual(["in", "edge"]);
    // Turned 90° about its centre (500, 105), the 200×10 bar spans y 5..205 and x 495..505.
    expect(elementsInRect(els, { x: 490, y: 180, w: 20, h: 20 })).toEqual(["turned"]);
    expect(elementsInRect(els, { x: 420, y: 100, w: 20, h: 10 })).toEqual([]);
  });

  it("pruneSelection drops vanished ids and keeps the same array when nothing vanished", () => {
    const els = [rect("a", 0, 0), rect("b", 0, 0)];
    const sel = ["a", "b"];
    expect(pruneSelection(sel, els)).toBe(sel);
    expect(pruneSelection(["a", "gone"], els)).toEqual(["a"]);
  });
});

describe("transformElements", () => {
  it("writes each box in one pass and scales a text's font with its own factor, rounded and in range", () => {
    const els = [text("t"), rect("r", 0, 0), text("big", { font_size: 150 })];
    const out = transformElements(els, [
      { id: "t", box: { x: 5, y: 6, w: 300, h: 90, rotation: 10 }, scale: 1.5 },
      { id: "r", box: { x: 1, y: 2, w: 150, h: 75, rotation: 370 }, scale: 1.5 },
      { id: "big", box: { x: 0, y: 0, w: 600, h: 180, rotation: 0 }, scale: 3 },
    ]);
    expect(byId(out, "t")).toMatchObject({ x: 5, y: 6, w: 300, h: 90, rotation: 10, font_size: 60 });
    expect(byId(out, "r")).toMatchObject({ w: 150, h: 75, rotation: 10 });
    expect((byId(out, "big") as CanvasText).font_size).toBe(200);
    const odd = transformElements([text("t", { font_size: 33 })], [{ id: "t", box: { x: 0, y: 0, w: 10, h: 10, rotation: 0 }, scale: 0.1 }]);
    expect((odd[0] as CanvasText).font_size).toBe(8);
  });
});

describe("canPasteInto", () => {
  it("allows a free slide only", () => {
    expect(canPasteInto({ layout: "FREE", blocks: [{ type: "CANVAS", background: "#FFFFFF", elements: [] }] as never })).toBe(true);
    expect(canPasteInto({ blocks: [{ type: "CANVAS", background: "#FFFFFF", elements: [] }] as never })).toBe(true);
    expect(canPasteInto({ layout: "VOCAB", blocks: [{ type: "VOCAB", items: [] }] as never })).toBe(false);
    expect(canPasteInto({ blocks: [{ type: "VOCAB", items: [] }] as never })).toBe(false);
    expect(canPasteInto({ layout: "TITLE_BODY" })).toBe(false);
  });
});
