/**
 * Selection commands shared by the canvas (keys, context menu) and the selection bar. Each command makes at most one
 * change, so it is one undo step. Locked elements are selectable, copyable, deletable and can be restacked, but never
 * moved by a command; they still count for "align to selection" bounds.
 */
import {
  alignElements, arrangeElements, centerOnPage, copyElements, distributeElements, moveElementsBy, pasteElements,
  overlayNotice, pruneSelection, removeElements, type AlignMode, type ArrangeMove,
} from "./canvasModel";
import { ELEMENT_CLIPBOARD_MESSAGES } from "./elementClipboard";
import { libraryBounds } from "./dropMath";
import type { StagePoint } from "./panel/panelItems";
import { clipboardRefusal, copyElementStyle, copyToClipboard, notePasted, readClipboard, readElementStyle } from "./canvasEditorMemory";
import { CANVAS_FULL_NOTICE, MAX_ELEMENTS, PASTE_NEEDS_FREE_NOTICE, type CanvasBlock, type CanvasElement } from "./canvasTypes";

const DUPLICATE_OFFSET = 20;
const isFull = (error: unknown) => error instanceof Error && error.message === "CANVAS_FULL";

export interface CommandContext {
  canvas: CanvasBlock;
  selectedIds: readonly string[];
  locked: ReadonlySet<string>;
  change: (next: CanvasBlock, mergeKey?: string) => void;
  select: (ids: string[]) => void;
  notice?: (message: string) => void;
  /** False on a slide that is not free: paste is refused with a notice. */
  canPaste?: boolean;
  lock?: (ids: string[], locked: boolean) => void;
  /** The slide being edited: a paste on another slide starts again at the first offset. */
  slideKey?: string;
  occurrenceId?: string;
}

export type CanvasCommands = ReturnType<typeof canvasCommands>;

export function canvasCommands(ctx: CommandContext) {
  const { canvas, locked } = ctx;
  const selection = pruneSelection([...ctx.selectedIds], canvas.elements);
  const movable = selection.filter((id) => !locked.has(id));
  const has = selection.length > 0;
  const allLocked = has && movable.length === 0;
  const commit = (elements: CanvasElement[], mergeKey?: string) => {
    if (elements === canvas.elements) return;
    ctx.change({ ...canvas, elements }, mergeKey);
  };
  /** Locked elements go back to where they were after a whole-selection layout. */
  const keepLocked = (elements: CanvasElement[]) => {
    if (locked.size === 0 || elements === canvas.elements) return elements;
    const before = new Map(canvas.elements.map((el) => [el.id, el]));
    return elements.map((el) => (locked.has(el.id) ? before.get(el.id) ?? el : el));
  };
  const addCopies = (copies: CanvasElement[], offset: number) => {
    try {
      const result = pasteElements(canvas.elements, copies, offset);
      if (result.ids.length === 0) return false;
      commit(result.elements);
      ctx.select(result.ids);
      return true;
    } catch (error) {
      if (!isFull(error)) throw error;
      ctx.notice?.(CANVAS_FULL_NOTICE);
      return false;
    }
  };

  const copySelection = (cut = false) => {
    if (!has) return false;
    try {
      copyToClipboard(copyElements(canvas.elements, selection), { cut, source: ctx.slideKey, occurrenceId: ctx.occurrenceId });
      return true;
    } catch {
      ctx.notice?.(ELEMENT_CLIPBOARD_MESSAGES.TOO_LARGE);
      return false;
    }
  };

  return {
    selection,
    movable,
    allLocked,
    selectAll: () => ctx.select(canvas.elements.map((el) => el.id)),
    deselect: () => ctx.select([]),
    remove: () => {
      if (!has) return;
      commit(removeElements(canvas.elements, selection));
      ctx.select([]);
    },
    copy: () => { copySelection(); },
    cut: () => {
      if (!copySelection(true)) return;
      commit(removeElements(canvas.elements, selection));
      ctx.select([]);
    },
    paste: (at?: StagePoint) => {
      if (ctx.canPaste === false) { ctx.notice?.(PASTE_NEEDS_FREE_NOTICE); return; }
      const clip = readClipboard(ctx.slideKey, ctx.occurrenceId);
      if (!clip) {
        const refusal = clipboardRefusal(ctx.slideKey, ctx.occurrenceId);
        if (refusal && refusal !== "EMPTY") ctx.notice?.(ELEMENT_CLIPBOARD_MESSAGES[refusal]);
        return;
      }
      const bounds = at ? libraryBounds(clip.elements) : null;
      const pasted = at && bounds ? clip.elements.map((element) => ({
        ...element, x: element.x + at.x - bounds.x - bounds.w / 2, y: element.y + at.y - bounds.y - bounds.h / 2,
      })) : clip.elements;
      if (addCopies(pasted, bounds ? 0 : clip.offset) && !bounds) notePasted(ctx.slideKey, ctx.occurrenceId);
    },
    copyStyle: () => {
      const element = canvas.elements.find(({ id }) => id === selection[0]);
      if (element && (element.type === "TEXT" || element.type === "SHAPE" || element.type === "IMAGE")) {
        copyElementStyle(element);
        ctx.notice?.("Đã sao chép kiểu.");
      } else ctx.notice?.("Chọn chữ, hình hoặc ảnh để sao chép kiểu.");
    },
    pasteStyle: () => {
      const style = readElementStyle();
      if (!style) { ctx.notice?.("Chưa có kiểu được sao chép."); return; }
      const selected = new Set(movable);
      let applied = false;
      const next = canvas.elements.map((element) => {
        if (!selected.has(element.id) || element.type !== style.type) return element;
        if (element.type === "TEXT" && style.type === "TEXT") {
          applied = true;
          return { ...element, ...style };
        }
        if (element.type === "SHAPE" && style.type === "SHAPE") {
          applied = true;
          return { ...element, ...style };
        }
        if (element.type === "IMAGE" && style.type === "IMAGE") {
          applied = true;
          return { ...element, ...style };
        }
        return element;
      });
      if (applied) commit(next);
      else ctx.notice?.("Chọn phần tử cùng loại và mở khóa để dán kiểu.");
    },
    duplicate: () => {
      if (!has) return;
      const copies = copyElements(canvas.elements, selection);
      // Repeat memory: while every copy would sit exactly on an element that is already there, step a further +20.
      const stacked = (offset: number) => copies.every((copy) => canvas.elements.some((element) => element.type === copy.type &&
        element.x === Math.round(copy.x + offset) && element.y === Math.round(copy.y + offset) && element.w === copy.w && element.h === copy.h));
      let offset = DUPLICATE_OFFSET;
      while (offset < DUPLICATE_OFFSET * MAX_ELEMENTS && stacked(offset)) offset += DUPLICATE_OFFSET;
      addCopies(copies, offset);
    },
    nudge: (dx: number, dy: number) => {
      if (movable.length === 0) return;
      commit(moveElementsBy(canvas.elements, movable, dx, dy), `nudge:${[...movable].sort().join(",")}`);
    },
    arrange: (move: ArrangeMove) => {
      if (!has) return;
      commit(arrangeElements(canvas.elements, selection, move));
      const unseen = overlayNotice(canvas.elements, selection, move);
      if (unseen) ctx.notice?.(unseen);
    },
    /** One element: to the page. Several: to the selection's bounds. */
    align: (mode: AlignMode, target: "page" | "selection" = selection.length > 1 ? "selection" : "page") => {
      if (movable.length === 0) return;
      commit(keepLocked(alignElements(canvas.elements, selection, mode, target)));
    },
    distribute: (axis: "x" | "y") => { if (movable.length > 0) commit(keepLocked(distributeElements(canvas.elements, selection, axis))); },
    centerOnPage: () => { if (movable.length > 0) commit(centerOnPage(canvas.elements, movable)); },
    toggleLock: () => { if (has) ctx.lock?.(selection, !allLocked); },
  };
}
