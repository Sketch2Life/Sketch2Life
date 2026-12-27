/// <reference types="node" />
import { readFileSync } from "node:fs";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ContextBar } from "../ContextBar";
import { BackgroundBar, MultiSelectionBar, SelectionBar } from "../SelectionBar";
import { barDensity } from "../useBarDensity";
import { newShape, newText } from "../canvasModel";
import type { CanvasElement } from "../canvasTypes";

afterEach(cleanup);
const css = readFileSync("src/modules/teacher/canvas/editor-chrome.css", "utf8");
const handlers = { onPatch: vi.fn(), onReorder: vi.fn(), onAlign: vi.fn() };
const names = (root: HTMLElement) => Array.from(root.querySelectorAll<HTMLElement>("button, select, input")).map((control) => control.getAttribute("aria-label") ?? control.textContent ?? "");
const order = (list: string[], ...wanted: string[]) => {
  const at = wanted.map((name) => list.findIndex((item) => item === name || item.startsWith(name)));
  expect(at.every((index) => index >= 0), `${wanted.join(" < ")} in ${list.join(" | ")}`).toBe(true);
  expect([...at].sort((a, b) => a - b)).toEqual(at);
};
const renderBar = (kind: string, children: React.ReactNode) => {
  render(<ContextBar kind={kind} width={1400} actions={<><button type="button" aria-label="Vị trí" /><button type="button" aria-label="Thêm thao tác phần tử" /></>}>{children}</ContextBar>);
  return screen.getByTestId("editor-ctxbar");
};

describe("ContextBar: controls per element type, in the planned order", () => {
  it("text: font, size − field +, colour, B I U S aA, alignment, list, spacing, effect, opacity, then Vị trí and ⋯", () => {
    const bar = renderBar("text", <SelectionBar element={{ ...newText(), id: "t" }} {...handlers} externalPosition />);
    order(names(bar), "Chọn phông chữ", "Giảm cỡ chữ", "Cỡ chữ", "Tăng cỡ chữ", "Màu chữ", "Đậm", "Nghiêng", "Gạch dưới", "Gạch ngang", "Chữ hoa", "Đổi căn lề", "Danh sách", "Giãn cách", "Hiệu ứng", "Độ trong", "Vị trí", "Thêm thao tác phần tử");
  });
  it("shape: fill, border, corner radius, opacity, then Vị trí and ⋯", () => {
    const rect = { ...newShape("RECT"), id: "s" } as CanvasElement;
    const bar = renderBar("shape", <SelectionBar element={rect} {...handlers} externalPosition />);
    order(names(bar), "Màu nền", "Viền", "Bo góc", "Độ trong", "Vị trí", "Thêm thao tác phần tử");
  });
  it("picture: Thay ảnh first, then Vị trí and ⋯", () => {
    const image = { id: "i", type: "IMAGE", x: 0, y: 0, w: 100, h: 100, rotation: 0, alt_text: "", photo_id: "p" } as CanvasElement;
    const bar = renderBar("image", <SelectionBar element={image} {...handlers} occurrenceId="o" onReplaceImage={() => true} externalPosition />);
    order(names(bar), "Thay ảnh", "Vị trí", "Thêm thao tác phần tử");
  });
  it("several: Căn chỉnh, Giãn đều, then Vị trí and ⋯ (the layer buttons live in Vị trí, not twice)", () => {
    const bar = renderBar("multi", <MultiSelectionBar count={3} onAlign={vi.fn()} onDistribute={vi.fn()} onArrange={vi.fn()} externalPosition />);
    order(names(bar), "Căn mép trái", "Giãn đều ngang", "Vị trí", "Thêm thao tác phần tử");
    expect(within(bar).queryByRole("button", { name: "Lên trên cùng" })).toBeNull();
  });
  it("nothing selected: the slide background, then Áp màu cho mọi slide", () => {
    const bar = renderBar("none", <BackgroundBar color="#FFFFFF" onPick={vi.fn()} onApplyAll={vi.fn()} />);
    order(names(bar), "Màu nền slide", "Áp dụng màu này cho mọi slide");
  });
});

describe("ContextBar: one fixed height for every selection type", () => {
  it("the frame is the same element with the same class whatever the kind, and the stylesheet fixes it at 44px", () => {
    const classes = new Set<string>();
    for (const kind of ["text", "image", "shape", "widget", "multi", "none"]) {
      const { unmount } = render(<ContextBar kind={kind} width={1400}><span /></ContextBar>);
      classes.add(screen.getByTestId("editor-ctxbar").className);
      unmount();
    }
    expect([...classes]).toEqual(["ed-canvas-ctx"]);
    expect(css).toMatch(/\.ed-canvas-ctx\s*\{[^}]*\bheight:\s*44px/);
    expect(css).not.toMatch(/\.ed-canvas-ctx\s*\{[^}]*(?:min-height|max-height|flex-wrap:\s*wrap)/);
    expect(css).toMatch(/\.ed-canvas-bar\s*\{[^}]*height:\s*100%/);
  });
});

describe("ContextBar density", () => {
  it.each([[0, "full"], [1100, "full"], [960, "full"], [959, "compact"], [520, "compact"], [519, "min"]])("%dpx is %s", (width, density) => {
    expect(barDensity(width)).toBe(density);
    render(<ContextBar kind="text" width={width}><span>controls</span></ContextBar>);
    expect(screen.getByTestId("editor-ctxbar").getAttribute("data-density")).toBe(density);
  });

  it("full and compact keep every control visible in the bar; min folds them behind one Chỉnh sửa button that keeps Vị trí and ⋯ in the bar", () => {
    const view = (width: number) => render(<ContextBar kind="text" width={width} actions={<button type="button">Vị trí</button>}><button type="button">Đậm</button></ContextBar>);
    for (const width of [1400, 1100]) {
      view(width);
      expect(screen.queryByRole("button", { name: "Chỉnh sửa" })).toBeNull();
      expect(screen.getByRole("button", { name: "Đậm" })).toBeTruthy();
      cleanup();
    }
    view(500);
    const toggle = screen.getByRole("button", { name: "Chỉnh sửa" });
    expect(toggle.getAttribute("aria-expanded")).toBe("false");
    expect(screen.queryByRole("button", { name: "Đậm" })).toBeNull();
    expect(screen.getByRole("button", { name: "Vị trí" })).toBeTruthy();
    fireEvent.click(toggle);
    expect(toggle.getAttribute("aria-expanded")).toBe("true");
    expect(screen.getByRole("button", { name: "Đậm" })).toBeTruthy();
    fireEvent.keyDown(screen.getByRole("button", { name: "Đậm" }), { key: "Escape" });
    expect(screen.queryByRole("button", { name: "Đậm" })).toBeNull();
    expect(document.activeElement).toBe(toggle);
  });

  it("the bar frame never wraps, and min is styled as a floating row under the bar", () => {
    expect(css).toMatch(/\.ed-context-controls\[data-collapsed\]\s*\{[^}]*position:\s*absolute/);
  });
});
