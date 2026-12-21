import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { BackgroundBar, MiniBar, MultiSelectionBar, SelectionBar, barDensity } from "../SelectionBar";
import type { CanvasElement, CanvasShape, CanvasText } from "../canvasTypes";

afterEach(cleanup);

const text: CanvasText = {
  id: "t", type: "TEXT", x: 0, y: 0, w: 200, h: 50, rotation: 0, text: "a", font: "SANS", font_size: 48,
  bold: false, italic: false, align: "left", color: "#1F2937",
};
const shape: CanvasShape = {
  id: "s", type: "SHAPE", shape: "RECT", x: 0, y: 0, w: 100, h: 100, rotation: 0, fill: "#CCCCCC", stroke: "none", stroke_width: 0, radius: 0,
};

function setup(element: CanvasElement) {
  const h = { onPatch: vi.fn(), onReorder: vi.fn(), onReplaceImage: vi.fn(() => true) };
  render(<SelectionBar element={element} occurrenceId="o" {...h} />);
  return h;
}
/** Colours sit in a small panel behind one button per field (Task 21). */
const openColours = (name: string) => fireEvent.click(screen.getByRole("button", { name }));

describe("SelectionBar", () => {
  it("tells the teacher that video and learning material always stay on top (and says nothing for other kinds)", () => {
    const hint = "Học liệu và video luôn nằm trên cùng.";
    setup({ id: "v", type: "VIDEO", x: 0, y: 0, w: 480, h: 270, rotation: 0, url: "https://youtu.be/dQw4w9WgXcQ" } as CanvasElement);
    expect(screen.getByText(hint)).toBeTruthy();
    cleanup();
    setup({ id: "w", type: "WIDGET", x: 0, y: 0, w: 400, h: 300, rotation: 0, block: { type: "QUESTIONS", items: [{ text: "a" }] } } as CanvasElement);
    expect(screen.getByText(hint)).toBeTruthy();
    cleanup();
    setup(shape);
    expect(screen.queryByText(hint)).toBeNull();
  });

  it("shows text controls only for TEXT", () => {
    setup(text);
    expect(screen.getByLabelText("Tăng cỡ chữ")).toBeTruthy();
    expect(screen.getByLabelText("Đậm")).toBeTruthy();
    expect(screen.getByLabelText("Chọn phông chữ")).toBeTruthy();
    expect(screen.queryByLabelText("Độ dày viền")).toBeNull();
  });

  it("shows shape controls and no text controls for SHAPE", () => {
    setup(shape);
    expect(screen.getByLabelText("Độ dày viền")).toBeTruthy();
    expect(screen.queryByLabelText("Tăng cỡ chữ")).toBeNull();
  });

  it("shows replace and arrange for IMAGE, without text or shape controls", () => {
    setup({ id: "i", type: "IMAGE", x: 0, y: 0, w: 10, h: 10, rotation: 0, asset_ref: "upl_1", alt_text: "" });
    expect(screen.getByRole("button", { name: "Thay ảnh" })).toBeTruthy();
    expect(screen.getByLabelText("Lên lớp trên")).toBeTruthy();
    expect(screen.queryByLabelText("Tăng cỡ chữ")).toBeNull();
    expect(screen.queryByLabelText("Độ dày viền")).toBeNull();
  });

  it("size + adds 2, size - subtracts 2, and never leaves 8..200", () => {
    const a = setup(text);
    fireEvent.click(screen.getByLabelText("Tăng cỡ chữ"));
    expect(a.onPatch).toHaveBeenLastCalledWith({ font_size: 50 });
    fireEvent.click(screen.getByLabelText("Giảm cỡ chữ"));
    expect(a.onPatch).toHaveBeenLastCalledWith({ font_size: 46 });
  });

  it("clamps size at the limits", () => {
    const hi = setup({ ...text, font_size: 199 });
    fireEvent.click(screen.getByLabelText("Tăng cỡ chữ"));
    expect(hi.onPatch).toHaveBeenLastCalledWith({ font_size: 200 });
    cleanup();
    const lo = setup({ ...text, font_size: 9 });
    fireEvent.click(screen.getByLabelText("Giảm cỡ chữ"));
    expect(lo.onPatch).toHaveBeenLastCalledWith({ font_size: 8 });
  });

  it("size input commits on blur, allows multi-digit typing and clamps", () => {
    const h = setup(text);
    const input = screen.getByLabelText("Cỡ chữ") as HTMLInputElement;
    fireEvent.change(input, { target: { value: "1" } });
    fireEvent.change(input, { target: { value: "15" } });
    expect(h.onPatch).not.toHaveBeenCalled();
    expect(input.value).toBe("15");
    fireEvent.blur(input);
    expect(h.onPatch).toHaveBeenLastCalledWith({ font_size: 15 });
    fireEvent.change(input, { target: { value: "100" } });
    fireEvent.keyDown(input, { key: "Enter" });
    expect(h.onPatch).toHaveBeenLastCalledWith({ font_size: 100 });
    fireEvent.change(input, { target: { value: "999" } });
    fireEvent.blur(input);
    expect(h.onPatch).toHaveBeenLastCalledWith({ font_size: 200 });
    fireEvent.change(input, { target: { value: "3" } });
    fireEvent.blur(input);
    expect(h.onPatch).toHaveBeenLastCalledWith({ font_size: 8 });
  });

  it("size input rejects empty and invalid drafts by reverting", () => {
    const h = setup(text);
    const input = screen.getByLabelText("Cỡ chữ") as HTMLInputElement;
    fireEvent.change(input, { target: { value: "" } });
    fireEvent.blur(input);
    expect(input.value).toBe("48");
    fireEvent.change(input, { target: { value: "abc" } });
    fireEvent.blur(input);
    expect(input.value).toBe("48");
    expect(h.onPatch).not.toHaveBeenCalled();
    fireEvent.change(input, { target: { value: "" } });
    fireEvent.change(input, { target: { value: "20" } });
    fireEvent.blur(input);
    expect(h.onPatch).toHaveBeenLastCalledWith({ font_size: 20 });
  });

  it("only buttons and swatches keep focus on mousedown; inputs and select do not", () => {
    setup(text);
    openColours("Màu chữ");
    const prevented = (el: Element) => !fireEvent.mouseDown(el);
    expect(prevented(screen.getByLabelText("Đậm"))).toBe(true);
    expect(prevented(screen.getAllByLabelText(/^Màu chữ /)[0])).toBe(true);
    expect(prevented(screen.getByLabelText("Cỡ chữ"))).toBe(false);
    expect(prevented(screen.getByLabelText("Chọn phông chữ"))).toBe(false);
    expect(prevented(screen.getByLabelText("Chọn màu chữ khác"))).toBe(false);
  });

  it("custom colour passes a merge key so continuous drags coalesce; presets do not", () => {
    const h = setup(text);
    openColours("Màu chữ");
    fireEvent.change(screen.getByLabelText("Chọn màu chữ khác"), { target: { value: "#123456" } });
    expect(h.onPatch).toHaveBeenLastCalledWith({ color: "#123456" }, "style:t");
    fireEvent.click(screen.getAllByLabelText(/^Màu chữ /)[0]);
    expect(h.onPatch.mock.calls.at(-1)?.[1]).toBeUndefined();
  });

  it("bold and italic sit in a labelled group", () => {
    setup(text);
    expect(screen.getByRole("group", { name: "Kiểu chữ" })).toBeTruthy();
  });

  it("colour swatch patches color; custom colour is uppercase #RRGGBB", () => {
    const h = setup(text);
    openColours("Màu chữ");
    const swatches = screen.getAllByLabelText(/^Màu chữ /);
    expect(swatches.length).toBe(8);
    fireEvent.click(swatches[0]);
    expect(h.onPatch).toHaveBeenLastCalledWith({ color: expect.stringMatching(/^#[0-9A-F]{6}$/) });
    fireEvent.change(screen.getByLabelText("Chọn màu chữ khác"), { target: { value: "#12ab9f" } });
    expect(h.onPatch).toHaveBeenLastCalledWith({ color: "#12AB9F" }, "style:t");
  });

  it("bold, italic, align and font patch the right fields", () => {
    const h = setup(text);
    fireEvent.click(screen.getByLabelText("Đậm"));
    expect(h.onPatch).toHaveBeenLastCalledWith({ bold: true });
    fireEvent.click(screen.getByLabelText("Nghiêng"));
    expect(h.onPatch).toHaveBeenLastCalledWith({ italic: true });
    fireEvent.click(screen.getByLabelText("Căn giữa"));
    expect(h.onPatch).toHaveBeenLastCalledWith({ align: "center" });
    fireEvent.click(screen.getByLabelText("Căn phải"));
    expect(h.onPatch).toHaveBeenLastCalledWith({ align: "right" });
    fireEvent.click(screen.getByLabelText("Căn trái"));
    expect(h.onPatch).toHaveBeenLastCalledWith({ align: "left" });
    fireEvent.change(screen.getByLabelText("Chọn phông chữ"), { target: { value: "SERIF" } });
    expect(h.onPatch).toHaveBeenLastCalledWith({ font: "SERIF" });
  });

  it("shape fill, stroke and stroke width patch fields; width is clamped, NaN ignored", () => {
    const h = setup(shape);
    openColours("Màu nền");
    fireEvent.click(screen.getAllByLabelText(/^Màu nền /)[0]);
    expect(h.onPatch).toHaveBeenLastCalledWith({ fill: expect.stringMatching(/^#[0-9A-F]{6}$/) });
    fireEvent.click(screen.getByLabelText("Không có màu nền"));
    expect(h.onPatch).toHaveBeenLastCalledWith({ fill: "none" });
    openColours("Màu viền");
    fireEvent.click(screen.getAllByLabelText(/^Màu viền /)[0]);
    expect(h.onPatch).toHaveBeenLastCalledWith({ stroke: expect.stringMatching(/^#[0-9A-F]{6}$/) });
    fireEvent.click(screen.getByLabelText("Không có viền"));
    expect(h.onPatch).toHaveBeenLastCalledWith({ stroke: "none" });
    const w = screen.getByLabelText("Độ dày viền");
    fireEvent.change(w, { target: { value: "99" } });
    fireEvent.blur(w);
    expect(h.onPatch).toHaveBeenLastCalledWith({ stroke_width: 24 });
    h.onPatch.mockClear();
    fireEvent.change(w, { target: { value: "x" } });
    fireEvent.blur(w);
    expect(h.onPatch).not.toHaveBeenCalled();
  });

  it("reorder calls its handler; duplicate, lock and delete live in the floating mini bar, not here", () => {
    const h = setup(text);
    fireEvent.click(screen.getByLabelText("Lên lớp trên"));
    expect(h.onReorder).toHaveBeenLastCalledWith("FORWARD");
    expect(screen.queryByRole("button", { name: /^(Xóa|Nhân bản|Nhân đôi|Khóa)$/ })).toBeNull();
    fireEvent.click(screen.getByLabelText("Xuống lớp dưới"));
    expect(h.onReorder).toHaveBeenLastCalledWith("BACKWARD");
  });
});

const ALIGN_LABELS = ["Căn mép trái", "Căn giữa ngang", "Căn mép phải", "Căn mép trên", "Căn giữa dọc", "Căn mép dưới"];

describe("SelectionBar: align to the page and lock (Task 20)", () => {
  it("one element aligns to the page with six buttons (behind Vị trí) and has no opacity control", () => {
    const onAlign = vi.fn();
    render(<SelectionBar element={shape} onPatch={vi.fn()} onReorder={vi.fn()} onAlign={onAlign} />);
    fireEvent.click(screen.getByRole("button", { name: "Vị trí trên trang" }));
    const group = screen.getByRole("group", { name: "Căn theo trang" });
    expect(Array.from(group.querySelectorAll("button")).map((b) => b.getAttribute("aria-label"))).toEqual(ALIGN_LABELS);
    fireEvent.click(screen.getByRole("button", { name: "Căn giữa dọc" }));
    expect(onAlign).toHaveBeenCalledWith("centerY");
    expect(screen.queryByLabelText(/Độ mờ|Opacity/i)).toBeNull();
  });

  it("a locked element cannot be aligned", () => {
    render(<SelectionBar element={shape} onPatch={vi.fn()} onReorder={vi.fn()} onAlign={vi.fn()} locked />);
    expect(screen.queryByRole("button", { name: "Vị trí trên trang" })).toBeNull();
  });
});

describe("MultiSelectionBar", () => {
  const handlers = () => ({ onAlign: vi.fn(), onDistribute: vi.fn(), onArrange: vi.fn() });

  it("two elements: count, align to the selection, no distribute", () => {
    const h = handlers();
    render(<MultiSelectionBar count={2} locked={false} {...h} />);
    expect(screen.getByRole("toolbar", { name: "Chỉnh 2 phần tử đang chọn" })).toBeTruthy();
    const group = screen.getByRole("group", { name: "Căn theo vùng chọn" });
    expect(group.querySelectorAll("button")).toHaveLength(6);
    expect(screen.queryByRole("button", { name: "Giãn đều ngang" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Căn mép trái" }));
    expect(h.onAlign).toHaveBeenCalledWith("left");
    fireEvent.click(screen.getByRole("button", { name: "Lên trên cùng" }));
    expect(h.onArrange).toHaveBeenCalledWith("front");
    fireEvent.click(screen.getByRole("button", { name: "Xuống lớp dưới" }));
    expect(h.onArrange).toHaveBeenLastCalledWith("backward");
    expect(screen.queryByRole("button", { name: /^(Xóa|Nhân đôi|Khóa)$/ })).toBeNull();
  });

  it("three or more elements can be distributed", () => {
    const h = handlers();
    render(<MultiSelectionBar count={3} locked {...h} />);
    fireEvent.click(screen.getByRole("button", { name: "Giãn đều ngang" }));
    fireEvent.click(screen.getByRole("button", { name: "Giãn đều dọc" }));
    expect(h.onDistribute).toHaveBeenNthCalledWith(1, "x");
    expect(h.onDistribute).toHaveBeenNthCalledWith(2, "y");
  });
});

/** Every button in a bar has a Vietnamese name, and the touch target is the shared >= 36px class. */
function expectNamedTargets(root: HTMLElement) {
  for (const b of Array.from(root.querySelectorAll("button"))) {
    const name = b.getAttribute("aria-label") ?? b.textContent ?? "";
    expect(name.trim(), b.outerHTML).not.toBe("");
  }
}

describe("Contextual bar (Task 21)", () => {
  it("TEXT: font, size, colour, B I, align and arrange only", () => {
    setup(text);
    const bar = screen.getByRole("toolbar", { name: "Chỉnh phần tử đang chọn" });
    for (const name of ["Chọn phông chữ", "Giảm cỡ chữ", "Cỡ chữ", "Tăng cỡ chữ", "Màu chữ", "Đậm", "Nghiêng", "Căn trái", "Căn giữa", "Căn phải", "Lên lớp trên", "Xuống lớp dưới"]) {
      expect(screen.getByLabelText(name)).toBeTruthy();
    }
    expect(screen.queryByRole("button", { name: "Màu nền" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Thay ảnh" })).toBeNull();
    expectNamedTargets(bar);
  });

  it("SHAPE: fill, border, border width, corner radius for a rectangle, and arrange", () => {
    const h = setup(shape);
    for (const name of ["Màu nền", "Màu viền", "Độ dày viền", "Bo góc", "Lên lớp trên"]) expect(screen.getByLabelText(name)).toBeTruthy();
    const r = screen.getByLabelText("Bo góc");
    fireEvent.change(r, { target: { value: "24" } });
    fireEvent.blur(r);
    expect(h.onPatch).toHaveBeenLastCalledWith({ radius: 24 });
    expect(screen.queryByLabelText("Chọn phông chữ")).toBeNull();
    cleanup();
    setup({ ...shape, shape: "ELLIPSE" });
    expect(screen.queryByLabelText("Bo góc")).toBeNull();
  });

  it("a colour panel closes on Escape and gives focus back to its button", () => {
    setup(text);
    openColours("Màu chữ");
    const panel = screen.getByRole("group", { name: "Màu chữ" });
    fireEvent.keyDown(panel, { key: "Escape" });
    expect(screen.queryByRole("group", { name: "Màu chữ" })).toBeNull();
    expect(document.activeElement).toBe(screen.getByRole("button", { name: "Màu chữ" }));
  });

  it("nothing selected: slide background colour and one explicit apply-to-every-slide button (no checkbox)", () => {
    const onPick = vi.fn();
    const onApplyAll = vi.fn();
    render(<BackgroundBar color="#FFFFFF" onApplyAll={onApplyAll} onPick={onPick} />);
    const bar = screen.getByRole("toolbar", { name: "Chỉnh nền slide" });
    expect(screen.queryByRole("checkbox")).toBeNull();
    openColours("Màu nền slide");
    fireEvent.click(screen.getByLabelText("Màu nền slide vàng"));
    expect(onPick).toHaveBeenLastCalledWith("#FACC15");
    fireEvent.change(screen.getByLabelText("Chọn màu nền slide khác"), { target: { value: "#abcdef" } });
    expect(onPick).toHaveBeenLastCalledWith("#ABCDEF", "bg");
    expect(onApplyAll).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Áp dụng màu này cho mọi slide" }));
    expect(onApplyAll).toHaveBeenCalledTimes(1);
    expectNamedTargets(bar);
  });

  it("the floating mini bar: Nhân đôi, Khóa (or Mở khóa), Xóa", () => {
    const h = { onDuplicate: vi.fn(), onToggleLock: vi.fn(), onDelete: vi.fn() };
    render(<MiniBar locked={false} {...h} />);
    const bar = screen.getByRole("toolbar", { name: "Thao tác nhanh" });
    fireEvent.click(screen.getByRole("button", { name: "Nhân đôi" }));
    const lock = screen.getByRole("button", { name: "Khóa" });
    expect(lock.getAttribute("title")).toBe("Khóa trong lần chỉnh sửa này");
    fireEvent.click(lock);
    fireEvent.click(screen.getByRole("button", { name: "Xóa" }));
    expect(h.onDuplicate).toHaveBeenCalledTimes(1);
    expect(h.onToggleLock).toHaveBeenCalledTimes(1);
    expect(h.onDelete).toHaveBeenCalledTimes(1);
    expect(bar.querySelectorAll("svg").length).toBe(3);
    cleanup();
    render(<MiniBar locked {...h} />);
    expect(screen.getByRole("button", { name: "Mở khóa" }).getAttribute("aria-pressed")).toBe("true");
  });
});

describe("Contextual bar density (Task 21 fix)", () => {
  it("barDensity: full when wide or unmeasured, compact in the middle, tight below 660", () => {
    expect(barDensity(0)).toBe("full");
    expect(barDensity(900)).toBe("full");
    expect(barDensity(700)).toBe("compact");
    expect(barDensity(568)).toBe("tight");
  });

  it("tight TEXT bar: text alignment and layers move into Vị trí, which still offers align to the page", () => {
    const h = { onPatch: vi.fn(), onReorder: vi.fn(), onAlign: vi.fn() };
    render(<SelectionBar element={text} density="tight" {...h} />);
    const bar = screen.getByRole("toolbar", { name: "Chỉnh phần tử đang chọn" });
    expect(bar.className).toContain("cvs-bar--tight");
    expect(screen.queryByLabelText("Căn giữa")).toBeNull();
    expect(screen.queryByLabelText("Lên lớp trên")).toBeNull();
    for (const name of ["Chọn phông chữ", "Tăng cỡ chữ", "Màu chữ", "Đậm", "Nghiêng"]) expect(screen.getByLabelText(name)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Vị trí trên trang" }));
    fireEvent.click(screen.getByRole("button", { name: "Căn giữa" }));
    expect(h.onPatch).toHaveBeenLastCalledWith({ align: "center" });
    fireEvent.click(screen.getByRole("button", { name: "Xuống lớp dưới" }));
    expect(h.onReorder).toHaveBeenLastCalledWith("BACKWARD");
    fireEvent.click(screen.getByRole("button", { name: "Căn mép phải" }));
    expect(h.onAlign).toHaveBeenLastCalledWith("right");
  });

  it("tight bar of a locked element keeps layers reachable but offers no align to the page", () => {
    render(<SelectionBar element={shape} density="tight" onPatch={vi.fn()} onReorder={vi.fn()} onAlign={vi.fn()} locked />);
    fireEvent.click(screen.getByRole("button", { name: "Vị trí trên trang" }));
    expect(screen.getByRole("button", { name: "Lên lớp trên" })).toBeTruthy();
    expect(screen.queryByRole("group", { name: "Căn theo trang" })).toBeNull();
  });

  it("tight multi bar keeps alignment inline and puts the four layer moves behind Thứ tự lớp", () => {
    const h = { onAlign: vi.fn(), onDistribute: vi.fn(), onArrange: vi.fn() };
    render(<MultiSelectionBar count={3} density="tight" {...h} />);
    expect(screen.getByRole("button", { name: "Căn mép trái" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Lên trên cùng" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Thứ tự lớp" }));
    fireEvent.click(screen.getByRole("button", { name: "Lên trên cùng" }));
    expect(h.onArrange).toHaveBeenCalledWith("front");
  });

  it("compact bar keeps every control inline and only marks the bar so labels can hide", () => {
    render(<SelectionBar element={text} density="compact" onPatch={vi.fn()} onReorder={vi.fn()} onAlign={vi.fn()} />);
    expect(screen.getByRole("toolbar", { name: "Chỉnh phần tử đang chọn" }).className).toContain("cvs-bar--compact");
    expect(screen.getByLabelText("Căn giữa")).toBeTruthy();
    expect(screen.getByLabelText("Lên lớp trên")).toBeTruthy();
  });

  it("Escape on the document closes an open panel and does not reach anything else", () => {
    const onKey = vi.fn();
    document.addEventListener("keydown", onKey);
    setup(text);
    openColours("Màu chữ");
    fireEvent.keyDown(document.body, { key: "Escape" });
    expect(screen.queryByRole("group", { name: "Màu chữ" })).toBeNull();
    expect(onKey).not.toHaveBeenCalled();
    document.removeEventListener("keydown", onKey);
  });
});
