import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { LessonColours } from "../bars/barParts";
import { TextBar } from "../bars/TextBar";
import { newText } from "../canvasModel";
import type { CanvasText } from "../canvasTypes";

afterEach(() => { cleanup(); vi.useRealTimers(); });

const t = (patch: Partial<CanvasText> = {}): CanvasText => ({ ...newText(), text: "a\nb", ...patch });

function setup(elements: CanvasText[], colours: string[] = []) {
  const patches: Partial<CanvasText>[][] = [];
  const h = { patches, keys: [] as (string | undefined)[], onNotice: vi.fn() };
  render(<LessonColours.Provider value={colours}><TextBar elements={elements} onNotice={h.onNotice} apply={(change, key) => { patches.push(elements.map(change)); h.keys.push(key); }} /></LessonColours.Provider>);
  return h;
}
const press = (name: string) => fireEvent.click(screen.getByRole("button", { name }));

describe("TextBar", () => {
  it("has the controls in the planned order", () => {
    setup([t()]);
    const names = screen.getAllByRole("button").map((b) => b.getAttribute("aria-label"));
    expect(names).toEqual(["Chọn phông chữ", "Giảm cỡ chữ", "Tăng cỡ chữ", "Màu chữ", "Đậm", "Nghiêng", "Gạch dưới", "Gạch ngang", "Chữ hoa", "Đổi căn lề", "Danh sách", "Giãn cách", "Hiệu ứng", "Độ trong"]);
  });

  it("toggles underline, strikethrough and capitals without touching the text", () => {
    const h = setup([t({ strike: true })]);
    press("Gạch dưới"); press("Gạch ngang"); press("Chữ hoa");
    expect(h.patches).toEqual([[{ underline: true }], [{ strike: false }], [{ uppercase: true }]]);
  });

  it("applies to every selected text: on only when all have it, size steps from each one's own size", () => {
    const h = setup([t({ bold: true, font_size: 20 }), t({ bold: false, font_size: 40 })]);
    expect(screen.getByRole("button", { name: "Đậm" }).getAttribute("aria-pressed")).toBe("false");
    press("Đậm"); press("Tăng cỡ chữ");
    expect(h.patches).toEqual([[{ bold: true }, { bold: true }], [{ font_size: 22 }, { font_size: 42 }]]);
  });

  it("cycles alignment with one button", () => {
    const h = setup([t({ align: "right" })]);
    press("Đổi căn lề");
    expect(h.patches).toEqual([[{ align: "left" }]]);
  });

  it("adds list prefixes, and refuses with a notice past 600 characters", () => {
    const h = setup([t()]);
    press("Danh sách");
    expect(h.patches).toEqual([[{ text: "• a\n• b" }]]);
    cleanup();
    const full = setup([t({ text: "x".repeat(599) })]);
    press("Danh sách");
    expect(full.patches).toEqual([]);
    expect(full.onNotice).toHaveBeenCalledWith(expect.stringContaining("600"));
  });

  it("spacing and opacity sliders pass a merge key so one drag is one step", () => {
    const h = setup([t()]);
    press("Giãn cách");
    fireEvent.change(screen.getByRole("slider", { name: "Giãn chữ" }), { target: { value: "8" } });
    fireEvent.change(screen.getByRole("slider", { name: "Giãn dòng" }), { target: { value: "2" } });
    press("Độ trong");
    fireEvent.change(screen.getByRole("slider", { name: "Độ trong" }), { target: { value: "40" } });
    expect(h.patches).toEqual([[{ letter_spacing: 8 }], [{ line_height: 2 }], [{ opacity: 0.4 }]]);
    expect(h.keys.every(Boolean)).toBe(true);
  });

  it("effects: none, shadow, highlight and its colour", () => {
    const h = setup([t({ effect: "HIGHLIGHT" })]);
    press("Hiệu ứng");
    press("Bóng"); press("Không hiệu ứng");
    fireEvent.click(screen.getByRole("button", { name: "Màu hiệu ứng đỏ" }));
    expect(h.patches).toEqual([[{ effect: "SHADOW", effect_color: undefined }], [{ effect: undefined, effect_color: undefined }], [{ effect_color: "#DC2626" }]]);
  });

  it("the colour panel lists the lesson's colours, 24 swatches and a hex field that refuses bad codes", () => {
    const h = setup([t()], ["#123456"]);
    press("Màu chữ");
    const lesson = screen.getByRole("group", { name: "Màu trong bài" });
    fireEvent.click(within(lesson).getByRole("button", { name: "Màu chữ trong bài #123456" }));
    expect(within(screen.getByRole("group", { name: "Màu chữ" })).getAllByRole("button")).toHaveLength(24);
    const hex = screen.getByRole("textbox", { name: "Mã màu chữ" });
    fireEvent.change(hex, { target: { value: "#12zz" } });
    fireEvent.keyDown(hex, { key: "Enter" });
    expect(hex.getAttribute("aria-invalid")).toBe("true");
    fireEvent.change(hex, { target: { value: "abcdef" } });
    fireEvent.keyDown(hex, { key: "Enter" });
    expect(hex.getAttribute("aria-invalid")).toBe("false");
    expect(h.patches).toEqual([[{ color: "#123456" }], [{ color: "#ABCDEF" }]]);
  });

  it("no tooltip while a menu is open", () => {
    vi.useFakeTimers();
    setup([t()]);
    const button = screen.getByRole("button", { name: "Chọn phông chữ" });
    fireEvent.click(button);
    fireEvent.mouseEnter(button);
    vi.advanceTimersByTime(1000);
    expect(screen.queryByRole("tooltip")).toBeNull();
  });
});

describe("TextBar: mixed values and bad codes", () => {
  it("shows a dash for different sizes and unlit toggles for different styles and fonts", () => {
    setup([t({ font_size: 20, bold: true }), t({ font_size: 40, font_family: "LORA" })]);
    const size = screen.getByRole("spinbutton", { name: "Cỡ chữ" }) as HTMLInputElement;
    expect(size.value).toBe("");
    expect(size.placeholder).toBe("–");
    // Lit only when every text is bold.
    expect(screen.getByRole("button", { name: "Đậm" }).getAttribute("aria-pressed")).toBe("false");
    expect(screen.getByRole("button", { name: "Nghiêng" }).getAttribute("aria-pressed")).toBe("false");
    expect(screen.getByRole("button", { name: "Chọn phông chữ" }).textContent).toContain("Nhiều phông");
  });

  it("marks a code that cannot become valid at once, and says what a code looks like", () => {
    setup([t()]);
    press("Màu chữ");
    const hex = screen.getByRole("textbox", { name: "Mã màu chữ" });
    fireEvent.change(hex, { target: { value: "#12" } });
    expect(screen.queryByRole("alert")).toBeNull();
    fireEvent.change(hex, { target: { value: "#12z" } });
    expect(screen.getByRole("alert").textContent).toBe("Mã màu có dạng #RRGGBB");
  });

  it("effect choices show a sample and their name", () => {
    setup([t()]);
    press("Hiệu ứng");
    for (const name of ["Không", "Bóng", "Nền màu"]) expect(screen.getByRole("group", { name: "Kiểu hiệu ứng" }).textContent).toContain(`Aa${name}`);
  });
});
