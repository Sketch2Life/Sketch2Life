import { act, cleanup, createEvent, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { useState } from "react";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("react-konva", async () => import("../__mocks__/react-konva"));
vi.mock("../useCanvasImage", () => ({ useCanvasImage: () => null }));
vi.mock("../ImagePicker", async (importOriginal) => ({
  ...await importOriginal<typeof import("../ImagePicker")>(),
  readAspect: vi.fn(async () => 1),
}));

import { teacherPresentationApi } from "../../../../shared/api/teacherPresentationApi";
import { CanvasSlideEditor, type CanvasSlide, type CanvasSlidePatch } from "../CanvasSlideEditor";
import { clearEditorMemory } from "../canvasEditorMemory";
import { forgetViews } from "../canvasZoom";
import { newImage, newShape, newText } from "../canvasModel";
import { photoSpot } from "../canvasTemplates";
import { CANVAS_FULL_NOTICE, PASTE_NEEDS_FREE_NOTICE, type CanvasBlock, type CanvasElement } from "../canvasTypes";
import { getDragSession } from "../libraryDrag";
import { LibraryItemButton } from "../panel/LibraryItemButton";
import { elementItem, type LibraryItem } from "../panel/panelItems";

/*
 * jsdom has no layout, so the workspace is a 1000x600 box at client (100, 50) and the stage sits where the page's own
 * translate() puts it (same technique as the zoom suite). Every expectation is computed from what the page shows.
 */
const WORK = { left: 100, top: 50, w: 1000, h: 600 };
const rect = (left: number, top: number, width: number, height: number) => ({ left, top, width, height, right: left + width, bottom: top + height, x: left, y: top, toJSON: () => ({}) }) as DOMRect;
const panOf = () => {
  const box = document.querySelector('[data-testid="editor-stage-box"]') as HTMLElement;
  const m = /translate\((-?[\d.]+)px,\s*(-?[\d.]+)px\)/.exec(box.style.transform);
  if (!m) throw new Error(`no pan in "${box.style.transform}"`);
  return { x: Number(m[1]), y: Number(m[2]) };
};
const saved = {
  rect: Element.prototype.getBoundingClientRect,
  cw: Object.getOwnPropertyDescriptor(HTMLElement.prototype, "clientWidth"),
  ch: Object.getOwnPropertyDescriptor(HTMLElement.prototype, "clientHeight"),
};
beforeAll(() => {
  Object.defineProperty(HTMLElement.prototype, "clientWidth", { configurable: true, get(this: HTMLElement) { return this.dataset.testid === "editor-workspace" ? WORK.w : 0; } });
  Object.defineProperty(HTMLElement.prototype, "clientHeight", { configurable: true, get(this: HTMLElement) { return this.dataset.testid === "editor-workspace" ? WORK.h : 0; } });
  Element.prototype.getBoundingClientRect = function (this: Element) {
    if (this.getAttribute("data-testid") === "editor-workspace") return rect(WORK.left, WORK.top, WORK.w, WORK.h);
    if (this.getAttribute("data-testid") === "editor-stage") {
      const pan = panOf();
      return rect(WORK.left + pan.x, WORK.top + pan.y, parseFloat((this as HTMLElement).style.width) || 0, parseFloat((this as HTMLElement).style.height) || 0);
    }
    return rect(0, 0, 0, 0);
  };
});
afterAll(() => {
  Element.prototype.getBoundingClientRect = saved.rect;
  if (saved.cw) Object.defineProperty(HTMLElement.prototype, "clientWidth", saved.cw);
  if (saved.ch) Object.defineProperty(HTMLElement.prototype, "clientHeight", saved.ch);
});
beforeEach(() => { clearEditorMemory(); forgetViews(); });
afterEach(cleanup);

const filler = (count: number): CanvasElement[] => Array.from({ length: count }, (_, index) => ({ ...newShape("RECT"), id: `f${index}`, x: 10 + (index % 10) * 20, y: 10 + Math.floor(index / 10) * 20, w: 16, h: 16 }));
const slideOf = (elements: CanvasElement[], layout = "FREE"): CanvasSlide => ({ slide_id: "s-1", title: "Trang", layout, blocks: [{ type: "CANVAS", background: "#FFFFFF", elements } as CanvasBlock] });
const elementsOf = (slide: CanvasSlide) => (slide.blocks?.[0] as CanvasBlock).elements;
const rectItem = elementItem("shape-rect", "SHAPE", "Hình chữ nhật", () => newShape("RECT"));
const imageItem = elementItem("photo-p1", "IMAGE", "Ảnh mèo", () => newImage({ photo_id: "p1" }, "Mèo", 2));

/** The editor with a real undo/redo stack, so "one drop = one history entry" is observed, not assumed. */
function mount(initial: CanvasSlide, items = [rectItem]) {
  const calls: { patch: CanvasSlidePatch; key?: string }[] = [];
  const history = { past: [] as CanvasSlide[], future: [] as CanvasSlide[], now: initial };
  function Harness() {
    const [slide, setSlide] = useState(initial);
    const apply = (next: CanvasSlide) => { history.now = next; setSlide(next); };
    return <>
      {items.map((item) => <LibraryItemButton key={item.id} item={item} onAdd={() => {}} />)}
      <button type="button" onClick={() => { const prev = history.past.pop(); if (prev) { history.future.push(history.now); apply(prev); } }}>undo</button>
      <button type="button" onClick={() => { const next = history.future.pop(); if (next) { history.past.push(history.now); apply(next); } }}>redo</button>
      <CanvasSlideEditor slide={slide} occurrenceId="o" layout="fill"
        onChange={(patch, key) => { calls.push({ patch, key }); history.past.push(history.now); history.future.length = 0; apply({ ...history.now, ...patch }); }} />
    </>;
  }
  render(<Harness />);
  return { calls, history };
}
const work = () => document.querySelector('[data-testid="editor-workspace"]') as HTMLElement;
const stageEl = () => document.querySelector('[data-testid="editor-stage"]') as HTMLElement;
const scale = () => (parseFloat(stageEl().style.width) || 0) / 1280;
const stageAt = (clientX: number, clientY: number) => ({ x: (clientX - WORK.left - panOf().x) / scale(), y: (clientY - WORK.top - panOf().y) / scale() });
const pickZoom = (label: string) => {
  fireEvent.click(screen.getByRole("button", { name: "Mức thu phóng" }));
  fireEvent.click(within(screen.getByRole("menu", { name: "Chọn mức thu phóng" })).getByRole("menuitemradio", { name: label }));
};
const wheel = (init: WheelEventInit) => act(() => { work().dispatchEvent(new WheelEvent("wheel", { bubbles: true, cancelable: true, ...init })); });
const notice = () => screen.getByTestId("editor-notice").textContent;

function drag(name: string, to: { x: number; y: number }, release = true) {
  const button = screen.getByRole("button", { name });
  fireEvent.pointerDown(button, { pointerId: 1, button: 0, clientX: 20, clientY: 20 });
  fireEvent.pointerMove(window, { pointerId: 1, clientX: 30, clientY: 30 });
  expect(getDragSession()).not.toBeNull();
  fireEvent.pointerMove(window, { pointerId: 1, clientX: to.x, clientY: to.y });
  if (release) fireEvent.pointerUp(window, { pointerId: 1, clientX: to.x, clientY: to.y });
}
const centreOf = (element: CanvasElement) => ({ x: element.x + element.w / 2, y: element.y + element.h / 2 });

describe("dropping a panel item onto the stage", () => {
  it.each([["10%", 0.1, 0, 0], ["Vừa khung", 952 / 1280, 0, 0], ["100%", 1, 0, 0], ["400%", 4, 120, 80]])(
    "at %s the element is centred within 1 stage pixel of the pointer, with panning",
    (label, expectedScale, dx, dy) => {
      const { calls } = mount(slideOf([]));
      pickZoom(label);
      if (dx || dy) wheel({ deltaX: dx, deltaY: dy });
      expect(scale()).toBeCloseTo(expectedScale);
      // A point away from the snap lines (0, half and full size) and wide enough for the 240x160 shape to fit.
      const stage = stageEl().getBoundingClientRect();
      const inView = scale() > 1;
      const target = inView
        ? { x: Math.round(WORK.left + WORK.w / 2 + 31), y: Math.round(WORK.top + WORK.h / 2 + 17) }
        : { x: Math.round(stage.left + 333 * scale()), y: Math.round(stage.top + 217 * scale()) };
      const expected = stageAt(target.x, target.y);
      drag("Hình chữ nhật", target);
      expect(calls).toHaveLength(1);
      const [dropped] = elementsOf({ ...slideOf([]), ...calls[0].patch } as CanvasSlide);
      const centre = centreOf(dropped);
      expect(Math.abs(centre.x - expected.x)).toBeLessThanOrEqual(1);
      expect(Math.abs(centre.y - expected.y)).toBeLessThanOrEqual(1);
    });

  it("is one non-merged history entry: one undo removes exactly the drop and redo brings it back", () => {
    const { calls, history } = mount(slideOf(filler(2)));
    const target = { x: WORK.left + 500, y: WORK.top + 300 };
    drag("Hình chữ nhật", target);
    expect(calls).toHaveLength(1);
    expect(calls[0].key).toBeUndefined();
    expect(history.past).toHaveLength(1);
    expect(elementsOf(history.now)).toHaveLength(3);
    fireEvent.click(screen.getByRole("button", { name: "undo" }));
    expect(elementsOf(history.now)).toHaveLength(2);
    fireEvent.click(screen.getByRole("button", { name: "redo" }));
    expect(elementsOf(history.now)).toHaveLength(3);
  });

  it("announces a successful drop in the status area", () => {
    mount(slideOf([]));
    drag("Hình chữ nhật", { x: WORK.left + 500, y: WORK.top + 300 });
    expect(notice()).toBe("Đã thêm Hình chữ nhật");
    expect(screen.getByTestId("editor-notice").getAttribute("role")).toBe("status");
  });

  it("refuses a drop on a slide that already holds 60 elements, with the standard notice", () => {
    const { calls } = mount(slideOf(filler(60)));
    drag("Hình chữ nhật", { x: WORK.left + 500, y: WORK.top + 300 });
    expect(calls).toHaveLength(0);
    expect(notice()).toBe(CANVAS_FULL_NOTICE);
  });

  it("refuses a drop on a block (non-FREE) slide", () => {
    const { calls } = mount(slideOf([], "BLOCKS"));
    drag("Hình chữ nhật", { x: WORK.left + 500, y: WORK.top + 300 });
    expect(calls).toHaveLength(0);
    expect(notice()).toBe(PASTE_NEEDS_FREE_NOTICE);
  });

  it("does nothing when released outside the stage or the workspace, and leaves no hint behind", () => {
    const { calls } = mount(slideOf([]));
    pickZoom("100%");
    drag("Hình chữ nhật", { x: WORK.left - 30, y: WORK.top + 100 }); // left of the workspace
    expect(calls).toHaveLength(0);
    pickZoom("Vừa khung");
    pickZoom("10%");
    const stage = stageEl().getBoundingClientRect();
    drag("Hình chữ nhật", { x: Math.round(stage.right) + 20, y: WORK.top + 300 }); // inside the workspace, beside the slide
    expect(calls).toHaveLength(0);
    expect(getDragSession()).toBeNull();
    expect(screen.getByTestId("editor-drop-hint").hasAttribute("data-active")).toBe(false);
  });

  it("shows a drop rectangle while dragging and clears it after the drop and after Escape", () => {
    mount(slideOf([]));
    const layer = () => screen.getByTestId("editor-drop-hint");
    drag("Hình chữ nhật", { x: WORK.left + 500, y: WORK.top + 300 }, false);
    const during = layer();
    expect(during.hasAttribute("data-active")).toBe(true);
    fireEvent.keyDown(window, { key: "Escape" });
    expect(layer().hasAttribute("data-active")).toBe(false);
    drag("Hình chữ nhật", { x: WORK.left + 500, y: WORK.top + 300 });
    expect(layer().hasAttribute("data-active")).toBe(false);
  });

  it("a locked element under the pointer does not block a drop", () => {
    const locked = { ...filler(1)[0], id: "locked", x: 560, y: 280, w: 160, h: 160 };
    const { calls, history } = mount(slideOf([locked]));
    pickZoom("100%");
    fireEvent.keyDown(stageEl(), { key: "a", ctrlKey: true });
    fireEvent.keyDown(stageEl(), { key: "l", ctrlKey: true });
    expect(screen.getByRole("button", { name: "Mở khóa" })).toBeTruthy();
    drag("Hình chữ nhật", { x: Math.round(WORK.left + panOf().x + 640), y: Math.round(WORK.top + panOf().y + 360) });
    expect(calls).toHaveLength(1);
    expect(elementsOf(history.now)).toHaveLength(2);
  });

  it("drops a picture on an image slot: it fits inside the frame, replaces the placeholder, and one undo restores it", () => {
    const slot = photoSpot({ x: 200, y: 150, w: 400, h: 300 });
    const { calls, history } = mount(slideOf([...slot]), [imageItem]);
    pickZoom("100%");
    const target = { x: Math.round(WORK.left + panOf().x + 400), y: Math.round(WORK.top + panOf().y + 300) };
    drag("Ảnh mèo", target);
    expect(calls).toHaveLength(1);
    const after = elementsOf(history.now);
    expect(after).toHaveLength(1);
    const [image] = after;
    expect(image.type).toBe("IMAGE");
    expect(image.x).toBeGreaterThanOrEqual(200);
    expect(image.y).toBeGreaterThanOrEqual(150);
    expect(image.x + image.w).toBeLessThanOrEqual(600 + 0.001);
    expect(image.y + image.h).toBeLessThanOrEqual(450 + 0.001);
    // 2:1 picture in a 4:3 frame: width fills, so the picture is centred vertically.
    expect(centreOf(image)).toEqual({ x: 400, y: 300 });
    fireEvent.click(screen.getByRole("button", { name: "undo" }));
    expect(elementsOf(history.now)).toHaveLength(2);
  });

  it("a picture dropped on an image slot still fills it when the slide already holds 60 elements", () => {
    const slot = photoSpot({ x: 200, y: 150, w: 400, h: 300 });
    const { calls, history } = mount(slideOf([...filler(58), ...slot]), [imageItem]);
    pickZoom("100%");
    drag("Ảnh mèo", { x: Math.round(WORK.left + panOf().x + 400), y: Math.round(WORK.top + panOf().y + 300) });
    expect(calls).toHaveLength(1);
    expect(elementsOf(history.now)).toHaveLength(59);
  });
});

describe("dropping a group of elements", () => {
  // A 4:3 picture, a ring over its middle half, and words under it.
  const picture = elementItem("picture", "IMAGE", "Ảnh tai mèo", () => ({ ...newImage({ photo_id: "photo" }, "Tai mèo", 4 / 3), x: 0, y: 0, w: 400, h: 300 }));
  const group: LibraryItem = { id: "group", kind: "IMAGE", label: "Nhóm tai mèo", keywords: [], preview: {}, build: () => ({ elements: [
    { ...newImage({ photo_id: "photo" }, "Tai mèo", 4 / 3), x: 0, y: 0, w: 400, h: 300 },
    { ...newShape("ELLIPSE"), x: 100, y: 75, w: 200, h: 150 },
    { ...newText(), x: 0, y: 320, w: 400, h: 60 },
  ] }) };
  const boundsOf = (elements: CanvasElement[]) => {
    const x = Math.min(...elements.map((e) => e.x)); const y = Math.min(...elements.map((e) => e.y));
    return { x, y, w: Math.max(...elements.map((e) => e.x + e.w)) - x, h: Math.max(...elements.map((e) => e.y + e.h)) - y };
  };

  it("a whole group lands centred under the pointer as one history entry, rings still on the same part of the picture", () => {
    const { calls, history } = mount(slideOf([]), [group]);
    pickZoom("100%");
    const target = { x: Math.round(WORK.left + panOf().x + 500), y: Math.round(WORK.top + panOf().y + 300) };
    const expected = stageAt(target.x, target.y);
    drag(group.label, target);
    expect(calls).toHaveLength(1);
    expect(calls[0].key).toBeUndefined();
    const dropped = elementsOf(history.now);
    expect(dropped.map((element) => element.type)).toEqual(["IMAGE", "SHAPE", "TEXT"]);
    const box = boundsOf(dropped);
    expect(Math.abs(box.x + box.w / 2 - expected.x)).toBeLessThanOrEqual(1);
    expect(Math.abs(box.y + box.h / 2 - expected.y)).toBeLessThanOrEqual(1);
    const [image, ring] = dropped;
    // The mark covers the middle half of the 4:3 photo, so the ring is the middle half of the dropped picture.
    expect(ring.x + ring.w / 2).toBeCloseTo(image.x + image.w / 2, 3);
    expect(ring.y + ring.h / 2).toBeCloseTo(image.y + image.h / 2, 3);
    expect(ring.w).toBeCloseTo(image.w / 2, 3);
    expect(ring.h).toBeCloseTo(image.h / 2, 3);
    fireEvent.click(screen.getByRole("button", { name: "undo" }));
    expect(elementsOf(history.now)).toHaveLength(0);
  });

  it("dropping the same group twice never repeats an element id", () => {
    const { history } = mount(slideOf([]), [group]);
    pickZoom("100%");
    drag(group.label, { x: Math.round(WORK.left + panOf().x + 500), y: Math.round(WORK.top + panOf().y + 300) });
    drag(group.label, { x: Math.round(WORK.left + panOf().x + 560), y: Math.round(WORK.top + panOf().y + 340) });
    const ids = elementsOf(history.now).map((element) => element.id);
    expect(ids).toHaveLength(6);
    expect(new Set(ids).size).toBe(6);
  });

  it("a guide picture dropped on an image slot fills it and keeps the photo reference", () => {
    const { history } = mount(slideOf([...photoSpot({ x: 200, y: 150, w: 400, h: 300 })]), [picture]);
    pickZoom("100%");
    drag(picture.label, { x: Math.round(WORK.left + panOf().x + 400), y: Math.round(WORK.top + panOf().y + 300) });
    const [image] = elementsOf(history.now);
    expect(elementsOf(history.now)).toHaveLength(1);
    expect(image).toMatchObject({ type: "IMAGE", photo_id: "photo" });
    expect(image.x).toBeGreaterThanOrEqual(200);
    expect(image.x + image.w).toBeLessThanOrEqual(600.001);
  });
});

describe("dropping a picture file from the desktop uses the same pointer maths", () => {
  it.each([["100%", 0, 0], ["400%", 120, 80]])("at %s with pan the picture is centred within 1 stage pixel of the pointer", async (label, dx, dy) => {
    vi.spyOn(teacherPresentationApi, "uploadImage").mockResolvedValue("asset-1");
    const { calls, history } = mount(slideOf([]));
    pickZoom(label);
    if (dx || dy) wheel({ deltaX: dx, deltaY: dy });
    const target = { x: Math.round(WORK.left + WORK.w / 2 + 37), y: Math.round(WORK.top + WORK.h / 2 + 11) };
    const expected = stageAt(target.x, target.y);
    const event = createEvent.drop(work(), { dataTransfer: { files: [new File(["x"], "mèo.png", { type: "image/png" })], types: ["Files"] } });
    Object.defineProperty(event, "clientX", { value: target.x });
    Object.defineProperty(event, "clientY", { value: target.y });
    fireEvent(work(), event);
    await waitFor(() => expect(calls).toHaveLength(1));
    const [image] = elementsOf(history.now);
    expect(image.type).toBe("IMAGE");
    expect(Math.abs(image.x + image.w / 2 - expected.x)).toBeLessThanOrEqual(1);
    expect(Math.abs(image.y + image.h / 2 - expected.y)).toBeLessThanOrEqual(1);
  });
});

describe("dropping content that has to be fetched", () => {
  it("adds nothing yet and hands over a box kept wholly inside the slide", () => {
    const later = vi.fn();
    const item: LibraryItem = { ...elementItem("late", "IMAGE", "Khung vẽ", () => ({ ...newShape("RECT"), x: 0, y: 0, w: 720, h: 400 })), later };
    const { calls } = mount(slideOf([]), [item]);
    pickZoom("100%");
    drag("Khung vẽ", { x: Math.round(WORK.left + panOf().x + 200), y: Math.round(WORK.top + panOf().y + 150) });
    expect(calls).toHaveLength(0);
    expect(later).toHaveBeenCalledExactlyOnceWith("s-1", { x: 0, y: 0, w: 720, h: 400 });
  });
});
