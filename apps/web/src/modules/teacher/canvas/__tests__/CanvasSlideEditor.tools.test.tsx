import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const registry = vi.hoisted(() => ({ props: {} as Record<string, Record<string, unknown>> }));
vi.mock("react-konva", () => {
  const node = () => ({ children, ...props }: Record<string, unknown> & { children?: ReactNode }) => {
    if (typeof props.id === "string") registry.props[props.id] = props;
    return <div>{children}</div>;
  };
  return Object.fromEntries(["Stage", "Layer", "Group", "Rect", "Ellipse", "Line", "Arrow", "Star", "RegularPolygon", "Shape", "Text", "Image", "Transformer"].map((k) => [k, node()]));
});
const picture = vi.hoisted(() => ({ value: null as unknown }));
vi.mock("../useCanvasImage", () => ({ useCanvasImage: () => picture.value }));

import { CanvasSlideEditor, type CanvasSlide } from "../CanvasSlideEditor";
import { clearEditorMemory } from "../canvasEditorMemory";
import { forgetViews } from "../canvasZoom";
import type { CanvasBlock, CanvasElement, CanvasShape, CanvasText } from "../canvasTypes";
import { elementAt } from "../styleBrush";

const text = (id: string, x: number, patch: Partial<CanvasText> = {}): CanvasText => ({ id, type: "TEXT", x, y: 0, w: 200, h: 200, rotation: 0, text: "Chào", font: "SANS", font_size: 40, bold: false, italic: false, align: "left", color: "#1F2937", ...patch });
const rect: CanvasShape = { id: "r", type: "SHAPE", shape: "RECT", x: 800, y: 0, w: 200, h: 200, rotation: 0, fill: "#FFFFFF", stroke: "none", stroke_width: 0, radius: 0 };
const elements: CanvasElement[] = [text("a", 0, { bold: true, color: "#DC2626", underline: true }), text("b", 400, { text: "Khác" }), rect];
const slide: CanvasSlide = { slide_id: "s", title: "T", layout: "FREE", blocks: [{ type: "CANVAS", background: "#FFFFFF", elements } as CanvasBlock] };

function mount() {
  const onChange = vi.fn();
  render(<><input aria-label="Tên slide khác" /><CanvasSlideEditor slide={slide} occurrenceId="o" onChange={onChange} /></>);
  return onChange;
}
const click = (id: string, shiftKey = false) => act(() => (registry.props[`hit:${id}`].onClick as (e: unknown) => void)({ evt: { shiftKey } }));
const written = (onChange: ReturnType<typeof vi.fn>, id: string) => (onChange.mock.calls.at(-1)![0].blocks[0] as CanvasBlock).elements.find((el) => el.id === id)!;
/** false when the key was taken from the browser. */
const key = (target: Element, k: string, extra: object = {}) => fireEvent.keyDown(target, { key: k, ctrlKey: true, ...extra });

beforeEach(() => { registry.props = {}; picture.value = null; clearEditorMemory(); forgetViews(); });
afterEach(cleanup);

describe("style keys", () => {
  it("Ctrl+B / I / U and Ctrl+Shift+X restyle every selected text, and the browser never gets them", () => {
    const onChange = mount();
    click("a"); click("b", true);
    const stage = screen.getByTestId("editor-stage");
    expect(key(stage, "b")).toBe(false);
    expect(written(onChange, "b")).toMatchObject({ bold: true }); // one of the two was bold: both now
    expect(key(stage, "i")).toBe(false);
    expect(written(onChange, "a")).toMatchObject({ italic: true });
    expect(key(stage, "u")).toBe(false);
    expect(written(onChange, "b")).toMatchObject({ underline: true });
    expect(key(stage, "X", { shiftKey: true })).toBe(false);
    expect(written(onChange, "b")).toMatchObject({ strike: true });
  });

  it("work while typing in the text box, and do nothing in another field", () => {
    const onChange = mount();
    click("b");
    expect(key(screen.getByRole("textbox", { name: "Tên slide khác" }), "b")).toBe(false);
    expect(onChange).not.toHaveBeenCalled();
    act(() => (registry.props["hit:b"].onDblClick as () => void)());
    expect(key(screen.getByRole("textbox", { name: "Nội dung chữ" }), "b")).toBe(false);
    expect(written(onChange, "b")).toMatchObject({ bold: true, text: "Khác" });
  });
});

describe("copy-style brush", () => {
  const pick = () => { click("a"); fireEvent.click(screen.getByRole("button", { name: "Sao chép kiểu" })); };
  /** A press on the slide point (x, y): jsdom puts the slide box at the window's corner. */
  const press = (x: number, y: number) => {
    const scale = 720 / 1280;
    fireEvent.pointerDown(screen.getByTestId("editor-brush"), { button: 0, clientX: x * scale, clientY: y * scale });
  };

  it("pastes the look, never the words or the place, in one step", () => {
    const onChange = mount();
    pick();
    press(500, 100);
    expect(onChange).toHaveBeenCalledTimes(1);
    expect(written(onChange, "b")).toMatchObject({ bold: true, color: "#DC2626", underline: true, text: "Khác", x: 400, w: 200 });
    expect(screen.queryByTestId("editor-brush")).toBeNull();
  });

  it("says why on another kind and stays; a press on empty space or Escape leaves it", () => {
    const onChange = mount();
    pick();
    press(900, 100);
    expect(screen.getByRole("status", { name: "Thông báo trang tự do" }).textContent).toContain("một ô chữ");
    expect(screen.getByTestId("editor-brush")).toBeTruthy();
    press(700, 600);
    expect(screen.queryByTestId("editor-brush")).toBeNull();
    pick();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByTestId("editor-brush")).toBeNull();
    expect(screen.getByRole("button", { name: "Sao chép kiểu" })).toBeTruthy(); // still selected
    expect(onChange).not.toHaveBeenCalled();
  });

  it("finds the topmost element, turned boxes included", () => {
    expect(elementAt([rect, { ...rect, id: "top" }], { x: 900, y: 100 })?.id).toBe("top");
    expect(elementAt([{ ...rect, rotation: 45 }], { x: 805, y: 5 })).toBeNull();
    expect(elementAt([{ ...rect, rotation: 45 }], { x: 900, y: -30 })?.id).toBe("r");
  });
});

describe("Ctrl+Z while cropping", () => {
  it("takes back the last crop step, then leaves crop mode without a change", () => {
    picture.value = { width: 800, height: 400, naturalWidth: 800, naturalHeight: 400 };
    const image = { id: "i", type: "IMAGE" as const, x: 0, y: 0, w: 400, h: 200, rotation: 0, photo_id: "p", alt_text: "" };
    const onChange = vi.fn();
    const outer = vi.fn();
    window.addEventListener("keydown", outer);
    render(<CanvasSlideEditor slide={{ ...slide, blocks: [{ type: "CANVAS", background: "#FFFFFF", elements: [image] } as CanvasBlock] }} occurrenceId="o" onChange={onChange} />);
    click("i");
    fireEvent.click(screen.getByRole("button", { name: "Cắt ảnh" }));
    const handle = () => screen.getByRole("button", { name: "Tay nắm phải" });
    fireEvent.keyDown(handle(), { key: "ArrowLeft", shiftKey: true });
    const frame = () => screen.getByTestId("editor-crop-frame").style.width;
    const cut = frame();
    fireEvent.keyDown(handle(), { key: "ArrowLeft", shiftKey: true });
    key(document.body, "z");
    expect(frame()).toBe(cut);
    key(document.body, "z");
    key(document.body, "z");
    expect(screen.queryByTestId("editor-crop")).toBeNull();
    expect(onChange).not.toHaveBeenCalled();
    expect(outer).not.toHaveBeenCalledWith(expect.objectContaining({ key: "z" }));
    window.removeEventListener("keydown", outer);
  });
});
