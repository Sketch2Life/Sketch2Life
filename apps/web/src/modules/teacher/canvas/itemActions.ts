import type { CanvasCommands } from "./canvasCommands";
import type { OverflowAction } from "./OverflowMenu";
import type { StagePoint } from "./panel/panelItems";

/**
 * The element menu, written once: the ⋯ menu beside the bar and the right-click / Shift+F10 menu on the slide both
 * list exactly these, so the two can never drift apart. `at` (a point, or a function read when the item runs) is where "Dán tại vị trí con trỏ" pastes.
 */
export function itemActionList(commands: CanvasCommands, options: { hasClipboard: boolean; at?: StagePoint | null | (() => StagePoint | null) }): OverflowAction[] {
  const none = commands.selection.length === 0;
  const pasteOff = !options.hasClipboard;
  return [
    { id: "copy", label: "Sao chép", run: commands.copy, disabled: none },
    { id: "cut", label: "Cắt", run: commands.cut, disabled: none },
    { id: "paste", label: "Dán", run: () => commands.paste(), disabled: pasteOff },
    { id: "paste-here", label: "Dán tại vị trí con trỏ", run: () => commands.paste((typeof options.at === "function" ? options.at() : options.at) ?? undefined), disabled: pasteOff },
    { id: "copy-style", label: "Sao chép kiểu", run: commands.copyStyle, disabled: none },
    { id: "paste-style", label: "Dán kiểu", run: commands.pasteStyle, disabled: none },
    { id: "forward", label: "Lên lớp trên", run: () => commands.arrange("forward"), disabled: none },
    { id: "backward", label: "Xuống lớp dưới", run: () => commands.arrange("backward"), disabled: none },
    { id: "center", label: "Căn giữa trang", run: commands.centerOnPage, disabled: commands.movable.length === 0 },
  ];
}
