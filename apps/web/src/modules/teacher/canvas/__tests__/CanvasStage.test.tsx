import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("react-konva", () => import("../__mocks__/react-konva"));
vi.mock("../useCanvasImage", () => ({ useCanvasImage: () => null }));

import { CanvasStage } from "../CanvasStage";
import type { CanvasBlock } from "../canvasTypes";

const base = { x: 100, y: 50, w: 200, h: 100, rotation: 30 };
const canvas: CanvasBlock = {
  type: "CANVAS",
  background: "#FFF4D6",
  elements: [
    { ...base, id: "t1", type: "TEXT", text: "Xin chào", font: "SANS", font_size: 32, bold: true, italic: false, align: "left", color: "#112233" },
    { ...base, id: "s1", type: "SHAPE", shape: "RECT", fill: "#FF0000", stroke: "none", stroke_width: 0, radius: 0 },
    { ...base, id: "w1", type: "WIDGET", block: { type: "PHOTO", photo_id: "p1" } as never },
  ],
};

const groups = (container: HTMLElement) => Array.from(container.querySelectorAll('[data-konva="Group"]'));

describe("CanvasStage", () => {
  it("draws elements in order and sizes the stage 16:9", () => {
    const { container } = render(<CanvasStage canvas={canvas} occurrenceId="o" width={640} renderWidget={() => null} />);
    expect(groups(container).map((g) => g.getAttribute("data-id"))).toEqual(["t1", "s1"]);
    const stage = container.querySelector('[data-konva="Stage"]')!;
    expect(stage.getAttribute("data-width")).toBe("640");
    expect(stage.getAttribute("data-height")).toBe("360");
    expect(stage.getAttribute("data-scalex")).toBe("0.5");
  });

  it("applies the background colour", () => {
    const { container } = render(<CanvasStage canvas={canvas} occurrenceId="o" width={640} />);
    const bg = container.querySelector('[data-konva="Rect"]')!;
    expect(bg.getAttribute("data-fill")).toBe("#FFF4D6");
    expect(bg.getAttribute("data-width")).toBe("1280");
  });

  it("passes rotation and box to each node (rotation about the centre)", () => {
    const { container } = render(<CanvasStage canvas={canvas} occurrenceId="o" width={640} renderWidget={() => null} />);
    const g = groups(container)[0];
    expect(g.getAttribute("data-rotation")).toBe("30");
    expect(g.getAttribute("data-x")).toBe("200");
    expect(g.getAttribute("data-y")).toBe("100");
    expect(g.getAttribute("data-width")).toBe("200");
  });

  it("reports widgets through renderWidget and draws nothing for them in Konva", () => {
    const renderWidget = vi.fn(() => <span>widget-body</span>);
    const { container } = render(<CanvasStage canvas={canvas} occurrenceId="o" width={640} renderWidget={renderWidget} />);
    expect(renderWidget).toHaveBeenCalledTimes(1);
    expect(renderWidget.mock.calls[0][1]).toEqual({ x: 50, y: 25, w: 100, h: 50, scale: 0.5 });
    expect(screen.getByText("widget-body")).toBeTruthy();
    expect(container.querySelector('[data-id="w1"]')).toBeNull();
  });

  it("shows a placeholder for widgets when no renderWidget is given", () => {
    const { container } = render(<CanvasStage canvas={canvas} occurrenceId="o" width={640} />);
    expect(container.querySelector('[data-id="w1"]')).not.toBeNull();
  });
});
