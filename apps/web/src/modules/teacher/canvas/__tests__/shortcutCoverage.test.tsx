/// <reference types="node" />
import { readFileSync } from "node:fs";
import { renderHook } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { SHORTCUTS, shortcutBindings, shortcutId } from "../shortcutMap";
import { useCanvasKeys } from "../useCanvasKeys";

const KEY_NAMES: Record<string, string> = { arrowleft: "ArrowLeft", arrowright: "ArrowRight", arrowup: "ArrowUp", arrowdown: "ArrowDown", delete: "Delete", backspace: "Backspace", enter: "Enter", escape: "Escape", f10: "F10", contextmenu: "ContextMenu" };
const eventFor = (spec: { key: string; ctrl?: boolean; alt?: boolean; shift?: boolean }) => ({
  key: KEY_NAMES[spec.key] ?? spec.key, ctrlKey: Boolean(spec.ctrl), altKey: Boolean(spec.alt), shiftKey: Boolean(spec.shift), metaKey: false,
});

/** Ids that `useCanvasKeys` itself owns; every other id is owned by the shell, the page or the stage (checked in the source below). */
const KEY_HOOK_IDS = ["delete", "escape", "nudge", "nudgeFar", "edit", "copyStyle", "pasteStyle", "lock", "duplicate", "selectAll", "copy", "cut", "paste", "front", "back", "forward", "backward"];

describe("shortcut map is the single source", () => {
  it("every binding resolves back to its own id and no key is claimed twice", () => {
    const seen = new Map<string, string>();
    for (const { id } of SHORTCUTS) {
      const specs = shortcutBindings(id);
      expect(specs.length, id).toBeGreaterThan(0);
      for (const spec of specs) {
        expect(shortcutId(eventFor(spec)), `${id} ${JSON.stringify(spec)}`).toBe(id);
        const signature = JSON.stringify([spec.key, Boolean(spec.ctrl), Boolean(spec.alt), Boolean(spec.shift)]);
        expect(seen.get(signature), `${signature} claimed by ${id} and ${seen.get(signature)}`).toBeUndefined();
        seen.set(signature, id);
      }
    }
  });

  it("every id handled by useCanvasKeys fires exactly one handler once per binding", () => {
    const handlers = {
      onDelete: vi.fn(), onNudge: vi.fn(), onDuplicate: vi.fn(), onDeselect: vi.fn(() => true), onReorder: vi.fn(), onSelectAll: vi.fn(),
      onCopy: vi.fn(), onCut: vi.fn(), onPaste: vi.fn(), onEdit: vi.fn(), onToggleLock: vi.fn(), onCopyStyle: vi.fn(), onPasteStyle: vi.fn(),
    };
    const { result } = renderHook(() => useCanvasKeys(handlers));
    const total = () => Object.values(handlers).reduce((sum, fn) => sum + fn.mock.calls.length, 0);
    const root = document.createElement("div");
    for (const id of KEY_HOOK_IDS) {
      for (const spec of shortcutBindings(id)) {
        const before = total();
        result.current({ ...eventFor(spec), target: root, currentTarget: root, preventDefault: () => {}, nativeEvent: {} } as never);
        expect(total() - before, `${id} ${JSON.stringify(spec)}`).toBe(1);
      }
    }
  });

  it("every other id is read by a consumer, and every id is listed in the shortcuts popover source", () => {
    const read = (path: string) => readFileSync(`src/modules/teacher/${path}`, "utf8");
    const consumers = ["canvas/CanvasSlideEditor.tsx", "canvas/CanvasEditor.tsx", "pages/TeacherSlidesPage.tsx"].map(read).join("\n");
    for (const { id } of SHORTCUTS.filter(({ id: entry }) => !KEY_HOOK_IDS.includes(entry))) {
      const owned = new RegExp(`"${id}"|Object\\.hasOwn\\(SHAPE_KEYS`).test(consumers);
      const shape = ["rectangle", "ellipse", "line"].includes(id);
      expect(owned || shape, `${id} has no consumer`).toBe(true);
    }
    expect(read("canvas/CanvasSlideEditor.tsx")).toContain("SHORTCUTS.filter(");
  });
});
