import { describe, expect, it } from "vitest";
import { MAX_ELEMENTS, STAGE_H, STAGE_W, type CanvasBlock } from "../canvasTypes";
import {
  addElement, clampBox, duplicateElement, fitStage, newId, newImage, newShape, newText, newVideo, newWidget,
  removeElement, reorder, snapBox, updateElement,
} from "../canvasModel";

const empty = (): CanvasBlock => ({ type: "CANVAS", background: "#FFFFFF", elements: [] });
const withShapes = (n: number): CanvasBlock => {
  let c = empty();
  for (let i = 0; i < n; i++) c = addElement(c, { ...newShape("RECT"), id: `s${i}` });
  return c;
};
const ids = (c: CanvasBlock) => c.elements.map((e) => e.id);

describe("canvasModel", () => {
  it("addElement refuses the 61st element", () => {
    const full = withShapes(MAX_ELEMENTS);
    expect(full.elements).toHaveLength(60);
    expect(() => addElement(full, newShape("ELLIPSE"))).toThrow("CANVAS_FULL");
    expect(full.elements).toHaveLength(60);
  });

  it("duplicate offsets and appends on top", () => {
    const c = withShapes(3);
    const src = c.elements[0];
    const out = duplicateElement(c, "s0");
    expect(out.canvas.elements).toHaveLength(4);
    const copy = out.canvas.elements[3];
    expect(copy.id).toBe(out.id);
    expect(copy.id).not.toBe(src.id);
    expect(copy.x).toBe(src.x + 24);
    expect(copy.y).toBe(src.y + 24);
    expect(c.elements).toHaveLength(3);
    expect(duplicateElement(c, "nope").canvas).toBe(c);
    expect(() => duplicateElement(withShapes(MAX_ELEMENTS), "s0")).toThrow("CANVAS_FULL");
  });

  it("reorder FRONT then BACK", () => {
    const c = withShapes(3);
    const front = reorder(c, "s0", "FRONT");
    expect(ids(front)).toEqual(["s1", "s2", "s0"]);
    expect(ids(reorder(front, "s0", "BACK"))).toEqual(["s0", "s1", "s2"]);
    expect(ids(reorder(c, "s0", "FORWARD"))).toEqual(["s1", "s0", "s2"]);
    expect(ids(reorder(c, "s2", "BACKWARD"))).toEqual(["s0", "s2", "s1"]);
    expect(ids(reorder(c, "s2", "FORWARD"))).toEqual(["s0", "s1", "s2"]);
    expect(ids(reorder(c, "s0", "BACKWARD"))).toEqual(["s0", "s1", "s2"]);
    expect(ids(reorder(c, "zzz", "FRONT"))).toEqual(["s0", "s1", "s2"]);
  });

  it("update and remove leave the input untouched", () => {
    const c = withShapes(2);
    const u = updateElement(c, "s1", { x: 5, id: "hack" } as never);
    expect(u.elements[1].x).toBe(5);
    expect(u.elements[1].id).toBe("s1");
    expect(c.elements[1].x).not.toBe(5);
    expect(ids(removeElement(c, "s0"))).toEqual(["s1"]);
    expect(removeElement(c, "none").elements).toHaveLength(2);
  });

  it("clampBox keeps a minimum size and bounds", () => {
    expect(clampBox({ x: 0, y: 0, w: -50, h: 0, rotation: 0 })).toMatchObject({ w: 8, h: 8 });
    expect(clampBox({ x: -9999, y: 99999, w: 100, h: 100, rotation: 0 })).toMatchObject({ x: -1280, y: 2560 });
    expect(clampBox({ x: Number.NaN, y: 3, w: Number.NaN, h: 20, rotation: Number.NaN })).toEqual({ x: 0, y: 3, w: 8, h: 20, rotation: 0 });
  });

  it("rotation wraps to -180..180", () => {
    const r = (rotation: number) => clampBox({ x: 0, y: 0, w: 10, h: 10, rotation }).rotation;
    expect(r(190)).toBe(-170);
    expect(r(-190)).toBe(170);
    expect(r(720)).toBe(0);
    expect(r(370)).toBe(10);
    expect(r(180)).toBe(-180);
  });

  it("snapBox snaps to the stage centre within the threshold and not beyond", () => {
    const near = snapBox({ x: 640 - 50 + 5, y: 100, w: 100, h: 50 }, []);
    expect(near.x).toBe(590);
    expect(near.guides.vertical).toContain(640);
    const far = snapBox({ x: 640 - 50 + 20, y: 100, w: 100, h: 50 }, []);
    expect(far.x).toBe(610);
    expect(far.guides.vertical).toEqual([]);
    const mid = snapBox({ x: 100, y: 360 - 25 - 7, w: 100, h: 50 }, []);
    expect(mid.y).toBe(335);
    expect(mid.guides.horizontal).toContain(360);
  });

  it("snapBox snaps to another element's edge and reports the guide", () => {
    const other = { x: 400, y: 200, w: 100, h: 100 };
    const out = snapBox({ x: 503, y: 500, w: 60, h: 40 }, [other]);
    expect(out.x).toBe(500);
    expect(out.guides.vertical).toContain(500);
    const edge = snapBox({ x: 100, y: 205, w: 60, h: 40 }, [other]);
    expect(edge.y).toBe(200);
    expect(edge.guides.horizontal).toContain(200);
  });

  it("fitStage letterboxes a tall container", () => {
    const f = fitStage({ w: 640, h: 720 });
    expect(f.scale).toBeCloseTo(0.5);
    expect(f.offsetX).toBeCloseTo(0);
    expect(f.offsetY).toBeCloseTo((720 - 360) / 2);
    expect(fitStage({ w: 0, h: 0 }).scale).toBeGreaterThan(0);
  });

  it("fitStage fills a 16:9 container", () => {
    expect(fitStage({ w: 640, h: 360 })).toEqual({ scale: 0.5, offsetX: 0, offsetY: 0 });
  });

  it("newText has an id and fits the stage", () => {
    const t = newText();
    expect(t.id).toMatch(/^[A-Za-z0-9-]{1,36}$/);
    expect(t).toMatchObject({ type: "TEXT", text: "Gõ nội dung", font_size: 28, bold: false, color: "#1F2937", font: "SANS", w: 560, h: 48, rotation: 0 });
    expect(t.x).toBe((STAGE_W - 560) / 2);
    expect(t.y).toBe((STAGE_H - 48) / 2);
    expect(t.x + t.w).toBeLessThanOrEqual(STAGE_W);
    expect(newText({ x: 10, y: 20 })).toMatchObject({ x: -270, y: -4 });
    expect(newId()).not.toBe(newId());
  });

  it("creators produce valid element shapes", () => {
    expect(newShape("LINE")).toMatchObject({ type: "SHAPE", shape: "LINE", fill: "none" });
    expect(newShape("RECT")).toMatchObject({ fill: "#CCCCCC", rotation: 0 });
    const img = newImage({ photo_id: "p1" }, "mô tả", 2);
    expect(img).toMatchObject({ type: "IMAGE", photo_id: "p1", alt_text: "mô tả" });
    expect(img.w / img.h).toBeCloseTo(2);
    expect(img.x + img.w).toBeLessThanOrEqual(STAGE_W);
    expect(newImage({ asset_ref: "upl_1" }, "", 0).h).toBeGreaterThan(0);
    expect("photo_id" in newImage({ asset_ref: "upl_1" }, "", 1)).toBe(false);
    expect(newVideo("https://youtu.be/x")).toMatchObject({ type: "VIDEO", url: "https://youtu.be/x" });
    const w = newWidget({ type: "VOCAB", items: [] } as never);
    expect(w).toMatchObject({ type: "WIDGET", rotation: 0 });
  });

  it("clampBox caps width and height", () => {
    const b = clampBox({ x: 0, y: 0, w: 9999, h: 9999, rotation: 0 });
    expect(b.w).toBe(2560);
    expect(b.h).toBe(2560);
  });

  it("updateElement clamps every field it can corrupt", () => {
    let c = addElement(addElement(empty(), { ...newText(), id: "t" }), { ...newShape("RECT"), id: "s" });
    const other = c.elements[0];
    c = updateElement(c, "s", { stroke_width: 99, radius: 999, w: 0, h: 99999, x: 99999, y: -99999, rotation: 720 } as never);
    const s = c.elements[1] as ReturnType<typeof newShape>;
    expect(s).toMatchObject({ stroke_width: 24, radius: 200, w: 8, h: 2560, x: 2560, y: -1280 });
    expect(s.rotation).toBeGreaterThanOrEqual(-180);
    expect(s.rotation).toBeLessThanOrEqual(180);
    expect(c.elements[0]).toBe(other);
    c = updateElement(c, "t", { font_size: 500 } as never);
    expect((c.elements[0] as ReturnType<typeof newText>).font_size).toBe(200);
    c = updateElement(c, "t", { font_size: 1 } as never);
    expect((c.elements[0] as ReturnType<typeof newText>).font_size).toBe(8);
    expect(c.elements[1].id).toBe("s");
  });

  it("duplicate and factories never emit out-of-range positions", () => {
    let c = addElement(empty(), { ...newShape("RECT"), id: "edge", x: 2560, y: 2560 });
    const d = duplicateElement(c, "edge").canvas.elements[1];
    expect(d.x).toBe(2560);
    expect(d.y).toBe(2560);
    expect(newText({ x: 99999, y: -99999 })).toMatchObject({ x: 2560, y: -1280 });
    expect(newText({ x: Number.NaN, y: 5 }).x).toBe(0);
  });

  it("updateElement pins id and type", () => {
    const c = addElement(empty(), { ...newText(), id: "t" });
    const u = updateElement(c, "t", { type: "SHAPE", id: "x" } as never).elements[0] as unknown as Record<string, unknown>;
    expect(u.type).toBe("TEXT");
    expect(u.id).toBe("t");
    expect(u.text).toBe("Gõ nội dung");
    expect("stroke_width" in u).toBe(false);
    expect("radius" in u).toBe(false);
  });

  it("infinite values clamp to the bounds", () => {
    const b = clampBox({ x: -Infinity, y: Infinity, w: Infinity, h: -Infinity, rotation: Infinity });
    expect(b).toEqual({ x: -1280, y: 2560, w: 2560, h: 8, rotation: 0 });
  });

  it("non-numeric input never produces NaN", () => {
    expect(clampBox({ x: 0, y: 0, w: undefined as never, h: null as never, rotation: "a" as never })).toEqual({ x: 0, y: 0, w: 8, h: 8, rotation: 0 });
    let c = addElement(empty(), { ...newText(), id: "t" });
    c = updateElement(c, "t", { font_size: undefined, w: undefined, x: undefined } as never);
    const t = c.elements[0] as ReturnType<typeof newText>;
    expect(t.font_size).toBeGreaterThanOrEqual(8);
    expect(t.font_size).toBeLessThanOrEqual(200);
    for (const v of [t.w, t.x, t.y, t.h]) expect(Number.isFinite(v)).toBe(true);
    const s = updateElement(addElement(empty(), { ...newShape("RECT"), id: "s" }), "s", { stroke_width: undefined, radius: undefined } as never).elements[0] as ReturnType<typeof newShape>;
    expect(Number.isFinite(s.stroke_width) && Number.isFinite(s.radius)).toBe(true);
    for (const c2 of [{ w: Infinity, h: Infinity }, { w: undefined as never, h: 300 }, { w: -5, h: 0 }]) {
      const f = fitStage(c2);
      expect(Number.isFinite(f.scale) && f.scale > 0).toBe(true);
      expect(Number.isFinite(f.offsetX) && Number.isFinite(f.offsetY)).toBe(true);
    }
  });
});
