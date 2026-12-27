import { expect, it } from "vitest";
import { SHORTCUTS, shortcutId, shortcutLabel } from "../shortcutMap";

it("uses one list for keyboard bindings and tooltips", () => {
  expect(new Set(SHORTCUTS.map(({ id }) => id)).size).toBe(SHORTCUTS.length);
  expect(shortcutLabel("ellipse")).toBe("Hình tròn (O)");
  expect(shortcutId({ key: "o" })).toBe("ellipse");
  expect(shortcutId({ key: "/", ctrlKey: false })).toBe("search");
  expect(shortcutId({ key: "p", ctrlKey: true })).toBeUndefined();
  expect(shortcutId({ key: "v", metaKey: true, altKey: true })).toBe("pasteStyle");
  expect(shortcutId({ key: "}", code: "BracketRight", ctrlKey: true, shiftKey: true })).toBe("front");
});
