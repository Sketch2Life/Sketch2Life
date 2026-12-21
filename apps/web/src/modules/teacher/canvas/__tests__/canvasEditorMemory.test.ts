import { beforeEach, describe, expect, it } from "vitest";
import type { CanvasShape } from "../canvasTypes";
import { clearEditorMemory, copyToClipboard, hasClipboard, isLocked, lockedIds, notePasted, readClipboard, setLocked } from "../canvasEditorMemory";

const rect = (id: string): CanvasShape => ({ id, type: "SHAPE", shape: "RECT", x: 0, y: 0, w: 10, h: 10, rotation: 0, fill: "#CCCCCC", stroke: "none", stroke_width: 0, radius: 0 });

describe("canvasEditorMemory", () => {
  beforeEach(() => clearEditorMemory());

  it("holds a deep copy; each successful paste moves the next one 16 further", () => {
    expect(hasClipboard()).toBe(false);
    expect(readClipboard()).toBeNull();
    const source = rect("a");
    copyToClipboard([source]);
    source.x = 999;
    expect(hasClipboard()).toBe(true);
    const first = readClipboard()!;
    expect(first.elements[0].x).toBe(0);
    expect(first.offset).toBe(16);
    expect(readClipboard()!.offset).toBe(16); // reading alone does not advance
    notePasted();
    expect(readClipboard()!.offset).toBe(32);
    first.elements[0].x = 5;
    expect(readClipboard()!.elements[0].x).toBe(0);
  });

  it("a cut pastes in place first", () => {
    copyToClipboard([rect("a")], { cut: true });
    expect(readClipboard()!.offset).toBe(0);
    notePasted();
    expect(readClipboard()!.offset).toBe(16);
  });

  it("an empty copy leaves the clipboard as it was", () => {
    copyToClipboard([rect("a")]);
    copyToClipboard([]);
    expect(readClipboard()!.elements).toHaveLength(1);
  });

  it("locks are kept per slide, in memory only", () => {
    setLocked("s1", ["a", "b"], true);
    expect(isLocked("s1", "a")).toBe(true);
    expect(isLocked("s2", "a")).toBe(false);
    setLocked("s1", ["a"], false);
    expect([...lockedIds("s1")]).toEqual(["b"]);
    expect(lockedIds("nope").size).toBe(0);
  });
});
