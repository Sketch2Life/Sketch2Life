import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { drawLayout, WidgetBody } from "../WidgetLayer";
import { minSizeOf, overlayNotice, OVERLAY_NOTICE } from "../canvasModel";
import type { CanvasElement, CanvasWidget } from "../canvasTypes";

afterEach(cleanup);
const steps = [
  { text: "Vẽ đầu", strokes: [[[0, 0], [10, 10]]] as [number, number][][] },
  { text: "Vẽ tai", strokes: [[[10, 10], [20, 20]]] as [number, number][][] },
];
const drawing = (w: number, h: number): CanvasWidget => ({ id: "d", type: "WIDGET", x: 0, y: 0, w, h, rotation: 0, block: { type: "DRAW_STEPS", steps } });
const body = (el: CanvasElement) => render(<WidgetBody el={el} box={{ x: 0, y: 0, w: el.w, h: el.h, scale: 1 }} interactive />);

describe("a drawing widget is laid out by its own box", () => {
  it.each([[1152, 540, "wide"], [720, 400, "wide"], [1000, 250, "wide"], [300, 600, "tall"], [360, 220, "small"], [240, 200, "small"], [600, 200, "small"]])(
    "%i x %i is %s", (w, h, layout) => {
      expect(drawLayout(w, h)).toBe(layout);
      expect(body(drawing(w, h)).container.querySelector(".sb")!.classList.contains(`sb--draw-${layout}`)).toBe(true);
    });

  it("a small one keeps the picture and two step arrows only", () => {
    body(drawing(360, 220));
    expect(screen.getAllByRole("button").map((button) => button.getAttribute("aria-label"))).toEqual(["Bước trước", "Bước tiếp"]);
    expect(screen.getByText("Bước 1/2")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Bước tiếp" }));
    expect(screen.getByText("Bước 2/2")).toBeTruthy();
  });

  it("a wide one keeps every control", () => {
    body(drawing(1152, 540));
    for (const name of ["Bước trước", "Bước tiếp", "Xem lại nét vẽ", "Phóng to hình"]) expect(screen.getByRole("button", { name })).toBeTruthy();
  });

  it("is never made smaller than it can be read", () => {
    expect(minSizeOf(drawing(100, 100))).toEqual({ w: 240, h: 200 });
    expect(minSizeOf({ ...drawing(10, 10), block: { type: "VOCAB", items: [] } })).toBeNull();
  });
});

describe("the notice that widgets and videos stay on top", () => {
  const shape = (id: string, x = 0): CanvasElement => ({ id, type: "SHAPE", x, y: 0, w: 100, h: 100, rotation: 0, shape: "RECT", fill: "#000000", stroke: "none", stroke_width: 0, radius: 0 });
  const elements = [drawing(300, 300), shape("over"), shape("far", 900)];

  it("is given when something is raised above a widget it lies on, even if the list does not change", () => {
    expect(overlayNotice(elements, ["over"], "front")).toBe(OVERLAY_NOTICE);
    expect(overlayNotice(elements, ["over"], "forward")).toBe(OVERLAY_NOTICE);
  });
  it("is given for any restacking of a widget", () => {
    expect(overlayNotice(elements, ["d"], "back")).toBe(OVERLAY_NOTICE);
    expect(overlayNotice(elements, ["d"], "front")).toBe(OVERLAY_NOTICE);
  });
  it("is not given when the change shows", () => {
    expect(overlayNotice(elements, ["over"], "back")).toBeNull();
    expect(overlayNotice(elements, ["far"], "front")).toBeNull();
  });
});
