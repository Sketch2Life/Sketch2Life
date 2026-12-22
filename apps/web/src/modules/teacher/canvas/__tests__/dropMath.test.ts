import { expect, it, vi } from "vitest";
import { defaultDropSize, placeOnDrop, pointerToStage } from "../dropMath";
import { elementItem } from "../panel/panelItems";
import { newImage, newShape } from "../canvasModel";
import { findImageSlot, photoSpot } from "../canvasTemplates";

vi.mock("react-konva", () => { throw new Error("Drop math must stay independent of Konva"); });

it.each([0.1, 1, 4])("inverts the workspace transform at %sx", (scale) => {
  const bounds = new DOMRect(100, 50, 1100, 700);
  const placed = { w: 1280 * scale, pan: { x: 35, y: -30 } };
  const point = pointerToStage({ x: 135 + 222 * scale, y: 20 + 143 * scale + 40 }, bounds,
    { ...placed, pan: { ...placed.pan, y: placed.pan.y + 40 } });
  expect(point?.x).toBeCloseTo(222);
  expect(point?.y).toBeCloseTo(143);
  expect(pointerToStage({ x: 99, y: 100 }, bounds, placed)).toBeNull();
});

it("matches a labelled image slot and ignores generic rectangles", () => {
  const slot = photoSpot({ x: 100, y: 100, w: 200, h: 200 });
  const at = { x: 200, y: 200 };
  expect(findImageSlot([...slot, newShape("RECT")], at)?.id).toBe(slot[0].id);
  expect(findImageSlot([slot[0]], at)).toBeNull();
});

it.each([0.1, 4])("snaps within five screen pixels at %sx", (zoom) => {
  const element = newShape("RECT");
  const result = placeOnDrop([element], { x: 640 + 4 / zoom, y: 360 }, [], zoom);
  expect(result.elements[0].x + element.w / 2).toBe(640);
  const outside = placeOnDrop([element], { x: 640 + 6 / zoom, y: 360 }, [], zoom);
  expect(outside.elements[0].x + element.w / 2).toBeCloseTo(640 + 6 / zoom, 0);
});

it("caps a wide preview and leaves smaller pictures at their given size", () => {
  const image = newImage({ photo_id: "p" }, "Ảnh", 2);
  for (const [width, expected] of [[1000, 640], [100, 100]]) {
    const item = elementItem("p", "IMAGE", "Ảnh", () => ({ ...image, w: width, h: width / 2 }));
    expect(defaultDropSize(item)).toEqual({ w: expected, h: expected / 2 });
  }
});
