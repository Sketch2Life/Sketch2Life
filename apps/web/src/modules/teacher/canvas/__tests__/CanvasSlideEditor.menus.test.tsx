import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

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
import { newShape } from "../canvasModel";
import type { CanvasBlock } from "../canvasTypes";

const onChange = vi.fn();
beforeEach(() => { onChange.mockClear(); registry.props = {}; clearEditorMemory(); forgetViews(); });
afterEach(cleanup);

const slide: CanvasSlide = { slide_id: "s", title: "T", layout: "FREE", blocks: [{ type: "CANVAS", background: "#FFFFFF", elements: [
  { ...newShape("RECT"), id: "a", x: 100, y: 200 }, { ...newShape("RECT"), id: "b", x: 600, y: 200 },
] } as CanvasBlock] };
const hit = (id: string) => registry.props[`hit:${id}`] as Record<string, (e: unknown) => void>;
const labels = (menu: HTMLElement) => within(menu).getAllByRole("menuitem").map((item) => item.textContent);
const mount = () => render(<CanvasSlideEditor slide={slide} occurrenceId="o" layout="fill" showTitle={false} onChange={onChange} />);

describe("one element menu, two ways in", () => {
  it("the ⋯ beside the bar and the right-click menu start with the same actions", () => {
    mount();
    act(() => hit("a").onClick({ evt: { shiftKey: false } }));
    fireEvent.click(screen.getByRole("button", { name: "Thao tác phần tử" }));
    const overflow = labels(screen.getByRole("menu"));
    fireEvent.keyDown(document.activeElement!, { key: "Escape" });
    act(() => hit("a").onContextMenu({ evt: { preventDefault: vi.fn(), clientX: 200, clientY: 200 } }));
    const context = labels(screen.getByRole("menu", { name: "Thao tác phần tử" }));
    expect(overflow).toEqual(["Sao chép", "Cắt", "Dán", "Dán tại vị trí con trỏ", "Sao chép kiểu", "Dán kiểu", "Lên lớp trên", "Xuống lớp dưới", "Căn giữa trang"]);
    expect(context.slice(0, overflow.length)).toEqual(overflow);
    expect(context.slice(overflow.length)).toEqual(["Nhân đôi", "Xóa", "Khóa"]);
  });

  it("right-click on an element that is not selected selects it first, then opens the menu for it", () => {
    mount();
    act(() => hit("a").onClick({ evt: { shiftKey: false } }));
    act(() => hit("b").onContextMenu({ evt: { preventDefault: vi.fn(), clientX: 300, clientY: 300 } }));
    expect(screen.getByRole("menu", { name: "Thao tác phần tử" })).toBeTruthy();
    expect(screen.getByRole("toolbar", { name: "Chỉnh phần tử đang chọn" })).toBeTruthy();
    // b is now the selection: the menu's Nhân đôi duplicates b, not a.
    fireEvent.click(screen.getByRole("menuitem", { name: "Nhân đôi" }));
    expect(screen.queryByRole("menu", { name: "Thao tác phần tử" })).toBeNull();
    const elements = (onChange.mock.calls[0][0].blocks[0] as CanvasBlock).elements;
    expect(elements).toHaveLength(3);
    expect(elements[2].x).toBe(620);
  });
});
