import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { LibraryItemButton } from "../panel/LibraryItemButton";
import { elementItem } from "../panel/panelItems";
import { newShape } from "../canvasModel";
import { getDragSession, subscribeDrag, endLibraryDrag } from "../libraryDrag";

const item = elementItem("shape", "SHAPE", "Hình chữ nhật", () => newShape("RECT"));
let drops: Array<{ x: number; y: number }>;
let unsubscribe: () => void;
beforeEach(() => {
  drops = [];
  unsubscribe = subscribeDrag(() => { const session = getDragSession(); if (session?.phase === "drop") drops.push(session.point); });
});
afterEach(() => { unsubscribe(); endLibraryDrag(); cleanup(); vi.restoreAllMocks(); });

function mount(disabled = false) {
  const onAdd = vi.fn();
  render(<LibraryItemButton item={item} onAdd={onAdd} disabled={disabled} />);
  return { onAdd, button: screen.getByRole("button", { name: "Hình chữ nhật" }) };
}
const down = (button: HTMLElement, extra: Record<string, unknown> = {}) =>
  fireEvent.pointerDown(button, { pointerId: 7, button: 0, clientX: 100, clientY: 100, ...extra });
const move = (x: number, y: number) => fireEvent.pointerMove(window, { pointerId: 7, clientX: x, clientY: y });
const up = (x: number, y: number) => fireEvent.pointerUp(window, { pointerId: 7, clientX: x, clientY: y });

describe("useLibraryDrag", () => {
  it("a 3px wiggle is a click: it adds once, starts no drag and leaves no session", () => {
    const { onAdd, button } = mount();
    down(button);
    move(102, 102);
    expect(getDragSession()).toBeNull();
    up(102, 102);
    fireEvent.click(button, { detail: 1 });
    expect(onAdd).toHaveBeenCalledTimes(1);
    expect(onAdd).toHaveBeenCalledWith(item);
    expect(drops).toHaveLength(0);
    expect(document.activeElement).toBe(button);
  });

  it("4px starts a drag whose release is a drop and whose trailing click adds nothing", () => {
    const { onAdd, button } = mount();
    down(button);
    move(104, 100);
    expect(getDragSession()?.item).toBe(item);
    expect(button.getAttribute("data-dragging")).toBe("true");
    move(240, 180);
    expect(getDragSession()?.point).toEqual({ x: 240, y: 180 });
    up(240, 180);
    expect(drops).toEqual([{ x: 240, y: 180 }]);
    expect(getDragSession()).toBeNull();
    fireEvent.click(button, { detail: 1 });
    expect(onAdd).not.toHaveBeenCalled();
    expect(button.hasAttribute("data-dragging")).toBe(false);
  });

  it("pointercancel ends the drag without a drop", () => {
    const { onAdd, button } = mount();
    down(button);
    move(160, 160);
    expect(getDragSession()).not.toBeNull();
    fireEvent.pointerCancel(window, { pointerId: 7 });
    expect(getDragSession()).toBeNull();
    up(160, 160);
    expect(drops).toHaveLength(0);
    expect(onAdd).not.toHaveBeenCalled();
  });

  it("Escape and window blur cancel an active drag; Escape does nothing before the drag starts", () => {
    const { button } = mount();
    down(button);
    const stop = vi.fn();
    window.addEventListener("keydown", stop);
    fireEvent.keyDown(window, { key: "Escape" });
    expect(stop).toHaveBeenCalledTimes(1); // not swallowed: nothing was being dragged
    move(160, 160);
    fireEvent.keyDown(window, { key: "Escape" });
    expect(getDragSession()).toBeNull();
    expect(stop).toHaveBeenCalledTimes(1); // swallowed once the drag is active
    window.removeEventListener("keydown", stop);
    up(160, 160);
    expect(drops).toHaveLength(0);
    down(button);
    move(170, 170);
    expect(getDragSession()).not.toBeNull();
    fireEvent.blur(window);
    expect(getDragSession()).toBeNull();
  });

  it("ignores other pointers and the secondary button", () => {
    const { button } = mount();
    down(button, { button: 2 });
    move(200, 200);
    expect(getDragSession()).toBeNull();
    down(button);
    fireEvent.pointerMove(window, { pointerId: 99, clientX: 300, clientY: 300 });
    expect(getDragSession()).toBeNull();
  });

  it("a touch must hold for 150ms before it can drag", () => {
    const { button } = mount();
    let now = 1_000_000;
    vi.spyOn(Date, "now").mockImplementation(() => now);
    down(button, { pointerType: "touch" });
    now += 100;
    move(140, 140);
    expect(getDragSession()).toBeNull();
    now += 60;
    move(150, 150);
    expect(getDragSession()?.item).toBe(item);
    up(150, 150);
    expect(drops).toEqual([{ x: 150, y: 150 }]);
  });

  it("a touch keeps scrolling the panel until it has held 150ms, then the touchmove is cancelled so the drag can run", () => {
    const { button } = mount();
    let now = 1_000_000;
    vi.spyOn(Date, "now").mockImplementation(() => now);
    down(button, { pointerType: "touch" });
    const touchMove = () => { const event = new Event("touchmove", { bubbles: true, cancelable: true }); window.dispatchEvent(event); return event.defaultPrevented; };
    now += 100;
    expect(touchMove(), "a quick swipe is a scroll").toBe(false);
    now += 60;
    expect(touchMove(), "after the hold the move belongs to the drag").toBe(true);
    up(100, 100);
    expect(touchMove(), "listener removed after the gesture").toBe(false);
  });

  it("a mouse press never cancels touchmove", () => {
    const { button } = mount();
    down(button, { pointerType: "mouse" });
    const event = new Event("touchmove", { bubbles: true, cancelable: true });
    window.dispatchEvent(event);
    expect(event.defaultPrevented).toBe(false);
    up(100, 100);
  });

  it("Enter and Space activate through the native click (detail 0) and add once each", () => {
    const { onAdd, button } = mount();
    fireEvent.click(button, { detail: 0 });
    fireEvent.click(button, { detail: 0 });
    expect(onAdd).toHaveBeenCalledTimes(2);
    expect(getDragSession()).toBeNull();
  });

  it("a disabled item neither drags nor adds", () => {
    const { onAdd, button } = mount(true);
    down(button);
    move(200, 200);
    expect(getDragSession()).toBeNull();
    fireEvent.click(button, { detail: 1 });
    expect(onAdd).not.toHaveBeenCalled();
  });
});
