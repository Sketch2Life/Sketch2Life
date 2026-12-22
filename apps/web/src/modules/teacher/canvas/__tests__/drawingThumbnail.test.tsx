import { cleanup, render } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

vi.mock("react-konva", async () => import("../__mocks__/react-konva"));
vi.mock("../useCanvasImage", () => ({ useCanvasImage: () => null }));

import { CanvasStage } from "../CanvasStage";
import type { CanvasWidgetBlock } from "../canvasTypes";

afterEach(cleanup);
const stage = (block: CanvasWidgetBlock) => render(<CanvasStage occurrenceId="occ-1" width={320}
  canvas={{ type: "CANVAS", background: "#FFFFFF", elements: [{ id: "w", type: "WIDGET", x: 100, y: 100, w: 600, h: 400, rotation: 0, block }] }} />).container;
const texts = (root: HTMLElement) => Array.from(root.querySelectorAll('[data-konva="Text"]'), (node) => node.getAttribute("data-text"));
const lines = (root: HTMLElement) => root.querySelectorAll('[data-konva="Line"]');

it("draws every stroke of a drawing widget, not a grey tile", () => {
  const root = stage({ type: "DRAW_STEPS", steps: [
    { text: "Đầu", strokes: [[[0, 0], [100, 100]], [[10, 10], [20, 20]]] },
    { text: "Tai", strokes: [[[50, 0], [50, 100]]] },
  ] });
  expect(lines(root)).toHaveLength(3);
  expect(texts(root)).not.toContain("Công cụ học");
});

it("writes the first words of questions and new words, and a play button for a clip", () => {
  expect(texts(stage({ type: "QUESTIONS", items: [{ text: "Con gì đây?" }] }))).toEqual(["Con gì đây?"]);
  expect(texts(stage({ type: "VOCAB", items: [{ term: "đuôi", plain: "ở phía sau" }] }))).toEqual(["đuôi: ở phía sau"]);
  expect(lines(stage({ type: "CLIP", video_id: "v" }))).toHaveLength(1);
});

it.each([
  { type: "DRAW_STEPS", steps: [] },
  { type: "DRAW_STEPS", steps: [{ text: "x" }] },
  { type: "QUESTIONS", items: [null] },
])("keeps the grey tile when the data is missing (%o)", (block) => {
  expect(texts(stage(block as unknown as CanvasWidgetBlock))).toEqual(["Công cụ học"]);
});
