import { describe, expect, it } from "vitest";
import { PAN_KEEP, ZOOM_PRESETS, clampPan, fitZoom, recallView, rememberView, stageWindow, viewportToStage, wheelZoom, zoomAt, zoomIn, zoomOut } from "../canvasZoom";

describe("canvasZoom presets (Task 25)", () => {
  it("are the Canva-like steps 10..400", () => {
    expect([...ZOOM_PRESETS]).toEqual([10, 25, 50, 75, 100, 125, 150, 200, 300, 400]);
  });

  it("zoomIn/zoomOut walk the presets and clamp at 10 and 400", () => {
    const up: number[] = [];
    for (let p = 10; p < 400; p = zoomIn(p)) up.push(p);
    expect(up).toEqual([10, 25, 50, 75, 100, 125, 150, 200, 300]);
    expect(zoomIn(400)).toBe(400);
    expect(zoomOut(10)).toBe(10);
    expect(zoomOut(400)).toBe(300);
    // A fitted, non-preset zoom moves to its neighbours.
    expect(zoomIn(56.25)).toBe(75);
    expect(zoomOut(56.25)).toBe(50);
    expect(zoomOut(7)).toBe(10);
    expect(zoomIn(999)).toBe(400);
  });

  it("fitZoom fits width and height with the padding, within 10..400", () => {
    expect(fitZoom(1280 + 48, 720 + 48, 24)).toBeCloseTo(100);
    expect(fitZoom(1328, 408, 24)).toBeCloseTo(50); // the height limits
    expect(fitZoom(100, 100, 24)).toBe(10);
    expect(fitZoom(100000, 100000, 0)).toBe(400);
    expect(fitZoom(688, Infinity, 24)).toBeCloseTo(50); // inline: width only
  });

  it("wheelZoom is smooth and stays within 10..400", () => {
    expect(wheelZoom(100, -100)).toBeGreaterThan(100);
    expect(wheelZoom(100, 100)).toBeLessThan(100);
    expect(wheelZoom(100, -4)).toBeLessThan(102); // a pinch step is small
    expect(wheelZoom(390, -200)).toBe(400);
    expect(wheelZoom(11, 200)).toBe(10);
  });
});

describe("canvasZoom pan (Task 25)", () => {
  it("zoomAt keeps the anchor point fixed", () => {
    const pan = { x: 40, y: -30 };
    const anchor = { x: 512, y: 300 };
    for (const [from, to] of [[100, 400], [56.25, 10], [10, 400], [300, 25]]) {
      const before = viewportToStage(anchor, pan, from);
      const next = zoomAt(from, to, anchor, pan);
      const after = viewportToStage(anchor, next, to);
      expect(after.x).toBeCloseTo(before.x, 6);
      expect(after.y).toBeCloseTo(before.y, 6);
    }
  });

  it("clampPan never leaves less than 64px of the slide visible", () => {
    const viewport = { w: 1000, h: 600 };
    const content = { w: 5120, h: 2880 };
    const visible = (pan: { x: number; y: number }) => ({
      x: Math.min(viewport.w, pan.x + content.w) - Math.max(0, pan.x),
      y: Math.min(viewport.h, pan.y + content.h) - Math.max(0, pan.y),
    });
    for (const pan of [{ x: 99999, y: 99999 }, { x: -99999, y: -99999 }, { x: 990, y: -2870 }, { x: -5100, y: 590 }]) {
      const v = visible(clampPan(pan, viewport, content));
      expect(v.x).toBeGreaterThanOrEqual(PAN_KEEP);
      expect(v.y).toBeGreaterThanOrEqual(PAN_KEEP);
    }
    // Inside the range nothing moves.
    expect(clampPan({ x: -100, y: -50 }, viewport, content)).toEqual({ x: -100, y: -50 });
    // A 10% slide (128x72) keeps 64px too.
    const small = clampPan({ x: 5000, y: -5000 }, viewport, { w: 128, h: 72 });
    expect(small).toEqual({ x: 1000 - 64, y: 64 - 72 });
    // A slide smaller than 64px keeps all of itself.
    expect(clampPan({ x: -500, y: 0 }, viewport, { w: 40, h: 22 }).x).toBe(0);
  });

  it("stageWindow covers the visible part plus a margin, and the whole slide without layout", () => {
    expect(stageWindow({ w: 0, h: 0 }, { x: 0, y: 0 }, { w: 720, h: 405 })).toEqual({ left: 0, top: 0, width: 720, height: 405 });
    const content = { w: 5120, h: 2880 };
    const pan = { x: -2000, y: -1000 };
    const win = stageWindow({ w: 1000, h: 600 }, pan, content);
    // The visible part: x 2000..3000, y 1000..1600 in slide px.
    expect(win.left).toBeLessThanOrEqual(2000);
    expect(win.left + win.width).toBeGreaterThanOrEqual(3000);
    expect(win.top).toBeLessThanOrEqual(1000);
    expect(win.top + win.height).toBeGreaterThanOrEqual(1600);
    // Far smaller than the whole 400% slide.
    expect(win.width * win.height).toBeLessThan((content.w * content.h) / 4);
    // A fitted slide is covered whole.
    expect(stageWindow({ w: 1000, h: 600 }, { x: 20, y: 30 }, { w: 960, h: 540 })).toEqual({ left: 0, top: 0, width: 960, height: 540 });
  });

  it("remembers the last zoom and pan, and drops the pan at fit", () => {
    rememberView("o:fill", { zoom: 200, pan: { x: -10, y: -20 } });
    expect(recallView("o:fill")).toEqual({ zoom: 200, pan: { x: -10, y: -20 } });
    rememberView("o:fill", { zoom: null, pan: { x: 5, y: 5 } });
    expect(recallView("o:fill")).toEqual({ zoom: null, pan: null });
    expect(recallView("other")).toBeUndefined();
  });
});
