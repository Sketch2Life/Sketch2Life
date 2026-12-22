import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { CanvasSlideEditor } from "../CanvasSlideEditor";
import { LibraryItemButton } from "../panel/LibraryItemButton";
import { elementItem } from "../panel/panelItems";
import { newShape } from "../canvasModel";
import { getDragSession } from "../libraryDrag";

vi.mock("react-konva", async () => import("../__mocks__/react-konva"));
afterEach(cleanup);

it("drops one panel item in one update and cancels on Escape or an outside release", () => {
  const onChange = vi.fn();
  const onClickAdd = vi.fn();
  const item = elementItem("shape", "SHAPE", "Hình chữ nhật", () => newShape("RECT"));
  render(<>
    <LibraryItemButton item={item} onAdd={onClickAdd} />
    <CanvasSlideEditor slide={{ slide_id: "s", title: "", layout: "FREE" }} occurrenceId="o" onChange={onChange} />
  </>);
  vi.spyOn(screen.getByTestId("editor-workspace"), "getBoundingClientRect").mockReturnValue(new DOMRect(100, 40, 800, 480));
  const button = screen.getByRole("button", { name: "Hình chữ nhật" });
  const start = () => {
    fireEvent.pointerDown(button, { pointerId: 1, button: 0, clientX: 20, clientY: 50 });
    fireEvent.pointerMove(window, { pointerId: 1, clientX: 250, clientY: 150 });
    expect(getDragSession()?.item).toBe(item);
  };
  start();
  fireEvent.pointerUp(window, { pointerId: 1, clientX: 250, clientY: 150 });
  expect(onChange).toHaveBeenCalledTimes(1);
  expect(onChange.mock.calls[0][0].blocks[0].elements).toHaveLength(1);
  expect(onChange.mock.calls[0][1]).toBeUndefined();
  start();
  fireEvent.keyDown(window, { key: "Escape" });
  expect(getDragSession()).toBeNull();
  start();
  fireEvent.pointerUp(window, { pointerId: 1, clientX: 20, clientY: 50 });
  expect(onChange).toHaveBeenCalledTimes(1);
  expect(onClickAdd).not.toHaveBeenCalled();
});
