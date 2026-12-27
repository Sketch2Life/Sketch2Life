import { readFileSync } from "node:fs";
import { cleanup, fireEvent, render } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { BackgroundBar, MultiSelectionBar, SelectionBar, type BarDensity } from "../SelectionBar";
import { BarRoom } from "../bars/barParts";
import { splitItems, type BarItem } from "../bars/FitRow";
import { newImage, newShape, newText } from "../canvasModel";
import type { CanvasElement, CanvasText } from "../canvasTypes";

afterEach(cleanup);

const image = { ...newImage({ photo_id: "p" }, "", 2), id: "i", crop: { x: 0, y: 0, w: 0.5, h: 1 } };
const text = { ...newText(), id: "t" } as CanvasText;
const elements: CanvasElement[] = [text, { ...newShape("RECT"), id: "r" }, { ...newShape("LINE"), id: "l" }, image];
const crop = (active: boolean) => ({ active, ready: true, start: vi.fn(), apply: vi.fn(), cancel: vi.fn(), reset: vi.fn() });
const h = { onPatch: vi.fn(), onReorder: vi.fn(), onAlign: vi.fn(), onReplaceImage: vi.fn(() => true), onCircle: vi.fn() };
const brush = { active: false, toggle: vi.fn() };
const multi = { count: 3, onAlign: vi.fn(), onDistribute: vi.fn(), onArrange: vi.fn() };

/** Every bar there is, with everything it can hold. */
const bars = (density: BarDensity) => [
  ...elements.map((element) => <SelectionBar element={element} density={density} crop={crop(false)} brush={brush} {...h} />),
  <SelectionBar element={image} density={density} crop={crop(true)} {...h} />,
  <MultiSelectionBar {...multi} density={density} />,
  <MultiSelectionBar {...multi} density={density} text={{ elements: [text, text], apply: vi.fn() }} />,
  <BackgroundBar color="#FFFFFF" density={density} onPick={vi.fn()} onApplyAll={vi.fn()} />,
];

/** A picture, or a word that the narrow-bar rule cannot hide. */
function showsSomething(button: Element) {
  if (button.querySelector("svg") || button.className.includes("swatch")) return true;
  const copy = button.cloneNode(true) as Element;
  for (const hidden of [...copy.querySelectorAll("span")].filter((span) => span.classList.contains("ed-canvas-bar__txt"))) {
    if (hidden.previousElementSibling?.tagName.toLowerCase() === "svg") hidden.remove();
  }
  const paint = [...button.querySelectorAll("span")].some((span) => /chip|__ink/.test(span.className));
  return Boolean(copy.textContent?.trim()) || paint;
}

describe("no blank buttons", () => {
  it("a word is hidden only when an icon stands before it", () => {
    const css = readFileSync("src/modules/teacher/canvas/editor-chrome.css", "utf8");
    const rules = [...css.matchAll(/([^{}]*)\{[^{}]*display:\s*none[^{}]*\}/g)].flatMap((m) => m[1].split(",")).filter((s) => s.includes("ed-canvas-bar__txt"));
    expect(rules.length).toBeGreaterThan(0);
    for (const selector of rules) expect(selector).toMatch(/svg ~ \.ed-canvas-bar__txt/);
  });

  it.each(["full", "compact", "min"] as const)("every button of every bar shows a word or an icon (%s, with and without room)", (density) => {
    for (const room of [Number.POSITIVE_INFINITY, 200]) {
      for (const bar of bars(density)) {
        const view = render(<BarRoom.Provider value={room}>{bar}</BarRoom.Provider>);
        const more = view.queryByRole("button", { name: "Thêm công cụ" });
        if (more) fireEvent.click(more);
        for (const button of view.container.querySelectorAll("button")) expect(showsSomething(button), button.outerHTML).toBe(true);
        view.unmount();
      }
    }
  });
});

describe("one row: what does not fit goes into ⋯", () => {
  const item = (id: string, w: number, keep = false, sep = false): BarItem => ({ id, w, keep, sep, node: id });
  const ids = (list: BarItem[]) => list.map((i) => i.id);

  it("moves the last ones that may leave, and tidies the dividers", () => {
    const items = [item("a", 100, true), item("s1", 9, false, true), item("b", 36), item("s2", 9, false, true), item("c", 36), item("d", 36, true)];
    expect(splitItems(items, 1000).more).toEqual([]);
    const tight = splitItems(items, 190);
    expect(ids(tight.shown)).toEqual(["a", "s1", "d"]);
    expect(ids(tight.more)).toEqual(["b", "c"]);
  });

  const shown = (element: CanvasElement, room: number) => {
    const view = render(<BarRoom.Provider value={room}><SelectionBar element={element} crop={crop(false)} brush={brush} externalPosition {...h} /></BarRoom.Provider>);
    const names = [...view.container.querySelectorAll("button, input")].map((b) => b.getAttribute("aria-label") ?? b.textContent);
    return { view, names };
  };

  it("never hides font, size, colour, B I U S; replace and crop; or the fill", () => {
    const t = shown(text, 100);
    expect(t.names).toEqual(["Chọn phông chữ", "Giảm cỡ chữ", "Cỡ chữ", "Tăng cỡ chữ", "Màu chữ", "Đậm", "Nghiêng", "Gạch dưới", "Gạch ngang", "Thêm công cụ"]);
    fireEvent.click(t.view.getByRole("button", { name: "Thêm công cụ" }));
    for (const name of ["Chữ hoa", "Đổi căn lề", "Danh sách", "Giãn cách", "Hiệu ứng", "Độ trong", "Sao chép kiểu"]) {
      expect(t.view.getByRole("button", { name }).textContent).toContain(name);
    }
    // A panel button opens in place inside the menu.
    fireEvent.click(t.view.getByRole("button", { name: "Độ trong" }));
    expect(t.view.getByRole("slider", { name: "Độ trong" })).toBeTruthy();
    cleanup();
    expect(shown(image, 100).names).toEqual(["Thay ảnh", "Cắt ảnh", "Bỏ cắt", "Thêm công cụ"]);
    cleanup();
    expect(shown(elements[1], 10).names).toEqual(["Màu nền", "Thêm công cụ"]);
  });
});
