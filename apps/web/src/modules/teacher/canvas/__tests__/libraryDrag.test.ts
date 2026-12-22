import { afterEach, expect, it, vi } from "vitest";
import type { PointerEvent } from "react";
import { beginLibraryDrag, endLibraryDrag, getDragSession, subscribeDrag } from "../libraryDrag";
import { newShape } from "../canvasModel";
import { elementItem } from "../panel/panelItems";

vi.mock("react-konva", () => { throw new Error("The drag engine must stay independent of Konva"); });
afterEach(endLibraryDrag);

it("notifies subscribers when a pointer session starts and ends", () => {
  const change = vi.fn();
  const stop = subscribeDrag(change);
  const item = elementItem("circle", "SHAPE", "Hình elip", () => newShape("ELLIPSE"));
  beginLibraryDrag(item, { pointerId: 1, clientX: 20, clientY: 30 } as PointerEvent);
  expect(getDragSession()?.item).toBe(item);
  endLibraryDrag();
  expect(getDragSession()).toBeNull();
  expect(change).toHaveBeenCalledTimes(2);
  stop();
});
