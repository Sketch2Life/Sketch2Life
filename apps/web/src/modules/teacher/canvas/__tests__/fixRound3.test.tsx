import { useRef, useState } from "react";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { CanvasSlideEditor } from "../CanvasSlideEditor";
import { elementItem, type LibraryItem } from "../panel/panelItems";
import { newText } from "../canvasModel";
import { TEXT_LIMIT_NOTICE, type CanvasBlock } from "../canvasTypes";

vi.mock("react-konva", async () => import("../__mocks__/react-konva"));
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

const writes = vi.fn();
let add!: (item: LibraryItem) => boolean;
function Harness() {
  const [blocks, setBlocks] = useState<CanvasBlock[]>([{ type: "CANVAS", background: "#FFFFFF", elements: [] }]);
  const panel = useRef<((item: LibraryItem) => boolean) | null>(null);
  add = (item) => panel.current!(item);
  return <CanvasSlideEditor slide={{ slide_id: "s", title: "", layout: "FREE", blocks }} occurrenceId="o" panelAddRef={panel}
    onChange={(patch, merge) => { writes(patch, merge); setBlocks(patch.blocks as CanvasBlock[]); }} />;
}
const heading = elementItem("h", "TEXT", "Tiêu đề", () => newText(undefined, "heading"));
/** A real browser measures the words a little taller than the preset box. */
const open = () => {
  writes.mockClear();
  vi.spyOn(HTMLTextAreaElement.prototype, "scrollHeight", "get").mockReturnValue(400);
  render(<Harness />);
  act(() => { add(heading); });
  return screen.getByLabelText("Nội dung chữ") as HTMLTextAreaElement;
};

it("BUG-33: adding a text and leaving it untyped writes one step only", () => {
  const area = open();
  fireEvent.keyDown(area, { key: "Escape" });
  expect(writes).toHaveBeenCalledTimes(1);
});

it("BUG-33: typing after adding is its own step, growth included", () => {
  const area = open();
  writes.mockClear();
  fireEvent.change(area, { target: { value: "Con mèo" } });
  expect(writes.mock.calls.length).toBeGreaterThan(0);
  expect(new Set(writes.mock.calls.map((call) => call[1])).size).toBe(1);
  expect(writes.mock.calls[0][1]).toMatch(/:text:/);
});

it("BUG-32: the limit message outlives the writes of the same text", () => {
  const area = open();
  fireEvent.paste(area, { clipboardData: { getData: () => "x".repeat(602) } });
  fireEvent.change(area, { target: { value: "x".repeat(600) } });
  expect(screen.getByTestId("editor-notice").textContent).toContain(TEXT_LIMIT_NOTICE);
});
