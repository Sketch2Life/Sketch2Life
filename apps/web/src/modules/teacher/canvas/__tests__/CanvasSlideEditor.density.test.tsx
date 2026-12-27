import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

const registry = vi.hoisted(() => ({ props: {} as Record<string, Record<string, unknown>> }));
vi.mock("react-konva", () => {
  const node = () => ({ children, ...props }: Record<string, unknown> & { children?: ReactNode }) => {
    if (typeof props.id === "string") registry.props[props.id] = props;
    return <div>{children}</div>;
  };
  return Object.fromEntries(["Stage", "Layer", "Group", "Rect", "Ellipse", "Line", "Arrow", "Star", "RegularPolygon", "Text", "Image", "Transformer"].map((k) => [k, node()]));
});
vi.mock("../useCanvasImage", () => ({ useCanvasImage: () => null }));

import { CanvasSlideEditor, type CanvasSlide } from "../CanvasSlideEditor";
import { clearEditorMemory } from "../canvasEditorMemory";
import { forgetViews } from "../canvasZoom";
import { newShape, newText } from "../canvasModel";
import type { CanvasBlock } from "../canvasTypes";

let editorWidth = 1400;
const saved = Object.getOwnPropertyDescriptor(HTMLElement.prototype, "clientWidth");
beforeAll(() => {
  Object.defineProperty(HTMLElement.prototype, "clientWidth", { configurable: true, get(this: HTMLElement) { return this.classList.contains("ed-canvas-main") ? editorWidth : 0; } });
});
afterAll(() => { if (saved) Object.defineProperty(HTMLElement.prototype, "clientWidth", saved); });
beforeEach(() => { registry.props = {}; clearEditorMemory(); forgetViews(); });
afterEach(cleanup);

const slide: CanvasSlide = { slide_id: "s", title: "T", layout: "FREE", blocks: [{ type: "CANVAS", background: "#FFFFFF", elements: [{ ...newText(), id: "t" }, { ...newShape("RECT"), id: "r", x: 600 }] } as CanvasBlock] };
const select = (id: string, shift = false) => act(() => (registry.props[`hit:${id}`].onClick as (e: unknown) => void)({ evt: { shiftKey: shift } }));
const mount = () => render(<div data-testid="editor-shell"><CanvasSlideEditor slide={slide} occurrenceId="o" layout="fill" showTitle={false} onChange={vi.fn()} /></div>);

describe("the editing bars follow the editor's width", () => {
  it.each([[1100, "full"], [700, "compact"], [500, "min"]])("at %dpx the context bar is %s", (width, density) => {
    editorWidth = width;
    mount();
    select("t");
    expect(screen.getByTestId("editor-ctxbar").getAttribute("data-density")).toBe(density);
  });

  it("at 1100 and 700 the text controls are in the bar; at 500 they sit behind Chỉnh sửa while Vị trí and ⋯ stay", () => {
    for (const width of [1100, 700]) {
      editorWidth = width;
      const view = mount();
      select("t");
      expect(screen.getByLabelText("Đậm")).toBeTruthy();
      view.unmount();
      registry.props = {};
    }
    editorWidth = 500;
    mount();
    select("t");
    expect(screen.queryByLabelText("Đậm")).toBeNull();
    expect(screen.getByRole("button", { name: "Vị trí" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Thao tác phần tử" })).toBeTruthy();
    expect(screen.getByRole("toolbar", { name: "Thao tác nhanh" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Chỉnh sửa" }));
    expect(screen.getByLabelText("Đậm")).toBeTruthy();
  });

  it("the primary Vị trí panel holds the layer order for several elements, so the multi bar does not repeat it", () => {
    editorWidth = 1400;
    mount();
    select("t");
    select("r", true);
    expect(screen.getByTestId("editor-ctxbar").getAttribute("data-kind")).toBe("multi");
    expect(screen.queryByRole("button", { name: "Lên trên cùng" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Vị trí" }));
    expect(screen.getAllByRole("button", { name: "Lên trên cùng" })).toHaveLength(1);
  });
});
