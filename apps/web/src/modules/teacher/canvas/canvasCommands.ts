/**
 * Selection commands shared by the canvas (keys, context menu) and the selection bar. Each command makes at most one
 * change, so it is one undo step. Locked elements are selectable, copyable, deletable and can be restacked, but never
 * moved by a command; they still count for "align to selection" bounds.
 */
import {
  alignElements, arrangeElements, centerOnPage, copyElements, distributeElements, moveElementsBy, pasteElements,
  pruneSelection, removeElements, type AlignMode, type ArrangeMove,
} from "./canvasModel";
import { copyToClipboard, notePasted, readClipboard } from "./canvasEditorMemory";
import { CANVAS_FULL_NOTICE, PASTE_NEEDS_FREE_NOTICE, type CanvasBlock, type CanvasElement } from "./canvasTypes";

const DUPLICATE_OFFSET = 24;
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
    copy: () => { if (has) copyToClipboard(copyElements(canvas.elements, selection), { source: ctx.slideKey }); },
    cut: () => {
      if (!has) return;
      copyToClipboard(copyElements(canvas.elements, selection), { cut: true, source: ctx.slideKey });
      commit(removeElements(canvas.elements, selection));
      ctx.select([]);
    },
    paste: () => {
      const clip = readClipboard(ctx.slideKey);
      if (!clip || clip.elements.length === 0) return;
      if (ctx.canPaste === false) { ctx.notice?.(PASTE_NEEDS_FREE_NOTICE); return; }
      if (addCopies(clip.elements, clip.offset)) notePasted(ctx.slideKey);
    },
    duplicate: () => { if (has) addCopies(copyElements(canvas.elements, selection), DUPLICATE_OFFSET); },
    nudge: (dx: number, dy: number) => {
      if (movable.length === 0) return;
      commit(moveElementsBy(canvas.elements, movable, dx, dy), `nudge:${[...movable].sort().join(",")}`);
    },
    arrange: (move: ArrangeMove) => { if (has) commit(arrangeElements(canvas.elements, selection, move)); },
    /** One element: to the page. Several: to the selection's bounds. */
    align: (mode: AlignMode) => {
      if (movable.length === 0) return;
      commit(keepLocked(alignElements(canvas.elements, selection, mode, selection.length > 1 ? "selection" : "page")));
    },
    distribute: (axis: "x" | "y") => { if (movable.length > 0) commit(keepLocked(distributeElements(canvas.elements, selection, axis))); },
    centerOnPage: () => { if (movable.length > 0) commit(centerOnPage(canvas.elements, movable)); },
    toggleLock: () => { if (has) ctx.lock?.(selection, !allLocked); },
  };
}
