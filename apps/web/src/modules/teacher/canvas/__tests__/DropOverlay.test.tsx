import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { CanvasSlideEditor } from "../CanvasSlideEditor";
import { LIBRARY_DRAG_MIME } from "../libraryDrag";

vi.mock("react-konva", async () => import("../__mocks__/react-konva"));
afterEach(cleanup);

it("shows the overlay only for file drags and dismisses it on leave and Escape", () => {
  render(<CanvasSlideEditor slide={{ slide_id: "one", title: "Trang", layout: "FREE" }} occurrenceId="o" onChange={vi.fn()} />);
  const workspace = screen.getByTestId("editor-workspace");
  fireEvent.dragEnter(workspace, { dataTransfer: { types: [LIBRARY_DRAG_MIME] } });
  expect(screen.queryByText("Thả ảnh vào đây")).toBeNull();
  const drag = { dataTransfer: { types: ["Files"], files: [] } };
  fireEvent.dragEnter(workspace, drag);
  expect(screen.getByText("Thả ảnh vào đây")).toBeTruthy();
  fireEvent.dragLeave(workspace, drag);
  expect(screen.queryByText("Thả ảnh vào đây")).toBeNull();
  fireEvent.dragEnter(workspace, drag);
  fireEvent.keyDown(workspace, { key: "Escape" });
  expect(screen.queryByText("Thả ảnh vào đây")).toBeNull();
  fireEvent.dragEnter(workspace, drag);
  fireEvent.drop(workspace, drag);
  expect(screen.queryByText("Thả ảnh vào đây")).toBeNull();
});
