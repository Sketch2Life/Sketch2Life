import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { OverflowMenu } from "../OverflowMenu";

afterEach(cleanup);
const items = (run = vi.fn()) => [
  { id: "a", label: "Sao chép", run },
  { id: "b", label: "Cắt", run: vi.fn(), disabled: true },
  { id: "c", label: "Dán", run: vi.fn() },
];
const open = (props: Partial<Parameters<typeof OverflowMenu>[0]> = {}) => {
  const outer = vi.fn();
  render(<div onKeyDown={outer}><OverflowMenu label="Thêm thao tác" icon={<span>…</span>} items={items()} {...props} /></div>);
  fireEvent.click(screen.getByRole("button", { name: "Thêm thao tác" }));
  return { outer };
};

describe("OverflowMenu", () => {
  it("opens with the first enabled item focused and skips disabled items with the arrow keys", () => {
    open();
    const names = screen.getAllByRole("menuitem").map((item) => item.textContent);
    expect(names).toEqual(["Sao chép", "Cắt", "Dán"]);
    expect(document.activeElement).toBe(screen.getByRole("menuitem", { name: "Sao chép" }));
    fireEvent.keyDown(document.activeElement!, { key: "ArrowDown" });
    expect(document.activeElement).toBe(screen.getByRole("menuitem", { name: "Dán" }));
    fireEvent.keyDown(document.activeElement!, { key: "ArrowDown" });
    expect(document.activeElement).toBe(screen.getByRole("menuitem", { name: "Sao chép" }));
    fireEvent.keyDown(document.activeElement!, { key: "ArrowUp" });
    expect(document.activeElement).toBe(screen.getByRole("menuitem", { name: "Dán" }));
  });

  it("Escape closes the menu first, returns focus to the trigger and does not reach the parent", () => {
    const { outer } = open();
    fireEvent.keyDown(document.activeElement!, { key: "Escape" });
    expect(screen.queryByRole("menu")).toBeNull();
    expect(document.activeElement).toBe(screen.getByRole("button", { name: "Thêm thao tác" }));
    expect(outer).not.toHaveBeenCalled();
  });

  it("running an item closes the menu, and a disabled item does nothing", () => {
    const run = vi.fn();
    open({ items: items(run) });
    fireEvent.click(screen.getByRole("menuitem", { name: "Cắt" }));
    expect(screen.getByRole("menu")).toBeTruthy();
    fireEvent.click(screen.getByRole("menuitem", { name: "Sao chép" }));
    expect(run).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole("menu")).toBeNull();
  });

  it("closes on a pointerdown outside and reports aria-expanded", () => {
    open();
    expect(screen.getByRole("button", { name: "Thêm thao tác" }).getAttribute("aria-expanded")).toBe("true");
    fireEvent.pointerDown(document.body);
    expect(screen.queryByRole("menu")).toBeNull();
    expect(screen.getByRole("button", { name: "Thêm thao tác" }).getAttribute("aria-expanded")).toBe("false");
  });

  it("a disabled menu never opens", () => {
    render(<OverflowMenu label="Thêm" icon={<span>…</span>} items={items()} disabled />);
    fireEvent.click(screen.getByRole("button", { name: "Thêm" }));
    expect(screen.queryByRole("menu")).toBeNull();
  });
});
