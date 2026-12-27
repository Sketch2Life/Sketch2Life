import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const registry = vi.hoisted(() => ({ props: {} as Record<string, Record<string, unknown>> }));
vi.mock("react-konva", () => {
  const node = (kind: string) => ({ children, ...props }: Record<string, unknown> & { children?: ReactNode }) => {
    if (typeof props.id === "string") registry.props[props.id] = props;
    return <div data-konva={kind}>{children}</div>;
  };
  return Object.fromEntries(["Stage", "Layer", "Group", "Rect", "Ellipse", "Line", "Arrow", "Star", "RegularPolygon", "Shape", "Text", "Image", "Transformer"].map((k) => [k, node(k)]));
});
const picture = vi.hoisted(() => ({ value: null as unknown }));
vi.mock("../useCanvasImage", () => ({ useCanvasImage: () => picture.value }));

import { CanvasSlideEditor, replacedImage, type CanvasSlide } from "../CanvasSlideEditor";
import { clearEditorMemory } from "../canvasEditorMemory";
import { forgetViews } from "../canvasZoom";
import type { CanvasBlock, CanvasElement, CanvasImage } from "../canvasTypes";
import { resetFontsLoadedForTests } from "../useFontsReady";

const text: CanvasElement = { id: "t1", type: "TEXT", x: 100, y: 100, w: 400, h: 200, rotation: 0, text: "Chào", font: "SANS", font_size: 40, bold: false, italic: false, align: "left", color: "#1F2937" };
const image: CanvasImage = { id: "i1", type: "IMAGE", x: 100, y: 100, w: 400, h: 200, rotation: 0, photo_id: "p", alt_text: "" };
const slideWith = (elements: CanvasElement[]): CanvasSlide => ({ slide_id: "s-1", title: "Trang", layout: "FREE", blocks: [{ type: "CANVAS", background: "#FFFFFF", elements } as CanvasBlock] });

function mount(elements: CanvasElement[]) {
  const onChange = vi.fn();
  const ui = (list: CanvasElement[]) => <CanvasSlideEditor slide={slideWith(list)} occurrenceId="o" onChange={onChange} onBackgroundAll={() => 0} />;
  const view = render(ui(elements));
  return { onChange, view, rerender: (list: CanvasElement[]) => view.rerender(ui(list)) };
}
const click = (id: string) => act(() => (registry.props[`hit:${id}`].onClick as (e: unknown) => void)({ evt: { shiftKey: false } }));
const press = (name: string) => fireEvent.click(screen.getByRole("button", { name }));
const written = (onChange: ReturnType<typeof vi.fn>) => (onChange.mock.calls.at(-1)![0].blocks[0] as CanvasBlock).elements[0];

beforeEach(() => { registry.props = {}; picture.value = null; clearEditorMemory(); forgetViews(); resetFontsLoadedForTests(); });
afterEach(() => { cleanup(); vi.useRealTimers(); Object.defineProperty(document, "fonts", { configurable: true, value: undefined }); });

describe("one value, one undo step", () => {
  it("writing the value that is already there adds no edit", () => {
    const { onChange } = mount([text]);
    click("t1");
    press("Màu chữ");
    const hex = screen.getByRole("textbox", { name: "Mã màu chữ" });
    fireEvent.change(hex, { target: { value: "#1F2937" } });
    fireEvent.keyDown(hex, { key: "Enter" });
    fireEvent.blur(hex);
    expect(onChange).not.toHaveBeenCalled();
  });
});

describe("a change that waits for its font", () => {
  /** Every load hangs until `arrive` is called. */
  function slowFonts() {
    const waiting: (() => void)[] = [];
    Object.defineProperty(document, "fonts", { configurable: true, value: { load: () => new Promise<void>((resolve) => { waiting.push(resolve); }) } });
    return async () => { await act(async () => { for (const done of waiting.splice(0)) done(); }); };
  }
  const pickLora = () => { click("t1"); press("Chọn phông chữ"); fireEvent.click(screen.getByRole("option", { name: "Lora" })); };

  it("is written once when the font arrives", async () => {
    const arrive = slowFonts();
    const { onChange } = mount([text]);
    pickLora();
    expect(onChange).not.toHaveBeenCalled();
    await arrive();
    expect(onChange).toHaveBeenCalledTimes(1);
    expect(written(onChange)).toMatchObject({ font_family: "LORA" });
  });

  it("is dropped when the text was deleted meanwhile", async () => {
    const arrive = slowFonts();
    const { onChange, rerender } = mount([text]);
    pickLora();
    rerender([]);
    await arrive();
    expect(onChange).not.toHaveBeenCalled();
  });

  it("is dropped when the slide was left meanwhile", async () => {
    const arrive = slowFonts();
    const { onChange, view } = mount([text]);
    pickLora();
    view.unmount();
    await arrive();
    expect(onChange).not.toHaveBeenCalled();
  });
});

describe("cropping", () => {
  const loaded = { width: 800, height: 400, naturalWidth: 800, naturalHeight: 400 };

  it("is not offered while the picture has not loaded", () => {
    mount([image]);
    click("i1");
    press("Cắt ảnh");
    expect(screen.queryByTestId("editor-crop")).toBeNull();
  });

  it("opens on the button or a double click, cancels on Escape, and applies once on Enter", () => {
    picture.value = loaded;
    const { onChange } = mount([image]);
    act(() => (registry.props["hit:i1"].onDblClick as () => void)());
    fireEvent.keyDown(screen.getByTestId("editor-crop"), { key: "Escape" });
    expect(screen.queryByTestId("editor-crop")).toBeNull();
    expect(onChange).not.toHaveBeenCalled();
    click("i1");
    press("Cắt ảnh");
    fireEvent.keyDown(screen.getByRole("button", { name: "Tay nắm phải" }), { key: "ArrowLeft", shiftKey: true });
    fireEvent.keyDown(screen.getByTestId("editor-crop"), { key: "Enter" });
    expect(screen.queryByTestId("editor-crop")).toBeNull();
    expect(onChange).toHaveBeenCalledTimes(1);
    expect(written(onChange)).toMatchObject({ x: 100, w: 390, h: 200, crop: { x: 0, y: 0, w: 0.975, h: 1 } });
  });

  it("applies when the press lands outside, and Bỏ cắt brings the whole picture back", () => {
    picture.value = loaded;
    const cut: CanvasImage = { ...image, crop: { x: 0.25, y: 0, w: 0.5, h: 1 } };
    const { onChange } = mount([cut]);
    click("i1");
    press("Cắt ảnh");
    fireEvent.pointerDown(document.body);
    expect(screen.queryByTestId("editor-crop")).toBeNull();
    expect(onChange).not.toHaveBeenCalled(); // nothing moved: no undo step
    press("Bỏ cắt");
    expect(written(onChange)).toMatchObject({ x: -100, w: 800 });
    expect((written(onChange) as CanvasImage).crop).toBeUndefined();
  });

  it("replacing the picture drops the crop", () => {
    const next = replacedImage({ ...image, crop: { x: 0.1, y: 0.1, w: 0.5, h: 0.5 }, flip_x: true }, { ...image, photo_id: "q" });
    expect(next.crop).toBeUndefined();
    expect(next.flip_x).toBe(true);
  });
});
