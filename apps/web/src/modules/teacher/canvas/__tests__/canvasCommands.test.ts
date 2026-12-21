import { beforeEach, describe, expect, it, vi } from "vitest";
import { canvasCommands } from "../canvasCommands";
import { clearEditorMemory } from "../canvasEditorMemory";
import { MAX_ELEMENTS, type CanvasBlock, type CanvasShape } from "../canvasTypes";

const rect = (i: number): CanvasShape => ({ id: `e${i}`, type: "SHAPE", shape: "RECT", x: i * 10, y: i * 5, w: 40, h: 30, rotation: 0, fill: "#CCCCCC", stroke: "none", stroke_width: 0, radius: 0 });
const block = (n: number): CanvasBlock => ({ type: "CANVAS", background: "#FFFFFF", elements: Array.from({ length: n }, (_, i) => rect(i)) });

function run(canvas: CanvasBlock, selectedIds: string[]) {
  const change = vi.fn();
  const select = vi.fn();
  const notice = vi.fn();
  return { change, select, notice, cmd: canvasCommands({ canvas, selectedIds, locked: new Set(), change, select, notice, slideKey: "s1" }) };
}
const unique = (c: CanvasBlock) => new Set(c.elements.map((e) => e.id)).size === c.elements.length;

describe("canvasCommands with 60 selected elements", () => {
  beforeEach(() => clearEditorMemory());

  it("align, delete and paste each make one change and never pass 60 elements", () => {
    const full = block(MAX_ELEMENTS);
    const all = full.elements.map((e) => e.id);

    const aligned = run(full, all);
    aligned.cmd.align("left");
    expect(aligned.change).toHaveBeenCalledTimes(1);
    const afterAlign = aligned.change.mock.calls[0][0] as CanvasBlock;
    expect(afterAlign.elements).toHaveLength(60);
    expect(afterAlign.elements.every((e) => e.x === 0)).toBe(true);
    expect(unique(afterAlign)).toBe(true);

    const copied = run(full, all);
    copied.cmd.copy();
    copied.cmd.paste();
    expect(copied.change).not.toHaveBeenCalled();
    expect(copied.notice).toHaveBeenCalledWith(expect.stringContaining("60"));

    const deleted = run(full, all);
    deleted.cmd.remove();
    expect(deleted.change).toHaveBeenCalledTimes(1);
    const empty = deleted.change.mock.calls[0][0] as CanvasBlock;
    expect(empty.elements).toHaveLength(0);

    const pasted = run(empty, []);
    pasted.cmd.paste();
    expect(pasted.change).toHaveBeenCalledTimes(1);
    const back = pasted.change.mock.calls[0][0] as CanvasBlock;
    expect(back.elements).toHaveLength(60);
    expect(unique(back)).toBe(true);
    expect(pasted.select.mock.calls[0][0]).toHaveLength(60);
  });
});
