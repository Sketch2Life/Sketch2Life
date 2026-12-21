import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

const registry = vi.hoisted(() => ({ props: {} as Record<string, Record<string, unknown>>, stages: [] as Record<string, unknown>[] }));
vi.mock("react-konva", () => {
  const node = (kind: string) => {
    const Node = ({ children, ...props }: Record<string, unknown> & { children?: ReactNode }) => {
      if (typeof props.id === "string") registry.props[props.id] = props;
      if (kind === "Stage") registry.stages.push(props);
      return <div data-konva={kind}>{children}</div>;
    };
    return Node;
  };
  return Object.fromEntries(["Stage", "Layer", "Group", "Rect", "Ellipse", "Line", "Arrow", "Star", "RegularPolygon", "Text", "Image", "Transformer"].map((k) => [k, node(k)]));
});
vi.mock("../useCanvasImage", () => ({ useCanvasImage: () => null }));

import { CanvasSlideEditor, type CanvasSlide } from "../CanvasSlideEditor";
import { clearEditorMemory } from "../canvasEditorMemory";
import { forgetViews } from "../canvasZoom";
import type { CanvasBlock, CanvasElement } from "../canvasTypes";

/*
 * jsdom has no layout. The workspace (.cvs-work) is given a 1000x600 box at client (100, 50); the stage root (.cvs)
 * sits where the slide box's translate() puts it, exactly as a browser would report it.
 */
const WORK = { left: 100, top: 50, w: 1000, h: 600 };
const panOf = () => {
  const box = document.querySelector(".cvs-stagebox") as HTMLElement;
  const m = /translate\((-?[\d.]+)px,\s*(-?[\d.]+)px\)/.exec(box.style.transform);
  if (!m) throw new Error(`no pan in "${box.style.transform}"`);
  return { x: Number(m[1]), y: Number(m[2]) };
};
const rect = (left: number, top: number, width: number, height: number) => ({ left, top, width, height, right: left + width, bottom: top + height, x: left, y: top, toJSON: () => ({}) }) as DOMRect;
const saved = {
  rect: Element.prototype.getBoundingClientRect,
  cw: Object.getOwnPropertyDescriptor(HTMLElement.prototype, "clientWidth"),
  ch: Object.getOwnPropertyDescriptor(HTMLElement.prototype, "clientHeight"),
};
beforeAll(() => {
  Object.defineProperty(HTMLElement.prototype, "clientWidth", { configurable: true, get(this: HTMLElement) { return this.classList?.contains("cvs-work") ? WORK.w : 0; } });
  Object.defineProperty(HTMLElement.prototype, "clientHeight", { configurable: true, get(this: HTMLElement) { return this.classList?.contains("cvs-work") ? WORK.h : 0; } });
  Element.prototype.getBoundingClientRect = function (this: Element) {
    if (this.classList.contains("cvs-work")) return rect(WORK.left, WORK.top, WORK.w, WORK.h);
    if (this.classList.contains("cvs")) {
      const pan = panOf();
      const w = parseFloat((this as HTMLElement).style.width) || 0;
      const h = parseFloat((this as HTMLElement).style.height) || 0;
      return rect(WORK.left + pan.x, WORK.top + pan.y, w, h);
    }
    return rect(0, 0, 0, 0);
  };
});
afterAll(() => {
  Element.prototype.getBoundingClientRect = saved.rect;
  if (saved.cw) Object.defineProperty(HTMLElement.prototype, "clientWidth", saved.cw);
  if (saved.ch) Object.defineProperty(HTMLElement.prototype, "clientHeight", saved.ch);
});

const shape = (id: string, x: number, y: number): CanvasElement => ({ id, type: "SHAPE", shape: "RECT", x, y, w: 100, h: 100, rotation: 0, fill: "#CCCCCC", stroke: "none", stroke_width: 0, radius: 0 });
const text: CanvasElement = { id: "t1", type: "TEXT", x: 100, y: 100, w: 200, h: 80, rotation: 0, text: "Chào", font: "SANS", font_size: 40, bold: false, italic: false, align: "left", color: "#1F2937" };
const slideWith = (elements: CanvasElement[], id = "s-1"): CanvasSlide => ({ slide_id: id, title: "Trang", layout: "FREE", blocks: [{ type: "CANVAS", background: "#FFFFFF", elements } as CanvasBlock] });
const SLIDE = slideWith([text, shape("s1", 700, 400), shape("s2", 100, 500)]);

function mount(slide = SLIDE, layout: "fill" | "inline" = "fill") {
  const onChange = vi.fn();
  const utils = render(<CanvasSlideEditor slide={slide} occurrenceId="o" onChange={onChange} layout={layout} />);
  return { ...utils, onChange };
}
const stage = () => registry.stages.at(-1)!;
const scale = () => stage().scaleX as number;
const root = () => document.querySelector(".cvs") as HTMLElement;
const work = () => document.querySelector(".cvs-work") as HTMLElement;
const wheel = (init: WheelEventInit) => {
  const event = new WheelEvent("wheel", { bubbles: true, cancelable: true, ...init });
  act(() => { work().dispatchEvent(event); });
  return event;
};
const pickZoom = (label: string) => {
  fireEvent.click(screen.getByRole("button", { name: "Mức thu phóng" }));
  fireEvent.click(within(screen.getByRole("menu", { name: "Chọn mức thu phóng" })).getByRole("menuitemradio", { name: label }));
};
/** The slide point under a client point, from what the page shows. */
const stageAt = (clientX: number, clientY: number) => {
  const pan = panOf();
  return { x: (clientX - WORK.left - pan.x) / scale(), y: (clientY - WORK.top - pan.y) / scale() };
};

beforeEach(() => { registry.props = {}; registry.stages = []; clearEditorMemory(); forgetViews(); });
afterEach(cleanup);

describe("CanvasSlideEditor zoom control (Task 25)", () => {
  it("fit is the default; the percentage menu lists the presets and Vừa khung", () => {
    mount();
    // 1000x600 workspace, 24px padding: min(952/1280, 552/720) = 74.375%.
    expect(scale()).toBeCloseTo(952 / 1280);
    expect(screen.getByRole("button", { name: "Mức thu phóng" }).textContent).toBe("74%");
    fireEvent.click(screen.getByRole("button", { name: "Mức thu phóng" }));
    const menu = screen.getByRole("menu", { name: "Chọn mức thu phóng" });
    expect(within(menu).getAllByRole("menuitemradio").map((b) => b.textContent)).toEqual(["10%", "25%", "50%", "75%", "100%", "125%", "150%", "200%", "300%", "400%", "Vừa khung"]);
    expect(within(menu).getByRole("menuitemradio", { name: "Vừa khung" }).getAttribute("aria-checked")).toBe("true");
    fireEvent.click(within(menu).getByRole("menuitemradio", { name: "400%" }));
    expect(scale()).toBe(4);
    expect(screen.queryByRole("menu", { name: "Chọn mức thu phóng" })).toBeNull();
    pickZoom("10%");
    expect(scale()).toBe(0.1);
    pickZoom("Vừa khung");
    expect(scale()).toBeCloseTo(952 / 1280);
  });

  it("a preset picked with the slide pushed to the edge brings the slide back under the workspace centre", () => {
    mount();
    pickZoom("10%");
    for (let i = 0; i < 20; i += 1) wheel({ deltaY: 500, deltaX: 500 }); // the slide ends up in the top-left corner
    pickZoom("400%");
    const centre = stageAt(WORK.left + WORK.w / 2, WORK.top + WORK.h / 2);
    expect(centre.x).toBeGreaterThanOrEqual(0);
    expect(centre.x).toBeLessThanOrEqual(1280);
    expect(centre.y).toBeGreaterThanOrEqual(0);
    expect(centre.y).toBeLessThanOrEqual(720);
    // From a centred fit, the centre of the slide stays in the centre.
    pickZoom("Vừa khung");
    pickZoom("200%");
    expect(stageAt(WORK.left + WORK.w / 2, WORK.top + WORK.h / 2).x).toBeCloseTo(640, 0);
  });

  it("+ and − walk the presets from 10% to 400%", () => {
    mount();
    fireEvent.click(screen.getByRole("button", { name: "Phóng to" }));
    expect(scale()).toBe(0.75);
    for (let i = 0; i < 12; i += 1) fireEvent.click(screen.getByRole("button", { name: "Phóng to" }));
    expect(scale()).toBe(4);
    expect((screen.getByRole("button", { name: "Phóng to" }) as HTMLButtonElement).disabled).toBe(true);
    for (let i = 0; i < 12; i += 1) fireEvent.click(screen.getByRole("button", { name: "Thu nhỏ" }));
    expect(scale()).toBe(0.1);
    expect((screen.getByRole("button", { name: "Thu nhỏ" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("Ctrl+0 and Ctrl+1 and Shift+1; never while typing", () => {
    mount();
    fireEvent.keyDown(root(), { key: "1", code: "Digit1", ctrlKey: true });
    expect(scale()).toBe(1);
    fireEvent.keyDown(root(), { key: "0", code: "Digit0", ctrlKey: true });
    expect(scale()).toBeCloseTo(952 / 1280);
    fireEvent.keyDown(root(), { key: "=", ctrlKey: true });
    expect(scale()).toBe(0.75); // the next preset after a fitted 74.4%
    fireEvent.keyDown(root(), { key: "1", code: "Digit1", ctrlKey: true });
    fireEvent.keyDown(root(), { key: "=", ctrlKey: true });
    expect(scale()).toBe(1.25);
    fireEvent.keyDown(root(), { key: "-", ctrlKey: true });
    expect(scale()).toBe(1);
    fireEvent.keyDown(root(), { key: "!", code: "Digit1", shiftKey: true });
    expect(scale()).toBeCloseTo(952 / 1280);
    fireEvent.keyDown(screen.getByLabelText("Tên slide"), { key: "1", code: "Digit1", ctrlKey: true });
    fireEvent.keyDown(screen.getByLabelText("Tên slide"), { key: "!", code: "Digit1", shiftKey: true });
    expect(scale()).toBeCloseTo(952 / 1280);
  });
});

describe("CanvasSlideEditor wheel (Task 25)", () => {
  it("ctrl+wheel zooms toward the cursor", () => {
    mount();
    const at = { clientX: 380, clientY: 260 };
    const before = stageAt(at.clientX, at.clientY);
    const event = wheel({ deltaY: -100, ctrlKey: true, ...at });
    expect(event.defaultPrevented).toBe(true);
    expect(scale()).toBeGreaterThan(952 / 1280);
    const after = stageAt(at.clientX, at.clientY);
    expect(after.x).toBeCloseTo(before.x, 1);
    expect(after.y).toBeCloseTo(before.y, 1);
    // Many notches stop at 400%, the point still under the cursor (pan is clamped only when the slide would leave).
    for (let i = 0; i < 30; i += 1) wheel({ deltaY: -100, ctrlKey: true, ...at });
    expect(scale()).toBe(4);
    expect(stageAt(at.clientX, at.clientY).x).toBeCloseTo(before.x, 0);
    for (let i = 0; i < 60; i += 1) wheel({ deltaY: 100, metaKey: true, ...at });
    expect(scale()).toBe(0.1);
  });

  it("plain wheel pans, shift+wheel pans horizontally; the slide never leaves the reachable area", () => {
    mount();
    pickZoom("200%");
    const start = panOf();
    const down = wheel({ deltaY: 100 });
    expect(down.defaultPrevented).toBe(true);
    expect(panOf()).toEqual({ x: start.x, y: start.y - 100 });
    wheel({ deltaY: 100, shiftKey: true });
    expect(panOf()).toEqual({ x: start.x - 100, y: start.y - 100 });
    wheel({ deltaX: -40, deltaY: 0 });
    expect(panOf()).toEqual({ x: start.x - 60, y: start.y - 100 });
    for (let i = 0; i < 100; i += 1) wheel({ deltaY: 500, deltaX: 500 });
    const far = panOf();
    // 2560x1440 slide in a 1000x600 workspace: at least 64px stays visible.
    expect(far).toEqual({ x: 64 - 2560, y: 64 - 1440 });
    expect(scale()).toBe(2);
  });

  it("inline at fit, a plain wheel scrolls the page (not taken)", () => {
    mount(SLIDE, "inline");
    const plain = wheel({ deltaY: 100 });
    expect(plain.defaultPrevented).toBe(false);
  });
});

describe("CanvasSlideEditor pan tools (Task 25)", () => {
  const drag = (target: Element, from: [number, number], to: [number, number], button = 0) => {
    fireEvent.pointerDown(target, { button, clientX: from[0], clientY: from[1], pointerId: 1 });
    fireEvent.pointerMove(window, { clientX: (from[0] + to[0]) / 2, clientY: (from[1] + to[1]) / 2, pointerId: 1 });
    fireEvent.pointerMove(window, { clientX: to[0], clientY: to[1], pointerId: 1 });
    fireEvent.pointerUp(window, { clientX: to[0], clientY: to[1], pointerId: 1 });
  };

  it("space+drag and the hand tool pan and never move elements", () => {
    const { onChange } = mount();
    pickZoom("200%");
    expect(document.querySelector(".cvs-panlayer")).toBeNull();
    fireEvent.keyDown(root(), { key: " ", code: "Space" });
    const layer = document.querySelector(".cvs-panlayer") as HTMLElement;
    expect(layer).not.toBeNull();
    const start = panOf();
    drag(layer, [500, 300], [560, 320]);
    expect(panOf()).toEqual({ x: start.x + 60, y: start.y + 20 });
    fireEvent.keyUp(window, { key: " ", code: "Space" });
    expect(document.querySelector(".cvs-panlayer")).toBeNull();

    // H toggles the hand tool; so does its button.
    fireEvent.keyDown(root(), { key: "h", code: "KeyH" });
    const hand = screen.getByRole("button", { name: "Công cụ bàn tay (H)" });
    expect(hand.getAttribute("aria-pressed")).toBe("true");
    const mid = panOf();
    drag(document.querySelector(".cvs-panlayer")!, [400, 400], [300, 350]);
    expect(panOf()).toEqual({ x: mid.x - 100, y: mid.y - 50 });
    fireEvent.click(hand);
    expect(hand.getAttribute("aria-pressed")).toBe("false");
    expect(document.querySelector(".cvs-panlayer")).toBeNull();
    // H typed in the slide name is just a letter.
    fireEvent.keyDown(screen.getByLabelText("Tên slide"), { key: "h", code: "KeyH" });
    expect(hand.getAttribute("aria-pressed")).toBe("false");
    expect(onChange).not.toHaveBeenCalled();
  });

  it("a middle-button drag pans", () => {
    const { onChange } = mount();
    pickZoom("300%");
    const start = panOf();
    drag(work(), [600, 300], [640, 260], 1);
    expect(panOf()).toEqual({ x: start.x + 40, y: start.y - 40 });
    expect(onChange).not.toHaveBeenCalled();
  });

  it("keeps the zoom and pan for the next slide, and fit re-centres", () => {
    const first = mount();
    pickZoom("200%");
    wheel({ deltaY: 120 });
    const pan = panOf();
    first.unmount();
    mount(slideWith([shape("s9", 10, 10)], "s-2"));
    expect(scale()).toBe(2);
    expect(panOf()).toEqual(pan);
    pickZoom("Vừa khung");
    const centred = panOf();
    cleanup();
    mount(slideWith([shape("s9", 10, 10)], "s-3"));
    expect(panOf()).toEqual(centred);
  });
});

describe("CanvasSlideEditor hit-testing under zoom and pan (Task 25)", () => {
  it.each([["10%", 0.1], ["100%", 1], ["400%", 4]])("pointer-to-stage conversion is correct at %s with a pan offset (click selects the element under the cursor)", (label, s) => {
    mount();
    pickZoom(label);
    wheel({ deltaY: 37, deltaX: -23 }); // some pan
    expect(scale()).toBe(s);
    const pan = panOf();
    // The centre of s1 (750, 450) on screen:
    const client = { x: WORK.left + pan.x + 750 * s, y: WORK.top + pan.y + 450 * s };
    // Konva maps a client point through its container's box (placed at the window's corner) and the stage x/y.
    const props = stage();
    const style = props.style as { left: number; top: number };
    const containerLeft = WORK.left + pan.x + style.left;
    const containerTop = WORK.top + pan.y + style.top;
    const konva = { x: (client.x - containerLeft - (props.x as number)) / s, y: (client.y - containerTop - (props.y as number)) / s };
    expect(konva.x).toBeCloseTo(750, 6);
    expect(konva.y).toBeCloseTo(450, 6);
    // The point is inside the drawn window.
    expect(client.x - containerLeft).toBeGreaterThanOrEqual(0);
    expect(client.x - containerLeft).toBeLessThanOrEqual(props.width as number);
    expect(client.y - containerTop).toBeGreaterThanOrEqual(0);
    expect(client.y - containerTop).toBeLessThanOrEqual(props.height as number);
    // The canvases never grow past the window (the whole 400% slide would be 5120x2880).
    expect((props.width as number) * (props.height as number)).toBeLessThanOrEqual(Math.max(1600 * 1200, 1280 * s * 720 * s));

    // A marquee around s1's centre (DOM conversion through the stage root's box) selects s1 only.
    const bg = registry.props["canvas-bg"] as { onMouseDown: (e: unknown) => void };
    act(() => bg.onMouseDown({ evt: { button: 0, clientX: client.x - 20 * s, clientY: client.y - 20 * s } }));
    act(() => { window.dispatchEvent(new MouseEvent("mousemove", { clientX: client.x + 20 * s + 10, clientY: client.y + 20 * s + 10 })); });
    act(() => { window.dispatchEvent(new MouseEvent("mouseup", { clientX: client.x + 20 * s + 10, clientY: client.y + 20 * s + 10 })); });
    expect(screen.getByRole("toolbar", { name: "Chỉnh phần tử đang chọn" })).toBeTruthy();
    expect(screen.getByLabelText("Độ dày viền")).toBeTruthy(); // a shape, so s1

    // The context menu opens at the pointer.
    act(() => (registry.props["hit:s1"].onContextMenu as (e: unknown) => void)({ evt: { preventDefault: () => {}, clientX: client.x, clientY: client.y } }));
    const menu = screen.getByRole("menu", { name: "Thao tác phần tử" });
    const rootBox = root().getBoundingClientRect();
    const menuClient = { x: rootBox.left + parseFloat(menu.style.left), y: rootBox.top + parseFloat(menu.style.top) };
    // Kept inside the workspace (184x300 menu in a 1000x600 workspace at client 100,50).
    expect(menuClient.x).toBeGreaterThanOrEqual(WORK.left);
    expect(menuClient.x + 184).toBeLessThanOrEqual(WORK.left + WORK.w);
    expect(menuClient.y).toBeGreaterThanOrEqual(WORK.top);
    expect(menuClient.y + 300).toBeLessThanOrEqual(WORK.top + WORK.h);
    if (client.x + 184 <= WORK.left + WORK.w && client.y + 300 <= WORK.top + WORK.h && client.x >= WORK.left && client.y >= WORK.top) {
      expect(menuClient.x).toBeCloseTo(client.x, 6);
      expect(menuClient.y).toBeCloseTo(client.y, 6);
    }
  });

  it("the text overlay and the mini bar are placed in slide-box coordinates (they pan with the slide)", () => {
    mount();
    pickZoom("400%");
    act(() => (registry.props["hit:t1"].onClick as (e: unknown) => void)({ evt: {} }));
    const mini = screen.getByRole("toolbar", { name: "Thao tác nhanh" }) as HTMLElement;
    expect(mini.closest(".cvs-stagebox")).toBeTruthy();
    // t1's centre (800px in the slide box) is left of the view (the slide box starts 2060px left of the workspace):
    // the bar is kept at the workspace's left edge, half its 122px width in.
    const pan = panOf();
    expect(pan.x).toBe(-2060);
    expect(parseFloat(mini.style.left)).toBe(2060 + 61);
    act(() => (registry.props["hit:t1"].onDblClick as () => void)());
    const overlay = document.querySelector(".cvs-stagebox textarea") as HTMLTextAreaElement;
    expect(overlay).not.toBeNull();
    expect(parseFloat(overlay.style.left)).toBe(100 * 4);
    expect(parseFloat(overlay.style.top)).toBe(100 * 4);
    act(() => { fireEvent.keyDown(overlay, { key: "Escape" }); });
    fireEvent.click(screen.getByRole("button", { name: "Mức thu phóng" }));
    fireEvent.click(within(screen.getByRole("menu", { name: "Chọn mức thu phóng" })).getByRole("menuitemradio", { name: "10%" }));
    act(() => (registry.props["hit:t1"].onClick as (e: unknown) => void)({ evt: {} }));
    // At 10% the slide (72px tall) is smaller than the bar's room above it: the bar goes above the slide, off it.
    const small = screen.getByRole("toolbar", { name: "Thao tác nhanh" }) as HTMLElement;
    expect(parseFloat(small.style.top)).toBeLessThan(0);
    expect(parseFloat(small.style.top)).toBeGreaterThanOrEqual(-panOf().y);
  });
});
