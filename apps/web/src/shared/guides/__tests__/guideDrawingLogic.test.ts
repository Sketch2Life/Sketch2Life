import { describe, expect, it } from "vitest";
import type { DrawingLayer } from "../guideApi";
import { connectedGroup, deleteStrokes, drawingWarnings, inBox, keyOf, mergeIntoPrevious, moveStrokes, splitToNewStep, swapSteps } from "../guideDrawingLogic";

const line = (x: number, y = 10): [number, number][] => [[x, y], [x + 5, y]];
const layer = (): DrawingLayer => ({
  steps: [
    { part: "a", text: "", strokes: [line(0), line(5)] },
    { part: "b", text: "", strokes: [line(50, 50)] },
    { part: "c", text: "", strokes: [line(80, 80), line(90, 90)] },
  ],
});

describe("drawing step edits", () => {
  it("moves selected strokes into a step and drops a step that becomes empty", () => {
    const next = moveStrokes(layer(), new Set([keyOf(1, 0)]), 0);
    expect(next.steps.map((s) => s.strokes.length)).toEqual([3, 2]);
    expect(next.steps[0].part).toBe("a");
  });
  it("splits selected strokes into a new step after the current one", () => {
    const next = splitToNewStep(layer(), new Set([keyOf(0, 1)]), 0);
    expect(next.steps.map((s) => s.strokes.length)).toEqual([1, 1, 1, 2]);
    expect(next.steps[1].part).toBe("");
  });
  it("deletes, merges and swaps without touching the input", () => {
    const original = layer();
    expect(deleteStrokes(original, new Set([keyOf(2, 0), keyOf(2, 1)])).steps).toHaveLength(2);
    expect(mergeIntoPrevious(original, 2).steps[1].strokes).toHaveLength(3);
    expect(swapSteps(original, 0, 2).steps[0].part).toBe("c");
    expect(original.steps).toHaveLength(3);
  });
  it("picks a connected group inside one step and strokes inside a box", () => {
    expect([...connectedGroup(layer(), 0, 0)].sort()).toEqual(["0:0", "0:1"]);
    expect([...connectedGroup(layer(), 2, 0)]).toEqual(["2:0"]);
    expect([...inBox(layer(), { x0: 45, y0: 45, x1: 70, y1: 70 })]).toEqual(["1:0"]);
  });
  it("warns when there are fewer than eight steps or a step is crowded", () => {
    expect(drawingWarnings(layer(), 0)[0]).toMatch(/ít nhất 8/);
    const crowded: DrawingLayer = { steps: [{ part: "", text: "a b c d e f g h i j k l m", strokes: Array.from({ length: 13 }, () => line(1)) }] };
    expect(drawingWarnings(crowded, 0).join(" ")).toMatch(/nhiều nét[\s\S]*dài hơn 12/);
  });
});
