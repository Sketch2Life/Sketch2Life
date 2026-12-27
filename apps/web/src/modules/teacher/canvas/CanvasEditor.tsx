import { EDITOR_SELECTION_COLOR } from "./editorTokens";
import { topLayer, useKeepInside } from "./useKeepInside";
import { useEffect, useMemo, useRef, useState, type ClipboardEvent } from "react";
import { Layer, Line, Rect, Transformer } from "react-konva";
import type Konva from "konva";
import { CanvasStage, type CanvasStageProps } from "./CanvasStage";
import { canvasCommands } from "./canvasCommands";
import { ELEMENT_CLIPBOARD_TYPE, hasClipboard } from "./canvasEditorMemory";
import { itemActionList } from "./itemActions";
import { atLeast, clampBox, copyElements, elementsInRect, moveElementsBy, pasteElements, selectionBounds, snapBox, transformElements, updateElement, type RotatedBox } from "./canvasModel";
import { CANVAS_FULL_NOTICE, LOCK_HINT, STAGE_H, STAGE_W, type CanvasBlock, type CanvasElement } from "./canvasTypes";
import { shortcutId } from "./shortcutMap";
import { isTyping, useCanvasKeys } from "./useCanvasKeys";

export interface CanvasEditorProps {
  canvas: CanvasBlock;
  occurrenceId: string;
  width: number;
  onChange: (next: CanvasBlock, mergeKey?: string) => void;
  /** Editor-only selection, as ids (never serialised). */
  selectedIds: string[];
  onSelect: (ids: string[]) => void;
  renderWidget?: CanvasStageProps["renderWidget"];
  onEditText: (id: string) => void;
  nativeClipboard?: boolean;
  /** Visible message, e.g. when the 60-element limit refuses a copy. */
  onNotice?: (message: string) => void;
  /** While the page is busy: no drag, resize or rotate, and a drop that was already under way goes back. */
  disabled?: boolean;
  /** Ids locked in this editing session: selectable and deletable, never dragged, resized or moved. */
  locked?: ReadonlySet<string>;
  onLock?: (ids: string[], locked: boolean) => void;
  /** False when the slide is not free: paste shows a notice instead. */
  canPaste?: boolean;
  /** The slide id: paste offsets start again on another slide. */
  slideKey?: string;
  /** Task 25: the drawn part of the scaled slide (see CanvasStage `area`). */
  area?: CanvasStageProps["area"];
  hiddenId?: string;
}

interface Guides { vertical: number[]; horizontal: number[] }
interface Marquee { x0: number; y0: number; x1: number; y1: number; additive: boolean }
interface Menu { x: number; y: number; ids: string[]; at: { x: number; y: number } }
interface GroupDrag { leader: string; ids: string[]; ended: boolean }
type KonvaEvent = { target: Konva.Node; evt?: Event & { altKey?: boolean; shiftKey?: boolean } };
const NO_GUIDES: Guides = { vertical: [], horizontal: [] };
const NO_LOCKS: ReadonlySet<string> = new Set();
const KEEP_RATIO = new Set<CanvasElement["type"]>(["IMAGE", "WIDGET", "VIDEO"]);
const HIT_FILL = "rgba(0,0,0,0.005)";

const MARQUEE_MIN = 3;
/** Snap distance on screen, whatever the zoom. */
const SNAP_PX = 5;
const MENU_W = 184;
const TINY_PX = 30;
const MENU_H = 8 * 36 + 12;
/** Several nodes scale as one zoom: corners only, so every member keeps its shape (no skew) and its font grows evenly. */
const CORNERS = ["top-left", "top-right", "bottom-left", "bottom-right"];

const isFull = (error: unknown) => error instanceof Error && error.message === "CANVAS_FULL";
const EDIT_CSS = ".ed-canvas [data-widget]{pointer-events:none}";
const finite = (v: number, fallback: number) => (Number.isFinite(v) ? v : fallback);
const centreOf = (box: RotatedBox) => ({ x: box.x + box.w / 2, y: box.y + box.h / 2 });
const key = (prefix: string, ids: readonly string[]) => `${prefix}:${[...ids].sort().join(",")}`;

/**
 * Selection (one or many), drag, resize, rotate, snap, marquee, clipboard and context menu for a canvas slide.
 * Each element (widgets too) has an invisible Konva hit rectangle, centre-positioned like the drawn group, that
 * carries the pointer handlers and the Transformer, so click order follows array order. Widgets are HTML above
 * the stage; a scoped style turns their pointer events off while editing so the hit rectangles receive them.
 * While dragging or transforming, local preview boxes are drawn by the stage; onChange fires once at the end.
 */
export function CanvasEditor({
  canvas, occurrenceId, width, onChange, selectedIds, onSelect, renderWidget, onEditText, onNotice, hiddenId, disabled = false,
  locked = NO_LOCKS, onLock, canPaste = true, slideKey, area, nativeClipboard,
}: CanvasEditorProps) {
  const scale = width / STAGE_W;
  const height = (width * STAGE_H) / STAGE_W;
  const [preview, setPreview] = useState<Record<string, RotatedBox> | null>(null);
  const [marquee, setMarquee] = useState<Marquee | null>(null);
  const [menu, setMenu] = useState<Menu | null>(null);
  const rootRef = useRef<HTMLDivElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);
  useKeepInside(menuRef, menu);
  const marqueeRef = useRef<Marquee | null>(null);
  const dragRef = useRef<GroupDrag | null>(null);
  const trRef = useRef<Konva.Transformer>(null);
  const hitRefs = useRef<Record<string, Konva.Rect | null>>({});
  /** The drawn element groups (content layer), moved by hand during a drag. */
  const groupRefs = useRef<Record<string, Konva.Group | null>>({});
  const guideV = useRef<Konva.Line | null>(null);
  const guideH = useRef<Konva.Line | null>(null);

  const shown = useMemo<CanvasBlock>(() => {
    if (!preview) return canvas;
    return { ...canvas, elements: canvas.elements.map((e) => (preview[e.id] ? ({ ...e, ...clampBox(preview[e.id]) } as CanvasElement) : e)) };
  }, [canvas, preview]);

  // One context for every command path (keys, context menu): the same slide key keeps one clipboard offset run.
  const commandContext = {
    occurrenceId, canvas, locked, change: onChange, select: onSelect, notice: onNotice, canPaste, lock: onLock, slideKey };
  const commands = canvasCommands({
    ...commandContext, selectedIds });
  const { selection, movable } = commands;
  const multi = movable.length > 1;
  const single = selection.length === 1 ? canvas.elements.find((e) => e.id === selection[0]) ?? null : null;
  // Keep the ratio for a group, and for whatever is in the Transformer when it is all images, widgets or video.
  const keepRatio = multi || (movable.length > 0 && movable.every((id) => KEEP_RATIO.has(canvas.elements.find((e) => e.id === id)?.type ?? "TEXT")));
  const movableKey = movable.join(",");
  // Task 25: at 10% an element can be a few px on screen and the 10px handles would cover it, so a click, a drag or a
  // right-click would land on a handle. Below 30px on screen (both sides) the resize handles go; zoom in to resize.
  const trBox = movable.length ? selectionBounds(canvas.elements, movable) : null;
  const tinyOnScreen = Boolean(trBox && Math.max(trBox.w, trBox.h) * scale < TINY_PX);

  useEffect(() => {
    const tr = trRef.current;
    if (!tr) return;
    const nodes = movable.map((id) => hitRefs.current[id]).filter((n): n is Konva.Rect => Boolean(n));
    tr.nodes(nodes);
    tr.getLayer()?.batchDraw();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [movableKey, canvas]);

  /** Put the hit node on a box: a committed value equal to the old prop is not re-applied by React. */
  const place = (node: Konva.Node | null | undefined, box: RotatedBox) => {
    if (!node) return;
    node.position(centreOf(box));
    node.rotation(box.rotation);
  };
  const placeAll = (ids: readonly string[], elements: CanvasElement[], except?: Konva.Node) => {
    for (const id of ids) {
      const node = hitRefs.current[id];
      const el = elements.find((e) => e.id === id);
      if (node && node !== except && el) place(node, el);
    }
  };

  /* ---------- Drag (one element or the whole selection) ---------- */

  /**
   * Drag preview without React: puts the drawn groups and the widget overlays of `ids` on the boxes in `elements`
   * and repaints the content layer once. Nothing is committed and the editor does not re-render.
   */
  const paint = (ids: readonly string[], elements: readonly CanvasElement[]) => {
    const layers = new Set<{ batchDraw: () => unknown }>();
    for (const id of ids) {
      const el = elements.find((x) => x.id === id);
      if (!el) continue;
      const box = clampBox(el);
      const group = groupRefs.current[id];
      if (group) {
        group.position(centreOf(box));
        const layer = group.getLayer();
        if (layer) layers.add(layer);
      }
      const overlay = rootRef.current?.querySelector<HTMLElement>(`[data-widget="${CSS.escape(id)}"]`);
      if (overlay) {
        overlay.style.left = `${box.x * scale}px`;
        overlay.style.top = `${box.y * scale}px`;
      }
    }
    layers.forEach((layer) => layer.batchDraw());
  };
  /** Snap guides on the overlay layer, set by hand (at most one vertical and one horizontal). */
  const showGuides = (next: Guides) => {
    const set = (line: Konva.Line | null, at: number | undefined, points: (v: number) => number[]) => {
      if (!line) return;
      line.visible(at !== undefined);
      if (at !== undefined) line.points(points(at));
    };
    set(guideV.current, next.vertical[0], (x) => [x, 0, x, STAGE_H]);
    set(guideH.current, next.horizontal[0], (y) => [0, y, STAGE_W, y]);
    (guideV.current ?? guideH.current)?.getLayer()?.batchDraw();
  };

  /** What a drag that starts on `el` moves: the unlocked selection if el is in it, else el alone. */
  const groupFor = (el: CanvasElement, shift = false) => {
    if (locked.has(el.id)) return [];
    if (selection.includes(el.id)) return movable;
    return shift ? [...movable, el.id] : [el.id];
  };
  const isFollower = (id: string, includeEnded = false) => {
    const g = dragRef.current;
    return Boolean(g && (includeEnded || !g.ended) && g.leader !== id && g.ids.includes(id));
  };
  /** The group moved so the leader's centre is on its node, snapped as one box to everything else. */
  const moved = (el: CanvasElement, node: Konva.Node, ids: string[]) => {
    const start = centreOf(el);
    let dx = finite(node.x(), start.x) - start.x;
    let dy = finite(node.y(), start.y) - start.y;
    const bounds = selectionBounds(canvas.elements, ids) ?? { x: el.x, y: el.y, w: el.w, h: el.h };
    const box = { ...bounds, x: bounds.x + dx, y: bounds.y + dy };
    const rest = canvas.elements.filter((e) => !ids.includes(e.id)).map(({ x, y, w, h }) => ({ x, y, w, h }));
    // Snap within 5 screen pixels at any zoom (Task 21): 5 / scale stage units.
    const snap = snapBox(box, rest, SNAP_PX / scale);
    dx += snap.x - box.x;
    dy += snap.y - box.y;
    return { guides: snap.guides, dx, dy, elements: moveElementsBy(canvas.elements, ids, dx, dy) };
  };
  const dragStart = (el: CanvasElement) => (e: KonvaEvent) => {
    if (isFollower(el.id)) return;
    const shift = Boolean(e.evt?.shiftKey);
    if (!selection.includes(el.id)) onSelect(shift ? [...selection, el.id] : [el.id]);
    dragRef.current = { leader: el.id, ids: groupFor(el, shift), ended: false };
  };
  const dragMove = (el: CanvasElement) => (e: KonvaEvent) => {
    if (disabled || isFollower(el.id)) return;
    const ids = dragRef.current?.leader === el.id ? dragRef.current.ids : groupFor(el);
    if (ids.length === 0) return;
    // No React state here (Task 22): guides and drawn nodes move by hand; dragend commits.
    const result = moved(el, e.target, ids);
    showGuides(result.guides);
    paint(ids, result.elements);
  };
  const dragEnd = (el: CanvasElement) => (e: KonvaEvent) => {
    if (isFollower(el.id, true)) return; // the leader's drop commits the whole group
    const g = dragRef.current;
    const ids = g?.leader === el.id ? g.ids : groupFor(el);
    if (g) {
      g.ended = true;
      setTimeout(() => { if (dragRef.current === g) dragRef.current = null; }, 0);
    }
    showGuides(NO_GUIDES);
    setPreview(null); // no-op unless a transform preview was left behind
    // Drawn nodes go back on the committed boxes; a commit below then moves them through their props.
    paint(ids, canvas.elements);
    if (disabled || ids.length === 0) { place(e.target, el); placeAll(ids, canvas.elements, e.target); return; }
    const result = moved(el, e.target, ids);
    if (e.evt?.altKey) {
      // Alt-drag: the originals stay, copies land where the drop is (only if they fit in 60).
      place(e.target, el);
      placeAll(ids, canvas.elements, e.target);
      const copies = moveElementsBy(copyElements(canvas.elements, ids), ids, result.dx, result.dy);
      try {
        const pasted = pasteElements(canvas.elements, copies, 0);
        onChange({ ...canvas, elements: pasted.elements });
        onSelect(pasted.ids);
      } catch (error) {
        if (!isFull(error)) throw error;
        onNotice?.(CANVAS_FULL_NOTICE);
      }
      return;
    }
    onChange({ ...canvas, elements: result.elements }, key("move", ids));
    // A snapped or clamped drop can equal the old x/y prop, which React then does not re-apply: move the hit nodes by hand.
    const mine = result.elements.find((x) => x.id === el.id);
    if (mine) place(e.target, mine);
    placeAll(ids, result.elements, e.target);
  };

  /* ---------- Resize and rotate ---------- */

  /** Scale is folded into size (absolute, so a flip cannot make it negative); the centre is the pivot. */
  const scaledBox = (el: CanvasElement, node: Konva.Node) => {
    const w = el.w * Math.abs(finite(node.scaleX(), 1));
    const h = el.h * Math.abs(finite(node.scaleY(), 1));
    const cx = finite(node.x(), el.x + el.w / 2);
    const cy = finite(node.y(), el.y + el.h / 2);
    return { x: cx - w / 2, y: cy - h / 2, w, h, rotation: finite(node.rotation(), el.rotation) };
  };
  const transforming = (el: CanvasElement) => (e: KonvaEvent) => { if (!disabled && !multi) setPreview({ [el.id]: scaledBox(el, e.target) }); };
  const transformEnd = (el: CanvasElement) => (e: KonvaEvent) => {
    if (multi) return; // the Transformer's own transformend commits the whole selection
    const box = scaledBox(el, e.target);
    e.target.scaleX(1);
    e.target.scaleY(1);
    setPreview(null);
    if (disabled) { place(e.target, el); return; }
    // A clamped size or a normalised rotation can equal the old props: put the node on what was committed.
    const clamped = atLeast(el, clampBox(box));
    onChange(updateElement(canvas, el.id, clamped), `resize:${el.id}`);
    place(e.target, clamped);
  };
  const groupNodes = () => movable.flatMap((id) => {
    const node = hitRefs.current[id];
    const el = canvas.elements.find((x) => x.id === id);
    return node && el ? [{ id, node, el }] : [];
  });
  const groupTransforming = () => {
    if (disabled || !multi) return;
    setPreview(Object.fromEntries(groupNodes().map(({ id, node, el }) => [id, scaledBox(el, node)])));
  };
  /** Several nodes: fold each node's scale into its own box (and a text's font), then one change. */
  const groupTransformEnd = () => {
    if (!multi) return;
    const parts = groupNodes().map(({ id, node, el }) => {
      const change = { id, box: atLeast(el, scaledBox(el, node)), scale: Math.abs(finite(node.scaleY(), 1)) };
      node.scaleX(1);
      node.scaleY(1);
      return { change, node, el };
    });
    setPreview(null);
    if (disabled) { for (const p of parts) place(p.node, p.el); return; }
    const elements = transformElements(canvas.elements, parts.map((p) => p.change));
    onChange({ ...canvas, elements }, key("resize", movable));
    for (const p of parts) {
      const next = elements.find((x) => x.id === p.change.id);
      if (next) place(p.node, next);
    }
  };

  /* ---------- Click, marquee and context menu ---------- */

  const clickElement = (el: CanvasElement) => (e?: { evt?: { shiftKey?: boolean } }) => {
    if (e?.evt?.shiftKey) onSelect(selection.includes(el.id) ? selection.filter((id) => id !== el.id) : [...selection, el.id]);
    else onSelect([el.id]);
  };
  const toStage = (clientX: number, clientY: number) => {
    const rect = rootRef.current?.getBoundingClientRect();
    return { x: (clientX - (rect?.left ?? 0)) / scale, y: (clientY - (rect?.top ?? 0)) / scale };
  };
  const startMarquee = (e: { evt?: MouseEvent | { button?: number; clientX: number; clientY: number; shiftKey?: boolean } }) => {
    const evt = e.evt;
    if (!evt || (evt.button !== undefined && evt.button !== 0)) return;
    const at = toStage(evt.clientX, evt.clientY);
    const next = { x0: at.x, y0: at.y, x1: at.x, y1: at.y, additive: Boolean(evt.shiftKey) };
    marqueeRef.current = next;
    setMarquee(next);
  };
  const marqueeMoved = (m: Marquee | null) => Boolean(m && Math.hypot(m.x1 - m.x0, m.y1 - m.y0) * scale >= MARQUEE_MIN);
  const marqueeActive = marquee !== null;
  const selectionRef = useRef(selection);
  selectionRef.current = selection;
  const elementsRef = useRef(canvas.elements);
  elementsRef.current = canvas.elements;
  const onSelectRef = useRef(onSelect);
  onSelectRef.current = onSelect;
  useEffect(() => {
    if (!marqueeActive) return undefined;
    const move = (event: MouseEvent) => {
      const cur = marqueeRef.current;
      if (!cur) return;
      const at = toStage(event.clientX, event.clientY);
      const next = { ...cur, x1: at.x, y1: at.y };
      marqueeRef.current = next;
      setMarquee(next);
    };
    const up = (event: MouseEvent) => {
      move(event);
      const m = marqueeRef.current;
      marqueeRef.current = null;
      setMarquee(null);
      if (!m || !marqueeMoved(m)) return; // a plain click: the background's click handler clears the selection
      const area = { x: Math.min(m.x0, m.x1), y: Math.min(m.y0, m.y1), w: Math.abs(m.x1 - m.x0), h: Math.abs(m.y1 - m.y0) };
      const hits = elementsInRect(elementsRef.current, area);
      const base = m.additive ? selectionRef.current : [];
      onSelectRef.current([...base, ...hits.filter((id) => !base.includes(id))]);
    };
    window.addEventListener("mousemove", move);
    window.addEventListener("mouseup", up);
    return () => { window.removeEventListener("mousemove", move); window.removeEventListener("mouseup", up); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [marqueeActive]);
  const clickBackground = (e?: { evt?: { shiftKey?: boolean } }) => {
    if (marqueeMoved(marqueeRef.current)) return; // the end of a marquee drag, not a click
    if (!e?.evt?.shiftKey) onSelect([]);
  };

  /**
   * Opens at a client point, flipped left/up when it would leave the window. The menu is in the top layer, so the
   * slide, the workspace and the slide strip never cover or cut it.
   */
  const showMenuAt = (clientX: number, clientY: number, ids: string[]) => {
    const rect = rootRef.current?.getBoundingClientRect();
    const at = { x: (clientX - (rect?.left ?? 0)) / scale, y: (clientY - (rect?.top ?? 0)) / scale };
    const x = clientX + MENU_W > window.innerWidth ? clientX - MENU_W : clientX;
    const y = clientY + MENU_H > window.innerHeight ? clientY - MENU_H : clientY;
    setMenu({ x: Math.max(0, x), y: Math.max(0, y), ids, at });
  };
  const openMenu = (el: CanvasElement | null) => (e: { evt?: { preventDefault?: () => void; clientX: number; clientY: number } }) => {
    e.evt?.preventDefault?.();
    let ids: string[] = [];
    if (el) {
      ids = selection.includes(el.id) ? selection : [el.id];
      if (!selection.includes(el.id)) onSelect(ids);
    } else if (selection.length) onSelect([]);
    showMenuAt(e.evt?.clientX ?? 0, e.evt?.clientY ?? 0, ids);
  };
  /** ContextMenu key or Shift+F10: the menu opens at the centre of the selection (or of the stage). */
  const openMenuFromKeys = () => {
    const bounds = selectionBounds(canvas.elements, selection) ?? { x: 0, y: 0, w: STAGE_W, h: STAGE_H };
    const rect = rootRef.current?.getBoundingClientRect();
    showMenuAt((rect?.left ?? 0) + (bounds.x + bounds.w / 2) * scale, (rect?.top ?? 0) + (bounds.y + bounds.h / 2) * scale, selection);
  };
  const menuOpen = menu !== null;
  useEffect(() => {
    if (!menuOpen) return undefined;
    // Any pointerdown outside the menu, anywhere in the document, closes it.
    const outside = (event: Event) => { if (!menuRef.current?.contains(event.target as Node)) setMenu(null); };
    document.addEventListener("pointerdown", outside, true);
    return () => document.removeEventListener("pointerdown", outside, true);
  }, [menuOpen]);
  const closeMenu = () => {
    setMenu(null);
    rootRef.current?.focus({ preventScroll: true });
  };
  useEffect(() => { if (menu) menuRef.current?.querySelector<HTMLButtonElement>("button:not(:disabled)")?.focus({ preventScroll: true }); }, [menu]);
  const menuCommands = menu ? canvasCommands({
    ...commandContext, selectedIds: menu.ids }) : null;
  const menuItems = menuCommands ? [
    ...itemActionList(menuCommands, { hasClipboard: hasClipboard(), at: menu?.at }).map(({ label, run, disabled }) => ({ label, run, off: Boolean(disabled) })),
    { label: "Nhân đôi", run: menuCommands.duplicate, off: menu!.ids.length === 0 },
    { label: "Xóa", run: menuCommands.remove, off: menu!.ids.length === 0 },
    { label: menuCommands.allLocked ? "Mở khóa" : "Khóa", run: menuCommands.toggleLock, off: menu!.ids.length === 0 || !onLock },
  ] : [];

  const onKeyDown = useCanvasKeys({
    enabled: !disabled,
    onDelete: commands.remove,
    onNudge: commands.nudge,
    onDuplicate: commands.duplicate,
    onDeselect: () => { const had = selectedIds.length > 0 || menu !== null; setMenu(null); commands.deselect(); return had; },
    onReorder: (to) => commands.arrange(to === "FRONT" ? "front" : to === "BACK" ? "back" : to === "FORWARD" ? "forward" : "backward"),
    onSelectAll: commands.selectAll,
    onCopy: nativeClipboard ? undefined : commands.copy,
    onCut: nativeClipboard ? undefined : commands.cut,
    onPaste: nativeClipboard ? undefined : commands.paste,
    onEdit: single?.type === "TEXT" && !locked.has(single.id) ? () => onEditText(single.id) : undefined,
    onToggleLock: selectedIds.length && onLock ? commands.toggleLock : undefined,
    onCopyStyle: commands.copyStyle,
    onPasteStyle: commands.pasteStyle,
  });

  const writeElementClipboard = (event: ClipboardEvent<HTMLDivElement>, cut: boolean) => {
    if (!nativeClipboard || disabled || isTyping(event.target) || !selectedIds.length) return;
    event.clipboardData.setData(ELEMENT_CLIPBOARD_TYPE, "1");
    event.preventDefault();
    if (cut) commands.cut();
    else commands.copy();
  };

  const lockedShown = shown.elements.filter((el) => locked.has(el.id));
  const box = marquee ? { left: Math.min(marquee.x0, marquee.x1) * scale, top: Math.min(marquee.y0, marquee.y1) * scale, width: Math.abs(marquee.x1 - marquee.x0) * scale, height: Math.abs(marquee.y1 - marquee.y0) * scale } : null;

  return (
    <div
      ref={rootRef}
      tabIndex={0}
      data-testid="editor-stage" className="ed-canvas"
      onKeyDown={(e) => {
        if (!disabled && shortcutId(e) === "contextMenu" && e.target === rootRef.current) {
          e.preventDefault();
          openMenuFromKeys();
          return;
        }
        onKeyDown(e);
      }}
      onPointerDown={(e) => {
        const t = e.target as HTMLElement;
        if (!/^(INPUT|TEXTAREA|SELECT|BUTTON)$/.test(t.tagName)) rootRef.current?.focus({ preventScroll: true });
      }}
      onCopy={(event) => writeElementClipboard(event, false)}
      onCut={(event) => writeElementClipboard(event, true)}
      onContextMenu={(e) => e.preventDefault()}
      style={{ position: "relative", width, height, outline: "none" }}
    >
      <style>{EDIT_CSS}</style>
      <CanvasStage canvas={shown} occurrenceId={occurrenceId} width={width} selectedId={single?.id} renderWidget={renderWidget} nodeRefs={groupRefs} area={area} hiddenId={hiddenId}>
        <Layer>
          <Rect id="canvas-bg" x={0} y={0} width={STAGE_W} height={STAGE_H} fill={HIT_FILL} onMouseDown={startMarquee} onClick={clickBackground} onTap={() => onSelect([])} onContextMenu={openMenu(null)} />
          {canvas.elements.map((el) => (
            <Rect
              key={el.id}
              id={`hit:${el.id}`}
              ref={(node: Konva.Rect | null) => { hitRefs.current[el.id] = node; }}
              x={el.x + el.w / 2}
              y={el.y + el.h / 2}
              offsetX={el.w / 2}
              offsetY={el.h / 2}
              width={el.w}
              height={el.h}
              rotation={el.rotation}
              fill={HIT_FILL}
              draggable={!disabled && !locked.has(el.id)}
              onClick={clickElement(el)}
              onTap={() => onSelect([el.id])}
              onDragStart={dragStart(el)}
              onDragMove={dragMove(el)}
              onDragEnd={dragEnd(el)}
              onTransform={transforming(el)}
              onTransformEnd={transformEnd(el)}
              onContextMenu={openMenu(el)}
              // A double click opens what the element holds: its words, or the picture to crop.
              onDblClick={() => { if (el.type === "TEXT" || el.type === "IMAGE") onEditText(el.id); }}
              onDblTap={() => { if (el.type === "TEXT" || el.type === "IMAGE") onEditText(el.id); }}
            />
          ))}
          {/* Locked elements are not in the Transformer: a dashed outline shows they are selected. */}
          {shown.elements.filter((el) => locked.has(el.id) && selection.includes(el.id)).map((el) => (
            <Rect key={`lock:${el.id}`} x={el.x + el.w / 2} y={el.y + el.h / 2} offsetX={el.w / 2} offsetY={el.h / 2} width={el.w} height={el.h} rotation={el.rotation} stroke={EDITOR_SELECTION_COLOR} strokeWidth={2 / scale} dash={[6 / scale, 4 / scale]} listening={false} />
          ))}
          <Line id="guide-v" ref={guideV} points={[0, 0, 0, STAGE_H]} visible={false} stroke="#EC4899" strokeWidth={1 / scale} listening={false} perfectDrawEnabled={false} />
          <Line id="guide-h" ref={guideH} points={[0, 0, STAGE_W, 0]} visible={false} stroke="#EC4899" strokeWidth={1 / scale} listening={false} perfectDrawEnabled={false} />
          <Transformer
            ref={trRef}
            rotateEnabled={!disabled}
            resizeEnabled={!disabled && !tinyOnScreen}
            keepRatio={keepRatio}
            // A picture is never stretched: corners only (Shift keeps the ratio too). "Cắt ảnh" changes its frame.
            enabledAnchors={multi || (movable.length > 0 && movable.every((id) => canvas.elements.find((e) => e.id === id)?.type === "IMAGE")) ? CORNERS : undefined}
            ignoreStroke
            flipEnabled={false}
            borderStroke={EDITOR_SELECTION_COLOR}
            anchorStroke={EDITOR_SELECTION_COLOR}
            onTransform={groupTransforming}
            onTransformEnd={groupTransformEnd}
            onContextMenu={(e: { evt?: { preventDefault?: () => void; clientX: number; clientY: number } }) => { e.evt?.preventDefault?.(); showMenuAt(e.evt?.clientX ?? 0, e.evt?.clientY ?? 0, selection); }}
            boundBoxFunc={(oldBox, newBox) => (Math.abs(newBox.width) < 8 * scale || Math.abs(newBox.height) < 8 * scale ? oldBox : newBox)}
          />
        </Layer>
      </CanvasStage>
      {lockedShown.map((el) => (
        <span
          key={`badge:${el.id}`}
          data-lock-badge={el.id}
          className="ed-canvas-lock"
          role="img"
          aria-label={`Đã khóa. ${LOCK_HINT}`}
          title={LOCK_HINT}
          onClick={(e) => clickElement(el)({ evt: { shiftKey: e.shiftKey } })}
          style={{ left: Math.max(0, (el.x + el.w) * scale - 24), top: Math.max(0, el.y * scale + 4) }}
        >
          🔒
        </span>
      ))}
      {box && <div data-marquee="" className="ed-canvas-marquee" style={box} />}
      {menu && (
        <div
          ref={menuRef}
          popover={topLayer()}
          role="menu"
          aria-label="Thao tác phần tử"
          className="ed-canvas-menu"
          style={{ left: menu.x, top: menu.y }}
          onKeyDown={(e) => {
            if (e.key === "Escape") { e.stopPropagation(); closeMenu(); return; }
            if (e.key === "ArrowDown" || e.key === "ArrowUp") {
              e.preventDefault();
              e.stopPropagation();
              const items = Array.from(menuRef.current?.querySelectorAll<HTMLButtonElement>("button:not(:disabled)") ?? []);
              const at = items.indexOf(document.activeElement as HTMLButtonElement);
              items[(at + (e.key === "ArrowDown" ? 1 : items.length - 1)) % items.length]?.focus();
              return;
            }
            e.stopPropagation();
          }}
        >
          {menuItems.map((item) => (
            <button key={item.label} type="button" role="menuitem" disabled={item.off} onClick={() => { item.run(); closeMenu(); }}>{item.label}</button>
          ))}
        </div>
      )}
    </div>
  );
}
