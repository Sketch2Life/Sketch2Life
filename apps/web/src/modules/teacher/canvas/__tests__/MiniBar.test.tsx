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
import { MiniBar } from "../SelectionBar";
import { clearEditorMemory } from "../canvasEditorMemory";
import { forgetViews } from "../canvasZoom";
import { newShape } from "../canvasModel";
import type { CanvasBlock } from "../canvasTypes";

beforeEach(() => { registry.props = {}; clearEditorMemory(); forgetViews(); });
afterEach(cleanup);

const slide: CanvasSlide = { slide_id: "s", title: "T", layout: "FREE", blocks: [{ type: "CANVAS", background: "#FFFFFF", elements: [{ ...newShape("RECT"), id: "a", x: 100, y: 200 }] } as CanvasBlock] };
const select = (id: string) => act(() => (registry.props[`hit:${id}`].onClick as (e: unknown) => void)({ evt: { shiftKey: false } }));
const bar = () => screen.getByRole("toolbar", { name: "Thao tác nhanh" });

describe("MiniBar", () => {
  it("is three icon buttons plus an optional ⋯, each named in Vietnamese", () => {
    const view = render(<MiniBar locked={false} onDuplicate={vi.fn()} onToggleLock={vi.fn()} onDelete={vi.fn()} />);
    expect(within(bar()).getAllByRole("button").map((button) => button.getAttribute("aria-label"))).toEqual(["Nhân đôi", "Khóa", "Xóa"]);
    view.rerender(<MiniBar locked onDuplicate={vi.fn()} onToggleLock={vi.fn()} onDelete={vi.fn()} actions={[{ id: "x", label: "X", run: vi.fn() }]} />);
    expect(within(bar()).getAllByRole("button").map((button) => button.getAttribute("aria-label"))).toEqual(["Nhân đôi", "Mở khóa", "Xóa", "Thao tác phần tử"]);
  });

  it("Nhân đôi makes exactly one history entry and Xóa makes exactly one", () => {
    const onChange = vi.fn();
    render(<CanvasSlideEditor slide={slide} occurrenceId="o" onChange={onChange} />);
    select("a");
    fireEvent.click(within(bar()).getByRole("button", { name: "Nhân đôi" }));
    expect(onChange).toHaveBeenCalledTimes(1);
    expect(onChange.mock.calls[0][1]).toBeUndefined(); // never merged into a neighbour
    expect((onChange.mock.calls[0][0].blocks[0] as CanvasBlock).elements).toHaveLength(2);
    select("a");
    fireEvent.click(within(bar()).getByRole("button", { name: "Xóa" }));
    expect(onChange).toHaveBeenCalledTimes(2);
    expect((onChange.mock.calls[1][0].blocks[0] as CanvasBlock).elements).toHaveLength(0);
    expect(onChange.mock.calls[1][1]).toBeUndefined();
  });

  it("Khóa is session-only: it adds no history entry and flips to Mở khóa", () => {
    const onChange = vi.fn();
    render(<CanvasSlideEditor slide={slide} occurrenceId="o" onChange={onChange} />);
    select("a");
    fireEvent.click(within(bar()).getByRole("button", { name: "Khóa" }));
    expect(onChange).not.toHaveBeenCalled();
    expect(within(bar()).getByRole("button", { name: "Mở khóa" }).getAttribute("aria-pressed")).toBe("true");
    expect(registry.props["hit:a"].draggable).toBe(false);
  });
});
