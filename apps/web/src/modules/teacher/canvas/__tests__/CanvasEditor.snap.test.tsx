import { act, render } from "@testing-library/react";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const registry = vi.hoisted(() => ({ props: {} as Record<string, Record<string, unknown>> }));
vi.mock("react-konva", () => {
  const node = (kind: string) => {
    const Node = ({ children, ...props }: Record<string, unknown> & { children?: ReactNode }) => {
      if (typeof props.id === "string") registry.props[props.id] = props;
      return <div data-konva={kind}>{children}</div>;
    };
    return Node;
  };
  return Object.fromEntries(["Stage", "Layer", "Group", "Rect", "Ellipse", "Line", "Arrow", "Star", "RegularPolygon", "Text", "Image", "Transformer"].map((k) => [k, node(k)]));
});
vi.mock("../useCanvasImage", () => ({ useCanvasImage: () => null }));
vi.mock("../canvasModel", async (importOriginal) => {
  const real = await importOriginal<typeof import("../canvasModel")>();
  return { ...real, snapBox: vi.fn(real.snapBox) };
});

import { CanvasEditor } from "../CanvasEditor";
import { snapBox } from "../canvasModel";
import type { CanvasBlock } from "../canvasTypes";

const canvas: CanvasBlock = {
  type: "CANVAS", background: "#FFFFFF",
  elements: [{ id: "t1", type: "TEXT", x: 100, y: 100, w: 200, h: 100, rotation: 0, text: "a", font: "SANS", font_size: 32, bold: false, italic: false, align: "left", color: "#000000" }],
};
const node = (x: number, y: number) => ({ x: () => x, y: () => y, scaleX: () => 1, scaleY: () => 1, rotation: () => 0, position: vi.fn() });
const hit = () => registry.props["hit:t1"] as Record<string, (e: unknown) => void>;

describe("CanvasEditor snap threshold (Task 21)", () => {
  beforeEach(() => { registry.props = {}; vi.mocked(snapBox).mockClear(); });

  it.each([[1280, 5], [640, 10], [2560, 2.5]])("at width %s the threshold is 5 screen px = %s stage units", (width, threshold) => {
    render(<CanvasEditor canvas={canvas} occurrenceId="o" width={width} onChange={vi.fn()} selectedIds={["t1"]} onSelect={vi.fn()} onEditText={vi.fn()} />);
    act(() => hit().onDragMove({ target: node(500, 400) }));
    expect(vi.mocked(snapBox).mock.calls.at(-1)?.[2]).toBe(threshold);
  });

  // Task 25: zoom 10% (128px wide) and 400% (5120px wide).
  it.each([[128, 50], [5120, 1.25]])("snap threshold stays 5 screen px at width %s (= %s stage units)", (width, threshold) => {
    render(<CanvasEditor canvas={canvas} occurrenceId="o" width={width} onChange={vi.fn()} selectedIds={["t1"]} onSelect={vi.fn()} onEditText={vi.fn()} />);
    act(() => hit().onDragMove({ target: node(500, 400) }));
    expect(vi.mocked(snapBox).mock.calls.at(-1)?.[2]).toBe(threshold);
  });

  it("at 100% a box 7 units from the centre line no longer snaps (5 px), 4 units still does", () => {
    const onChange = vi.fn();
    render(<CanvasEditor canvas={canvas} occurrenceId="o" width={1280} onChange={onChange} selectedIds={["t1"]} onSelect={vi.fn()} onEditText={vi.fn()} />);
    hit().onDragEnd({ target: node(640 + 7 + 100, 150) });
    expect(onChange.mock.calls.at(-1)?.[0].elements[0].x).toBe(647);
    hit().onDragEnd({ target: node(640 + 4 + 100, 150) });
    expect(onChange.mock.calls.at(-1)?.[0].elements[0].x).toBe(640);
  });
});
