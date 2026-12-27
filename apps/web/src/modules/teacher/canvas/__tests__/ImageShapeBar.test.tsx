import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { SelectionBar } from "../SelectionBar";
import { newImage, newShape } from "../canvasModel";
import type { CanvasElement } from "../canvasTypes";

afterEach(cleanup);

function setup(element: CanvasElement) {
  const onPatch = vi.fn();
  const crop = { active: false, ready: true, start: vi.fn(), apply: vi.fn(), cancel: vi.fn(), reset: vi.fn() };
  render(<SelectionBar element={element} occurrenceId="o" onPatch={onPatch} onReorder={vi.fn()} onReplaceImage={vi.fn(() => true)} crop={crop} externalPosition />);
  return onPatch;
}
const press = (name: string) => fireEvent.click(screen.getByRole("button", { name }));
const names = () => screen.getAllByRole("button").map((b) => b.getAttribute("aria-label") ?? b.textContent);
const image = { ...newImage({ photo_id: "p" }, "", 2), id: "i" };

describe("image bar", () => {
  it("has replace, crop, flip, corners, border and opacity", () => {
    setup(image);
    expect(names()).toEqual(["Thay ảnh", "Cắt ảnh", "Lật ảnh", "Bo góc", "Viền", "Độ trong"]);
  });

  it("flips, rounds, borders and fades", () => {
    const onPatch = setup(image);
    press("Lật ảnh"); press("Lật ngang"); press("Lật dọc");
    press("Bo góc"); fireEvent.change(screen.getByRole("slider", { name: "Bo góc" }), { target: { value: "20" } });
    press("Viền"); press("Màu viền đỏ");
    press("Độ trong"); fireEvent.change(screen.getByRole("slider", { name: "Độ trong" }), { target: { value: "50" } });
    expect(onPatch.mock.calls.map((c) => c[0])).toEqual([{ flip_x: true }, { flip_y: true }, { radius: 20 }, { stroke: "#DC2626", stroke_width: 4 }, { opacity: 0.5 }]);
  });
});

describe("shape bar", () => {
  it("a rectangle has fill, border, corners and opacity; an ellipse has no corners", () => {
    setup({ ...newShape("RECT"), id: "r" });
    expect(names()).toEqual(["Màu nền", "Viền", "Bo góc", "Độ trong"]);
    cleanup();
    setup({ ...newShape("ELLIPSE"), id: "e" });
    expect(names()).toEqual(["Màu nền", "Viền", "Độ trong"]);
  });

  it("choosing a border colour or width makes the border visible", () => {
    const onPatch = setup({ ...newShape("RECT"), id: "r" });
    press("Viền");
    press("Màu viền đỏ");
    const width = screen.getByRole("spinbutton", { name: "Độ dày viền" });
    fireEvent.change(width, { target: { value: "8" } });
    fireEvent.blur(width);
    expect(onPatch.mock.calls.map((c) => c[0])).toEqual([{ stroke: "#DC2626", stroke_width: 4 }, { stroke: "#1F2937", stroke_width: 8 }]);
  });

  it.each(["LINE", "ARROW"] as const)("a %s has only its colour, thickness and opacity", (shape) => {
    const onPatch = setup({ ...newShape(shape), id: "l" });
    expect(names().filter((n) => n !== "Độ dày")).toEqual(["Màu đường", "Độ trong"]);
    press("Màu đường");
    press("Màu đường đỏ");
    expect(screen.queryByRole("button", { name: /Không/ })).toBeNull();
    expect(onPatch).toHaveBeenLastCalledWith({ stroke: "#DC2626" });
  });
});
