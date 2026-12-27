import { describe, expect, it } from "vitest";
import { applyCrop, dragHandle, movePicture, startCrop, uncrop } from "../cropGeometry";
import type { CanvasImage } from "../canvasTypes";

const image = (patch: Partial<CanvasImage> = {}): CanvasImage => ({ id: "i", type: "IMAGE", x: 100, y: 100, w: 400, h: 200, rotation: 0, photo_id: "p", alt_text: "", ...patch });

/** Where on the stage the source point (u, v) of the picture (fractions) is drawn. */
function onStage(el: CanvasImage, u: number, v: number) {
  const c = el.crop ?? { x: 0, y: 0, w: 1, h: 1 };
  const fx = (u - c.x) / c.w, fy = (v - c.y) / c.h;
  const lx = (el.flip_x ? 1 - fx : fx) * el.w - el.w / 2, ly = (el.flip_y ? 1 - fy : fy) * el.h - el.h / 2;
  const a = (el.rotation * Math.PI) / 180;
  return { x: el.x + el.w / 2 + lx * Math.cos(a) - ly * Math.sin(a), y: el.y + el.h / 2 + lx * Math.sin(a) + ly * Math.cos(a) };
}
const expectSame = (a: CanvasImage, b: CanvasImage) => {
  for (const [u, v] of [[0.5, 0.5], [0.6, 0.55], [0.4, 0.45]]) {
    expect(onStage(b, u, v).x).toBeCloseTo(onStage(a, u, v).x, 3);
    expect(onStage(b, u, v).y).toBeCloseTo(onStage(a, u, v).y, 3);
  }
};

describe.each([
  ["plain", {}], ["rotated", { rotation: 33 }], ["flipped", { flip_x: true, flip_y: true }], ["rotated, flipped, cropped", { rotation: -70, flip_x: true, crop: { x: 0.1, y: 0.2, w: 0.7, h: 0.6 } }],
])("cropping a %s picture", (_name, patch) => {
  const el = image(patch);

  it("keeps the kept part where it was, at the same scale", () => {
    let state = startCrop(el);
    state = dragHandle(state, "nw", 40, 20);
    state = dragHandle(state, "e", -30, 0);
    const next = { ...el, ...applyCrop(el, state) };
    expect(next.w).toBeCloseTo(330, 3);
    expect(next.h).toBeCloseTo(180, 3);
    expectSame(el, next);
  });

  it("applying without a change changes nothing", () => {
    const next = { ...el, ...applyCrop(el, startCrop(el)) };
    expect([next.x, next.y, next.w, next.h].map(Math.round)).toEqual([100, 100, 400, 200]);
    expect(next.crop?.w ?? 1).toBeCloseTo(el.crop?.w ?? 1, 5);
  });

  it("removing the crop shows the whole picture at the same scale", () => {
    const cut = { ...el, ...applyCrop(el, dragHandle(startCrop(el), "se", -60, -30)) };
    const whole = { ...cut, ...uncrop(cut) };
    expect(whole.crop).toBeUndefined();
    expect(whole.w / cut.w).toBeCloseTo(1 / cut.crop!.w, 3);
    expectSame(cut, whole);
  });
});

describe("crop limits", () => {
  it("keeps the frame inside the picture and at least 0.05 of it", () => {
    const s = startCrop(image());
    expect(dragHandle(s, "w", -500, 0).frame).toEqual(s.frame);
    expect(dragHandle(s, "e", -5000, 0).frame.w).toBe(20);
    const crop = applyCrop(image(), dragHandle(s, "s", 0, -5000)).crop!;
    expect(crop.h).toBeGreaterThanOrEqual(0.05);
    expect(crop.y + crop.h).toBeLessThanOrEqual(1);
  });

  it("moving the picture never uncovers the frame", () => {
    const s = dragHandle(startCrop(image()), "se", -100, -50);
    expect(movePicture(s, 1000, 1000).pic).toMatchObject({ x: 0, y: 0 });
    expect(movePicture(s, -1000, -1000).pic).toMatchObject({ x: -100, y: -50 });
    expect(movePicture(s, -40, -10).frame).toEqual(s.frame);
  });
});
