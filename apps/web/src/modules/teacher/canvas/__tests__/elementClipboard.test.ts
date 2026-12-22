import { afterEach, expect, it, vi } from "vitest";
import { ELEMENT_CLIPBOARD_KEY, readElementClipboard, writeElementClipboard } from "../elementClipboard";
import { newImage, newShape } from "../canvasModel";

vi.mock("react-konva", () => { throw new Error("Element clipboard must stay independent of Konva"); });
afterEach(() => localStorage.clear());
const a = { occurrenceId: "a", slideId: "one" };
const b = { occurrenceId: "b", slideId: "two" };

it("round-trips and distinguishes occurrences and slides", () => {
  const elements = [newShape("RECT"), newImage({ photo_id: "photo" }, "Ảnh", 1)];
  writeElementClipboard({ v: 1, kind: "sketch2life-elements", ...a, copiedAt: 33, elements });
  expect(readElementClipboard(a)).toEqual({ ok: true, elements, samePlace: true });
  expect(readElementClipboard(b)).toEqual({ ok: true, elements, samePlace: false });
  writeElementClipboard({
    v: 1, kind: "sketch2life-elements", ...a, copiedAt: 34,
    elements: [...elements, newImage({ asset_ref: "upl_asset" }, "Ảnh", 1)],
  });
  expect(readElementClipboard(b)).toEqual({ ok: false, reason: "FOREIGN_ASSET" });
});

it.each([
  ["{", "CORRUPT"],
  ['{"v":2,"kind":"sketch2life-elements"}', "NEWER_VERSION"],
  [" ".repeat(256 * 1024 + 1), "TOO_LARGE"],
])("refuses invalid storage with reason %s", (value, reason) => {
  localStorage.setItem(ELEMENT_CLIPBOARD_KEY, value);
  expect(readElementClipboard(a)).toEqual({ ok: false, reason });
});
