import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

vi.mock("react-konva", async () => import("../__mocks__/react-konva"));
vi.mock("../useCanvasImage", () => ({ useCanvasImage: () => null }));

import { CanvasSlideEditor } from "../CanvasSlideEditor";
import { newShape } from "../canvasModel";

afterEach(cleanup);
const slide = { slide_id: "s", title: "Trang", layout: "FREE", blocks: [{ type: "CANVAS" as const, background: "#FFFFFF", elements: [newShape("RECT"), newShape("ELLIPSE")] }] };

it("Ctrl+A from the slide strip of the full-screen editor selects the slide's elements", () => {
  render(<div role="dialog" aria-label="Trình soạn slide toàn màn hình">
    <button type="button">Slide 1</button>
    <CanvasSlideEditor slide={slide} occurrenceId="occ-1" onChange={vi.fn()} />
  </div>);
  const event = fireEvent.keyDown(screen.getByRole("button", { name: "Slide 1" }), { key: "a", ctrlKey: true });
  expect(event).toBe(false);
  expect(screen.getByTestId("editor-ctxbar").dataset.kind).toBe("multi");
});

it("leaves Ctrl+A to a dialog that lies over the editor", () => {
  render(<>
    <CanvasSlideEditor slide={slide} occurrenceId="occ-1" onChange={vi.fn()} />
    <div role="dialog" aria-label="Khác"><button type="button">Trong hộp thoại</button></div>
  </>);
  expect(fireEvent.keyDown(screen.getByRole("button", { name: "Trong hộp thoại" }), { key: "a", ctrlKey: true })).toBe(true);
});
