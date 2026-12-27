import { renderHook } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { useCanvasKeys } from "../useCanvasKeys";

function setup(over: Partial<Parameters<typeof useCanvasKeys>[0]> = {}) {
  const handlers = { onDelete: vi.fn(), onNudge: vi.fn(), onDuplicate: vi.fn(), onDeselect: vi.fn(), onReorder: vi.fn(), ...over };
  const { result } = renderHook(() => useCanvasKeys(handlers));
  const press = (key: string, init: Record<string, unknown> = {}, target: unknown = document.createElement("div")) => {
    const e = { key, ctrlKey: false, metaKey: false, shiftKey: false, target, preventDefault: vi.fn(), ...init };
    result.current(e as never);
    return e;
  };
  return { handlers, press };
}

describe("useCanvasKeys", () => {
  it("copies and pastes style, locks, and handles shifted layer shortcuts", () => {
    const onCopyStyle = vi.fn();
    const onPasteStyle = vi.fn();
    const onToggleLock = vi.fn();
    const { handlers, press } = setup({ onCopyStyle, onPasteStyle, onToggleLock });
    press("c", { ctrlKey: true, altKey: true });
    press("v", { ctrlKey: true, altKey: true });
    press("l", { ctrlKey: true });
    press("}", { ctrlKey: true, shiftKey: true, code: "BracketRight" });
    expect(onCopyStyle).toHaveBeenCalledTimes(1);
    expect(onPasteStyle).toHaveBeenCalledTimes(1);
    expect(onToggleLock).toHaveBeenCalledTimes(1);
    expect(handlers.onReorder).toHaveBeenCalledWith("FRONT");
    press("l", { ctrlKey: true }, document.createElement("input"));
    expect(onToggleLock).toHaveBeenCalledTimes(1);
  });

  it("Delete and Backspace remove", () => {
    const { handlers, press } = setup();
    press("Delete"); press("Backspace");
    expect(handlers.onDelete).toHaveBeenCalledTimes(2);
  });
  it("arrows nudge 1, Shift nudges 10", () => {
    const { handlers, press } = setup();
    press("ArrowLeft"); press("ArrowDown", { shiftKey: true });
    expect(handlers.onNudge).toHaveBeenNthCalledWith(1, -1, 0);
    expect(handlers.onNudge).toHaveBeenNthCalledWith(2, 0, 10);
  });
  it("Ctrl+D duplicates and prevents the browser bookmark", () => {
    const { handlers, press } = setup();
    const e = press("d", { ctrlKey: true });
    expect(handlers.onDuplicate).toHaveBeenCalled();
    expect(e.preventDefault).toHaveBeenCalled();
  });
  it("Ctrl+] and Ctrl+[ reorder", () => {
    const { handlers, press } = setup();
    press("]", { ctrlKey: true }); press("[", { ctrlKey: true });
    expect(handlers.onReorder).toHaveBeenNthCalledWith(1, "FORWARD");
    expect(handlers.onReorder).toHaveBeenNthCalledWith(2, "BACKWARD");
  });
  it("Escape deselects", () => {
    const { handlers, press } = setup();
    press("Escape");
    expect(handlers.onDeselect).toHaveBeenCalled();
  });
  it("ignores keys while typing in textarea, input or contentEditable", () => {
    const { handlers, press } = setup();
    const ce = document.createElement("div");
    Object.defineProperty(ce, "isContentEditable", { value: true });
    for (const target of [document.createElement("textarea"), document.createElement("input"), ce]) {
      press("Delete", {}, target); press("ArrowLeft", {}, target); press("Escape", {}, target); press("d", { ctrlKey: true }, target);
    }
    expect(handlers.onDelete).not.toHaveBeenCalled();
    expect(handlers.onNudge).not.toHaveBeenCalled();
    expect(handlers.onDeselect).not.toHaveBeenCalled();
    expect(handlers.onDuplicate).not.toHaveBeenCalled();
  });
  it("Alt+Arrow does not nudge; reorder keys pass through without onReorder", () => {
    const { handlers, press } = setup({ onReorder: undefined });
    press("ArrowLeft", { altKey: true });
    const e = press("]", { ctrlKey: true });
    expect(handlers.onNudge).not.toHaveBeenCalled();
    expect(e.preventDefault).not.toHaveBeenCalled();
  });
  it("Ctrl+Alt+] and Ctrl+Alt+[ send to the front and the back", () => {
    const { handlers, press } = setup();
    press("]", { ctrlKey: true, altKey: true }); press("[", { metaKey: true, altKey: true });
    expect(handlers.onReorder).toHaveBeenNthCalledWith(1, "FRONT");
    expect(handlers.onReorder).toHaveBeenNthCalledWith(2, "BACK");
  });
  it("Ctrl+A, Ctrl+C, Ctrl+X and Ctrl+V select all, copy, cut and paste (upper case too) and keep the browser out", () => {
    const onSelectAll = vi.fn(), onCopy = vi.fn(), onCut = vi.fn(), onPaste = vi.fn();
    const { press } = setup({ onSelectAll, onCopy, onCut, onPaste });
    const events = [press("a", { ctrlKey: true }), press("C", { ctrlKey: true }), press("x", { metaKey: true }), press("v", { ctrlKey: true })];
    expect(onSelectAll).toHaveBeenCalledTimes(1);
    expect(onCopy).toHaveBeenCalledTimes(1);
    expect(onCut).toHaveBeenCalledTimes(1);
    expect(onPaste).toHaveBeenCalledTimes(1);
    for (const e of events) expect(e.preventDefault).toHaveBeenCalled();
  });
  it("clipboard keys in a text field stay with the browser", () => {
    const onPaste = vi.fn(), onSelectAll = vi.fn();
    const { press } = setup({ onPaste, onSelectAll });
    const e = press("v", { ctrlKey: true }, document.createElement("input"));
    press("a", { ctrlKey: true }, document.createElement("select"));
    expect(onPaste).not.toHaveBeenCalled();
    expect(onSelectAll).not.toHaveBeenCalled();
    expect(e.preventDefault).not.toHaveBeenCalled();
  });
  it("does nothing when disabled", () => {
    const { handlers, press } = setup({ enabled: false });
    press("Delete");
    expect(handlers.onDelete).not.toHaveBeenCalled();
  });
});
