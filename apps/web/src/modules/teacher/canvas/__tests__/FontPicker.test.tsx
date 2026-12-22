import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { FontPicker } from "../bars/FontPicker";

beforeEach(() => vi.useFakeTimers());
afterEach(() => { cleanup(); vi.useRealTimers(); });

function setup(used: Parameters<typeof FontPicker>[0]["used"] = []) {
  const h = { onPick: vi.fn(), onPreview: vi.fn() };
  const view = render(<><FontPicker value="BE_VIETNAM_PRO" used={used} {...h} /><p>ngoài</p></>);
  return { ...h, view };
}
const button = () => screen.getByRole("button", { name: "Chọn phông chữ" });
const open = () => fireEvent.click(button());
const search = () => screen.getByRole("combobox", { name: "Tìm phông chữ" });
const option = (name: string) => screen.getByRole("option", { name });
const wait = (ms: number) => act(() => { vi.advanceTimersByTime(ms); });
const key = (name: string) => fireEvent.keyDown(search(), { key: name });

describe("FontPicker", () => {
  it("shows the current font name in that font and lists all 18 by their real names, each in its own face", () => {
    setup();
    expect(button().textContent).toContain("Be Vietnam Pro");
    expect(button().style.fontFamily).toContain("Be Vietnam Pro");
    expect(screen.queryByRole("listbox")).toBeNull();
    open();
    expect(screen.getAllByRole("option")).toHaveLength(18);
    expect(option("Playfair Display").style.fontFamily).toContain("Playfair Display");
    expect(option("Be Vietnam Pro").getAttribute("aria-selected")).toBe("true");
    expect(document.activeElement).toBe(search());
    expect(screen.queryByText("Đang dùng trong bài")).toBeNull();
  });

  it("puts the fonts used in the lesson in their own group on top", () => {
    setup(["LORA", "MALI"]);
    open();
    const group = screen.getByRole("group", { name: "Đang dùng trong bài" });
    expect(within(group).getAllByRole("option").map((o) => o.textContent)).toEqual(["Lora", "Mali"]);
    expect(screen.getAllByRole("option")).toHaveLength(20);
  });

  it("filters by name", () => {
    setup();
    open();
    fireEvent.change(search(), { target: { value: "  Máli" } });
    expect(screen.getAllByRole("option").map((o) => o.textContent)).toEqual(["Mali"]);
    fireEvent.change(search(), { target: { value: "xyz" } });
    expect(screen.queryByRole("option")).toBeNull();
    expect(screen.getByText("Không tìm thấy phông chữ")).toBeTruthy();
  });

  it("previews after 150 ms of hover and restores on leaving, without picking", () => {
    const h = setup();
    open();
    fireEvent.mouseEnter(option("Lora"));
    wait(149);
    expect(h.onPreview).not.toHaveBeenCalled();
    wait(1);
    expect(h.onPreview).toHaveBeenLastCalledWith("LORA");
    fireEvent.mouseLeave(screen.getByRole("listbox"));
    expect(h.onPreview).toHaveBeenLastCalledWith(null);
    fireEvent.mouseEnter(option("Mali"));
    fireEvent.mouseLeave(screen.getByRole("listbox"));
    wait(500);
    expect(h.onPreview).toHaveBeenLastCalledWith(null);
    expect(h.onPick).not.toHaveBeenCalled();
  });

  it("picking restores the preview, reports once and closes", () => {
    const h = setup();
    open();
    fireEvent.click(option("Mali"));
    expect(h.onPick).toHaveBeenCalledTimes(1);
    expect(h.onPick).toHaveBeenCalledWith("MALI");
    expect(h.onPreview).toHaveBeenLastCalledWith(null);
    expect(screen.queryByRole("listbox")).toBeNull();
    expect(document.activeElement).toBe(button());
  });

  it("picking the current font changes nothing", () => {
    const h = setup();
    open();
    fireEvent.click(option("Be Vietnam Pro"));
    expect(h.onPick).not.toHaveBeenCalled();
    expect(screen.queryByRole("listbox")).toBeNull();
  });

  it("arrows move (and preview), Enter picks", () => {
    const h = setup();
    open();
    key("ArrowDown");
    expect(search().getAttribute("aria-activedescendant")).toBe(option("Roboto").id);
    wait(150);
    expect(h.onPreview).toHaveBeenLastCalledWith("ROBOTO");
    key("ArrowDown");
    key("ArrowUp");
    key("Enter");
    expect(h.onPick).toHaveBeenCalledWith("ROBOTO");
  });

  it.each([
    ["Esc", () => key("Escape")],
    ["a press outside", () => { fireEvent.pointerDown(screen.getByText("ngoài")); }],
    ["the button again", () => open()],
    ["focus leaving", () => { fireEvent.blur(search(), { relatedTarget: document.body }); }],
  ])("closing with %s restores the real font", (_how, close) => {
    const h = setup();
    open();
    fireEvent.mouseEnter(option("Lora"));
    wait(150);
    close();
    expect(screen.queryByRole("listbox")).toBeNull();
    expect(h.onPreview).toHaveBeenLastCalledWith(null);
    expect(h.onPick).not.toHaveBeenCalled();
  });

  it("restores when it is removed while open (the selection changed)", () => {
    const h = setup();
    open();
    fireEvent.mouseEnter(option("Lora"));
    wait(150);
    h.view.unmount();
    expect(h.onPreview).toHaveBeenLastCalledWith(null);
  });
});
