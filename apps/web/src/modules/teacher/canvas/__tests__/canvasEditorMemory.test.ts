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

  it("starts again at the first offset on another slide", () => {
    copyToClipboard([rect("a")], { source: "s1" });
    notePasted("s1"); notePasted("s1");
    expect(readClipboard("s1")!.offset).toBe(48);
    expect(readClipboard("s2")!.offset).toBe(16);
    notePasted("s2");
    expect(readClipboard("s2")!.offset).toBe(32);
    // Back on s1 the run goes on from its own count, so it never lands on an earlier s1 paste.
    expect(readClipboard("s1")!.offset).toBe(48);
  });

  it("wraps back before repeated copies would leave the 1280×720 stage", () => {
    copyToClipboard([{ ...rect("a"), x: 1000, w: 200, y: 0, h: 10 }], { source: "s1" });
    const offsets: number[] = [];
    for (let i = 0; i < 8; i++) { offsets.push(readClipboard("s1")!.offset); notePasted("s1"); }
    // Four steps fit (room is kept for the wrap shift); each wrap shifts the run by 4, so no offset repeats.
    expect(offsets).toEqual([16, 32, 48, 64, 20, 36, 52, 68]);
    expect(new Set(offsets).size).toBe(offsets.length);
    for (const o of offsets) expect(1000 + 200 + o).toBeLessThanOrEqual(1280);
  });
});
