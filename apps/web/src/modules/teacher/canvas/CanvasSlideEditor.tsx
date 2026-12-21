import "./canvas-editor.css";
import { useEffect, useLayoutEffect, useRef, useState, type KeyboardEvent, type PointerEvent as ReactPointerEvent, type RefObject } from "react";
import type { SlideBlock } from "../../../shared/slides/slideBlocks";
import { CanvasEditor } from "./CanvasEditor";
import { CanvasStage, type CanvasStageProps } from "./CanvasStage";
import { canvasCommands } from "./canvasCommands";
import { lockedIds, setLocked } from "./canvasEditorMemory";
import { Icon } from "./canvasIcons";
import { addElement, canPasteInto, pruneSelection, reorder, selectionBounds, updateElement } from "./canvasModel";
import { CANVAS_FULL_NOTICE, MAX_ELEMENTS, STAGE_H, STAGE_W, canvasOf, isCanvasBlock, type CanvasBlock, type CanvasElement, type CanvasImage, type CanvasText } from "./canvasTypes";
import { BackgroundBar, MiniBar, MultiSelectionBar, SelectionBar, barDensity } from "./SelectionBar";
import { TextOverlay } from "./TextOverlay";
import {
  ZOOM_MAX, ZOOM_MIN, ZOOM_PRESETS, centredPan, clampPan, clampZoom, fitZoom, recallView, rememberView, stageWindow, wheelZoom, zoomAt,
  zoomIn as nextZoomIn, zoomOut as nextZoomOut, type Point, type Size, type ZoomView,
} from "./canvasZoom";
import { ToolRail } from "./ToolRail";
import { WidgetBody } from "./WidgetLayer";

/**
 * FEAT-120: a free-form slide in the slides page. This module is loaded with React.lazy, so konva is only
 * downloaded when a free slide is shown.
 */

export interface CanvasSlide { slide_id: string; title: string; layout?: string | null; blocks?: SlideBlock[] }
export type CanvasSlidePatch = { title?: string; blocks?: SlideBlock[] };

const EMPTY: CanvasBlock = { type: "CANVAS", background: "#FFFFFF", elements: [] };

/*
 * Zoom and pan (Task 25): "fit" by default, 10% to 400%. Buttons, the percentage menu and Ctrl+= / Ctrl+- move through
 * the Canva presets; Ctrl+wheel and pinch zoom smoothly toward the cursor; a plain wheel, Space+drag, the hand tool (H)
 * and a middle-button drag pan. The stage stays 1280x720 logical: the slide box is scaled and translated in the
 * workspace, and only its visible part is drawn by Konva (canvasZoom.stageWindow).
 */
/** Grey workspace padding around the slide, in screen px. */
const WORK_PAD = 24;
/** Floating mini bar: three 36px buttons, 4px padding and gaps. */
const MINI_W = 3 * 36 + 2 * 4 + 2 * 2 + 2;
const MINI_H = 46;
const MINI_GAP = 10;
/** Konva's rotate handle sits 50px above the Transformer box: the bar goes above it, never on it. */
const ROTATE_HANDLE = 50 + 6;
/** A percent as the slide box can draw it (a whole number of px wide). */
const drawable = (pct: number) => (Math.round((STAGE_W * clampZoom(pct)) / 100) / STAGE_W) * 100;
const widthAt = (pct: number) => Math.round((STAGE_W * pct) / 100);
const samePan = (a: Point, b: Point) => Math.abs(a.x - b.x) < 0.01 && Math.abs(a.y - b.y) < 0.01;
const isButton = (el: EventTarget | null) => el instanceof HTMLElement && /^(BUTTON|A|SUMMARY)$/.test(el.tagName);
const HAND = (
  <svg width={18} height={18} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.75} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">
    <path d="M18 11V6a2 2 0 0 0-4 0M14 10V4a2 2 0 0 0-4 0v2M10 10.5V6a2 2 0 0 0-4 0v8" />
    <path d="M18 8a2 2 0 1 1 4 0v6a8 8 0 0 1-8 8h-2c-2.8 0-4.5-.86-6-2.34l-3.6-3.6a2 2 0 0 1 2.83-2.82L7 15" />
  </svg>
);
const isField = (el: EventTarget | null) => el instanceof HTMLElement && (/^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName) || el.isContentEditable);

/** At most ten rows (Task 20). */
const SHORTCUTS: [string, string][] = [
  ["Bấm / Shift+bấm", "Chọn / thêm hoặc bỏ một phần tử"],
  ["Kéo trên nền trống", "Chọn nhiều phần tử"],
  ["Ctrl+A · Esc", "Chọn tất cả · bỏ chọn"],
  ["Ctrl+C · Ctrl+X · Ctrl+V", "Sao chép · cắt · dán (cả sang slide tự do khác)"],
  ["Ctrl+D · Alt+kéo", "Nhân đôi"],
  ["Delete", "Xóa"],
  ["Mũi tên · Shift+mũi tên", "Dịch 1 · dịch 10"],
  ["Ctrl+] · Ctrl+[", "Lên · xuống một lớp (thêm Alt: trên cùng · dưới cùng)"],
  ["Chuột phải", "Mở menu thao tác"],
  ["Ctrl+Z · Ctrl+Shift+Z", "Hoàn tác · làm lại"],
];

/** Measures a box; 0 until laid out (and always in jsdom). */
function useBoxSize(ref: RefObject<HTMLElement | null>): { w: number; h: number } {
  const [size, setSize] = useState({ w: 0, h: 0 });
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return undefined;
    const read = () => setSize((cur) => (cur.w === el.clientWidth && cur.h === el.clientHeight ? cur : { w: el.clientWidth, h: el.clientHeight }));
    read();
    if (typeof ResizeObserver === "undefined") return undefined;
    const observer = new ResizeObserver(read);
    observer.observe(el);
    return () => observer.disconnect();
  }, [ref]);
  return size;
}

/** Read-only drawing for the ready preview, the presenter and any slide not being edited. Widgets and videos are live. */
export function CanvasSlideView({ slide, occurrenceId, referencePhotoId }: { slide: CanvasSlide; occurrenceId: string; referencePhotoId?: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const size = useBoxSize(ref);
  const fit = size.h > 0 ? Math.min(size.w, (size.h * STAGE_W) / STAGE_H) : size.w;
  const width = Math.max(160, Math.floor(fit || 640));
  const renderWidget: CanvasStageProps["renderWidget"] = (el, box) => <WidgetBody el={el} box={box} interactive referencePhotoId={referencePhotoId} />;
  return (
    <div ref={ref} className="cvs-view" role="group" aria-label="Slide tự do">
      <CanvasStage canvas={canvasOf(slide) ?? EMPTY} occurrenceId={occurrenceId} width={width} renderWidget={renderWidget} />
    </div>
  );
}

/** Swaps the picture of an image: same id, width and centre; the height follows the new picture; exactly one source. */
export function replacedImage(selected: CanvasImage, picked: CanvasImage): CanvasImage {
  const { asset_ref: _oldRef, photo_id: _oldPhoto, ...rest } = selected;
  const ratio = picked.w > 0 && picked.h > 0 ? picked.w / picked.h : selected.w / selected.h;
  const h = Math.max(8, Math.round(selected.w / ratio));
  const source = picked.asset_ref ? { asset_ref: picked.asset_ref } : { photo_id: picked.photo_id };
  return { ...rest, ...source, alt_text: picked.alt_text, h, y: Math.round(selected.y + (selected.h - h) / 2) };
}

export interface CanvasSlideEditorProps {
  slide: CanvasSlide;
  occurrenceId: string;
  referencePhotoId?: string;
  /** While the page saves, the editor is inert. */
  disabled?: boolean;
  /** One edit. A merge key (already scoped to this slide) folds a run of edits into one undo step. */
  onChange: (patch: CanvasSlidePatch, mergeKey?: string) => void;
  /**
   * "Áp dụng màu này cho mọi slide": the page sets this background on every FREE slide as ONE history step (block
   * slides untouched) and returns how many slides changed.
   */
  onBackgroundAll?: (color: string) => number;
  /** The rail's "Bài có sẵn": the page opens its lesson-deck dialog. */
  onOpenDecks?: () => void;
  /**
   * "inline" (default): a card in the page, the slide fitted to the width. "fill": the editor fills its box (the
   * full-screen editor) and "fit" uses the width and the height of the workspace.
   */
  layout?: "inline" | "fill";
}

/**
 * One free slide, laid out like a minimal Canva: a narrow tool rail on the left, ONE contextual bar on top, the slide
 * centred on a grey workspace (zoomable), a floating mini bar near the selection, and slide name, shortcuts and zoom
 * along the bottom. Every edit goes through the page history.
 */
export function CanvasSlideEditor({ slide, occurrenceId, referencePhotoId, disabled, onChange, onBackgroundAll, onOpenDecks, layout = "inline" }: CanvasSlideEditorProps) {
  const fill = layout === "fill";
  const canvas = canvasOf(slide) ?? EMPTY;
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [, setLockVersion] = useState(0);
  const [showKeys, setShowKeys] = useState(false);
  /** Zoom (percent, or null for "fit") and pan (the slide's top-left in the workspace, or null for centred). */
  const viewKey = `${occurrenceId}:${layout}`;
  const [view, setView] = useState<ZoomView>(() => recallView(viewKey) ?? { zoom: null, pan: null });
  const zoom = view.zoom;
  const [hand, setHand] = useState(false);
  const [space, setSpace] = useState(false);
  const [panning, setPanning] = useState(false);
  const [zoomMenu, setZoomMenu] = useState(false);
  /** A pointer is down on the slide (dragging, resizing): the mini bar steps aside. */
  const [pointing, setPointing] = useState(false);
  const keysRef = useRef<HTMLDivElement>(null);
  const keysBtnRef = useRef<HTMLButtonElement>(null);
  // The shortcut list takes focus when it opens; Escape or any pointerdown outside it closes it.
  useEffect(() => {
    if (!showKeys) return undefined;
    keysRef.current?.focus({ preventScroll: true });
    const outside = (event: Event) => {
      const t = event.target as Node;
      if (!keysRef.current?.contains(t) && !keysBtnRef.current?.contains(t)) setShowKeys(false);
    };
    document.addEventListener("pointerdown", outside, true);
    return () => document.removeEventListener("pointerdown", outside, true);
  }, [showKeys]);
  const closeKeys = () => { setShowKeys(false); keysBtnRef.current?.focus({ preventScroll: true }); };
  const [editingId, setEditingId] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const mainRef = useRef<HTMLDivElement>(null);
  const workRef = useRef<HTMLDivElement>(null);
  const stageRef = useRef<HTMLDivElement>(null);
  const zoomBtnRef = useRef<HTMLButtonElement>(null);
  const zoomMenuRef = useRef<HTMLDivElement>(null);
  const size = useBoxSize(mainRef);
  /** The workspace: the viewport the slide is zoomed and panned in. */
  const vp = useBoxSize(workRef);
  // Fit: the whole slide with 24px of workspace around it (the width only, in the page card). Recomputed on resize.
  const fitPct = fill && vp.w > 0 && vp.h > 0 ? fitZoom(vp.w, vp.h, WORK_PAD) : size.w ? fitZoom(size.w, Infinity, WORK_PAD) : (720 / STAGE_W) * 100;
  const fitWidth = Math.max(240, Math.floor((STAGE_W * fitPct) / 100 + 1e-6));

  /** Width, scale and clamped pan of a view, for the current workspace. */
  const resolve = (v: ZoomView, box: Size, fitW: number) => {
    const w = v.zoom === null ? fitW : widthAt(v.zoom);
    const content = { w, h: (w * STAGE_H) / STAGE_W };
    return { w, h: content.h, pct: (w / STAGE_W) * 100, pan: clampPan(v.pan ?? centredPan(box, content), box, content) };
  };
  const placed = resolve(view, vp, fitWidth);
  const width = placed.w;
  const height = placed.h;
  const pan = placed.pan;
  const scale = width / STAGE_W;
  const pct = Math.round(scale * 100);
  const density = barDensity(size.w);
  const area = stageWindow(vp, pan, { w: width, h: height });

  // Handlers read the latest view from a ref: several wheel events can arrive before React renders again.
  const viewRef = useRef(view);
  const live = useRef({ vp, fitWidth, fill });
  live.current = { vp, fitWidth, fill };
  const commitView = (next: ZoomView) => { viewRef.current = next; setView(next); };
  const current = () => resolve(viewRef.current, live.current.vp, live.current.fitWidth);
  /** To a percent (null: fit), keeping the slide point under `anchor` (workspace px; default its centre) in place. */
  const zoomTo = (next: number | null, anchor?: Point) => {
    if (next === null) { commitView({ zoom: null, pan: null }); return; }
    const box = live.current.vp;
    const cur = current();
    const target = drawable(next);
    const w = widthAt(target);
    const content = { w, h: (w * STAGE_H) / STAGE_W };
    if (anchor) { commitView({ zoom: target, pan: clampPan(zoomAt(cur.pct, target, anchor, cur.pan), box, content) }); return; }
    // No cursor (buttons, menu, keys): the slide point nearest the workspace centre ends up at the centre.
    const centre = { x: box.w / 2, y: box.h / 2 };
    const s = cur.pct / 100;
    const point = {
      x: Math.min(STAGE_W, Math.max(0, (centre.x - cur.pan.x) / s)),
      y: Math.min(STAGE_H, Math.max(0, (centre.y - cur.pan.y) / s)),
    };
    const t = target / 100;
    commitView({ zoom: target, pan: clampPan({ x: centre.x - point.x * t, y: centre.y - point.y * t }, box, content) });
  };
  /** Moves the slide by screen px; false when the clamp left it where it was. */
  const panBy = (dx: number, dy: number) => {
    const cur = current();
    const next = clampPan({ x: cur.pan.x + dx, y: cur.pan.y + dy }, live.current.vp, { w: cur.w, h: cur.h });
    if (samePan(next, cur.pan)) return false;
    commitView({ zoom: viewRef.current.zoom, pan: next });
    return true;
  };
  const handlers = useRef({ zoomTo, panBy, current });
  handlers.current = { zoomTo, panBy, current };

  // The next slide (a new editor) opens at the same zoom and pan; at fit it is centred again.
  useEffect(() => { rememberView(viewKey, view); }, [viewKey, view]);
  // At fit a resize re-centres the slide.
  useEffect(() => {
    if (viewRef.current.zoom === null && viewRef.current.pan !== null) commitView({ zoom: null, pan: null });
  }, [vp.w, vp.h]);

  // The wheel zooms or pans the slide, not the page: React's wheel listener is passive, so this one is added by hand.
  useEffect(() => {
    const el = workRef.current;
    if (!el) return undefined;
    const wheel = (event: WheelEvent) => {
      const unit = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? Math.max(1, el.clientHeight) : 1;
      if (event.ctrlKey || event.metaKey) {
        // Ctrl+wheel, and a trackpad pinch (sent as Ctrl+wheel), zoom toward the cursor.
        event.preventDefault();
        if (event.deltaY === 0) return;
        const rect = el.getBoundingClientRect();
        const h = handlers.current;
        h.zoomTo(wheelZoom(h.current().pct, event.deltaY * unit), { x: event.clientX - rect.left, y: event.clientY - rect.top });
        return;
      }
      // At fit the whole slide is in view: the page card lets the page scroll; full screen has nothing to scroll.
      if (viewRef.current.zoom === null) {
        if (live.current.fill) event.preventDefault();
        return;
      }
      let dx = event.deltaX * unit;
      let dy = event.deltaY * unit;
      if (event.shiftKey && dx === 0) { dx = dy; dy = 0; }
      const moved = handlers.current.panBy(-dx, -dy);
      // In the page card, a wheel the slide cannot use any more scrolls the page.
      if (moved || live.current.fill) event.preventDefault();
    };
    el.addEventListener("wheel", wheel, { passive: false });
    return () => el.removeEventListener("wheel", wheel);
  }, []);

  /** Drag to pan (hand tool, Space held, middle button): the slide follows the pointer; nothing is edited. */
  const startPan = (event: ReactPointerEvent) => {
    event.preventDefault();
    event.stopPropagation();
    const start = { x: event.clientX, y: event.clientY };
    const from = current().pan;
    setPanning(true);
    const move = (ev: PointerEvent) => {
      const cur = current();
      const next = clampPan({ x: from.x + ev.clientX - start.x, y: from.y + ev.clientY - start.y }, live.current.vp, { w: cur.w, h: cur.h });
      if (!samePan(next, cur.pan)) commitView({ zoom: viewRef.current.zoom, pan: next });
    };
    const up = (ev: PointerEvent) => {
      move(ev);
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
      window.removeEventListener("pointercancel", up);
      setPanning(false);
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
    window.addEventListener("pointercancel", up);
  };
  // Space pans while it is held: released on keyup anywhere, or when the window loses focus.
  useEffect(() => {
    if (!space) return undefined;
    const release = (event?: Event) => { if (!event || !(event instanceof globalThis.KeyboardEvent) || event.key === " ") setSpace(false); };
    const onBlur = () => release();
    window.addEventListener("keyup", release);
    window.addEventListener("blur", onBlur);
    return () => { window.removeEventListener("keyup", release); window.removeEventListener("blur", onBlur); };
  }, [space]);
  // The percentage menu closes on a pointerdown outside it.
  useEffect(() => {
    if (!zoomMenu) return undefined;
    const items = Array.from(zoomMenuRef.current?.querySelectorAll<HTMLButtonElement>("button") ?? []);
    (items.find((b) => b.getAttribute("aria-checked") === "true") ?? items[0])?.focus({ preventScroll: true });
    const outside = (event: Event) => {
      const t = event.target as Node;
      if (!zoomMenuRef.current?.contains(t) && !zoomBtnRef.current?.contains(t)) setZoomMenu(false);
    };
    document.addEventListener("pointerdown", outside, true);
    return () => document.removeEventListener("pointerdown", outside, true);
  }, [zoomMenu]);
  const closeZoomMenu = () => { setZoomMenu(false); zoomBtnRef.current?.focus({ preventScroll: true }); };
  useEffect(() => {
    if (!pointing) return undefined;
    const up = () => setPointing(false);
    window.addEventListener("pointerup", up);
    window.addEventListener("pointercancel", up);
    return () => { window.removeEventListener("pointerup", up); window.removeEventListener("pointercancel", up); };
  }, [pointing]);

  const full = canvas.elements.length >= MAX_ELEMENTS;
  // Ids of elements that vanished (undo, delete) drop out of the selection.
  const selection = pruneSelection(selectedIds, canvas.elements);
  useEffect(() => { if (selection !== selectedIds) setSelectedIds(selection); }, [selection, selectedIds]);
  const selected = selection.length === 1 ? canvas.elements.find((el) => el.id === selection[0]) ?? null : null;
  const locked = lockedIds(slide.slide_id);
  const lock = (ids: string[], on: boolean) => { setLocked(slide.slide_id, ids, on); setLockVersion((v) => v + 1); };
  const setSelectedId = (id: string | null) => setSelectedIds(id === null ? [] : [id]);
  const editing = (canvas.elements.find((el) => el.id === editingId && el.type === "TEXT") ?? null) as CanvasText | null;

  // After the overlay closes (Escape), keyboard shortcuts go back to the canvas unless focus already moved elsewhere.
  useEffect(() => {
    if (editingId !== null) return;
    const active = document.activeElement;
    if (!active || active === document.body) stageRef.current?.querySelector<HTMLElement>(".cvs")?.focus({ preventScroll: true });
  }, [editingId]);

  const setCanvas = (next: CanvasBlock, mergeKey?: string) => {
    if (disabled) return;
    const blocks = slide.blocks?.some(isCanvasBlock) ? slide.blocks.map((block) => (isCanvasBlock(block) ? next : block)) : [next];
    setNotice(null);
    onChange({ blocks }, mergeKey ? `${slide.slide_id}:${mergeKey}` : undefined);
  };

  // While a text is typed in the overlay, the Konva copy is blank so the two never show at once.
  const shown: CanvasBlock = editing
    ? { ...canvas, elements: canvas.elements.map((el) => (el.id === editing.id ? { ...el, text: "" } : el)) }
    : canvas;
  /** Edits from the canvas carry the shown copy; put the real text back before it reaches history. */
  const fromEditor = (next: CanvasBlock, mergeKey?: string) => {
    const real = editing
      ? { ...next, elements: next.elements.map((el) => (el.id === editing.id && el.type === "TEXT" ? { ...el, text: editing.text } : el)) }
      : next;
    setCanvas(real, mergeKey);
  };

  const add = (element: CanvasElement) => {
    const next = addElement(canvas, element); // throws CANVAS_FULL; ToolRail shows the message
    setEditingId(null);
    setCanvas(next);
    setSelectedId(element.id);
  };

  const commands = canvasCommands({
    canvas, selectedIds: selection, locked, change: setCanvas, select: setSelectedIds, notice: setNotice, canPaste: canPasteInto(slide), lock, slideKey: slide.slide_id,
  });
  const remove = () => { setEditingId(null); commands.remove(); };

  /* ---------- Background (this slide, or every free slide) ---------- */

  const pickBackground = (color: string, mergeKey?: string) => {
    if (disabled || color === canvas.background) return;
    setCanvas({ ...canvas, background: color }, mergeKey);
  };
  /** One explicit action (never a mode): this slide's colour on every free slide, announced in the notice area. */
  const applyBackgroundToAll = () => {
    if (disabled || !onBackgroundAll) return;
    const changed = onBackgroundAll(canvas.background);
    setNotice(changed > 0 ? `Đã áp dụng cho ${changed} slide. Hoàn tác để quay lại.` : "Mọi slide tự do đã có màu nền này.");
  };

  const replaceImage = (picked: CanvasImage): boolean => {
    if (disabled || !selected || selected.type !== "IMAGE") return false;
    setCanvas(updateElement({ ...canvas, elements: canvas.elements.map((el) => (el.id === selected.id ? replacedImage(selected, picked) : el)) }, selected.id, {}));
    return true;
  };

  /* ---------- Zoom ---------- */

  const zoomIn = () => zoomTo(nextZoomIn(current().pct));
  const zoomOut = () => zoomTo(nextZoomOut(current().pct));
  const onShellKeys = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.altKey || isField(event.target)) return;
    const digit = (n: string) => event.key === n || event.code === `Digit${n}`;
    if (event.ctrlKey || event.metaKey) {
      if (event.key === "=" || event.key === "+") { event.preventDefault(); zoomIn(); }
      else if (event.key === "-") { event.preventDefault(); zoomOut(); }
      else if (digit("0") && !event.shiftKey) { event.preventDefault(); zoomTo(null); }
      else if (digit("1") && !event.shiftKey) { event.preventDefault(); zoomTo(100); }
      return;
    }
    if (event.shiftKey && event.code === "Digit1") { event.preventDefault(); zoomTo(null); }
    else if (!event.shiftKey && (event.key === "h" || event.key === "H")) { event.preventDefault(); setHand((on) => !on); }
    else if (event.key === " " && !isButton(event.target)) { event.preventDefault(); if (!event.repeat) setSpace(true); }
  };

  /* ---------- Floating mini bar ---------- */

  const bounds = selection.length ? selectionBounds(canvas.elements, selection) : null;
  let mini: { left: number; top: number } | null = null;
  if (bounds && !disabled && !editing && !pointing) {
    // The bar may sit anywhere in the visible workspace (slide-box px), not only on the slide: at 10% the slide is
    // smaller than the bar, at 400% most of it is out of view. Without a measured workspace: the slide box.
    const room = vp.w > 0 && vp.h > 0
      ? { left: -pan.x, top: -pan.y, right: vp.w - pan.x, bottom: vp.h - pan.y }
      : { left: 0, top: 0, right: width, bottom: height };
    let top = bounds.y * scale - ROTATE_HANDLE - MINI_H - MINI_GAP;
    if (top < room.top) top = (bounds.y + bounds.h) * scale + MINI_GAP;
    if (top + MINI_H > room.bottom) top = Math.max(room.top, bounds.y * scale + MINI_GAP);
    const centre = (bounds.x + bounds.w / 2) * scale;
    mini = { left: Math.min(Math.max(centre, room.left + MINI_W / 2), Math.max(room.left + MINI_W / 2, room.right - MINI_W / 2)), top };
  }

  const renderWidget: CanvasStageProps["renderWidget"] = (el, box) => <WidgetBody el={el} box={box} interactive={false} referencePhotoId={referencePhotoId} />;
  const message = notice ?? (full ? CANVAS_FULL_NOTICE : "");

  return (
    <div className={`cvs-shell${fill ? " cvs-shell--fill" : ""}`} aria-busy={disabled || undefined} data-disabled={disabled || undefined} onKeyDown={onShellKeys}>
      <ToolRail onAdd={add} occurrenceId={occurrenceId} full={full} onDecks={onOpenDecks} />
      <div ref={mainRef} className="cvs-main">
        <div className="cvs-ctx" data-kind={selection.length > 1 ? "multi" : selected ? selected.type.toLowerCase() : "none"}>
          {selected ? (
            <SelectionBar
              key={selected.id}
              element={selected}
              // Continuous edits (the colour picker) merge per field, so a fill drag and a stroke drag stay two steps.
              onPatch={(patch, mergeKey) => setCanvas(updateElement(canvas, selected.id, patch), mergeKey ? `${mergeKey}:${Object.keys(patch).sort().join(",")}` : undefined)}
              onReorder={(to) => setCanvas(reorder(canvas, selected.id, to))}
              onAlign={commands.align}
              locked={locked.has(selected.id)}
              occurrenceId={occurrenceId}
              onReplaceImage={replaceImage}
              density={density}
            />
          ) : selection.length > 1 ? (
            <MultiSelectionBar count={selection.length} onAlign={commands.align} onDistribute={commands.distribute} onArrange={commands.arrange} density={density} />
          ) : (
            <BackgroundBar color={canvas.background} onApplyAll={onBackgroundAll ? applyBackgroundToAll : undefined} onPick={pickBackground} density={density} />
          )}
        </div>
        <div className="cvs-workwrap">
          <div
            ref={workRef}
            className="cvs-work"
            style={fill ? undefined : { height: (fitWidth * STAGE_H) / STAGE_W + 2 * WORK_PAD }}
            // A middle-button drag pans; the stage never sees it.
            onPointerDownCapture={(event) => { if (event.button === 1) startPan(event); }}
            onMouseDownCapture={(event) => { if (event.button === 1) { event.preventDefault(); event.stopPropagation(); } }}
          >
            <div ref={stageRef} className="cvs-stagebox" style={{ width, height, transform: `translate(${pan.x}px, ${pan.y}px)` }}>
              <div onPointerDownCapture={() => { setPointing(true); if (editingId !== null) setEditingId(null); }}>
                <CanvasEditor
                  canvas={shown}
                  occurrenceId={occurrenceId}
                  width={width}
                  onChange={fromEditor}
                  selectedIds={selection}
                  onSelect={(ids) => { setSelectedIds(ids); if (ids.length !== 1 || ids[0] !== editingId) setEditingId(null); }}
                  renderWidget={renderWidget}
                  onEditText={(id) => { setSelectedId(id); setEditingId(id); }}
                  onNotice={setNotice}
                  disabled={disabled}
                  locked={locked}
                  onLock={lock}
                  canPaste={canPasteInto(slide)}
                  slideKey={slide.slide_id}
                  area={area}
                />
              </div>
              {editing && (
                <TextOverlay
                  key={editing.id}
                  element={editing}
                  scale={scale}
                  stageOrigin={{ left: 0, top: 0 }}
                  onChange={(text) => setCanvas(updateElement(canvas, editing.id, { text }), `text:${editing.id}`)}
                  // Same merge key as the typing: one undo takes back the text and the growth together.
                  // At the size cap the clamped height stops changing: stop there, or the overlay would ask forever.
                  onGrow={(h) => {
                    const next = updateElement(canvas, editing.id, { h });
                    if (next.elements.find((el) => el.id === editing.id)?.h !== editing.h) setCanvas(next, `text:${editing.id}`);
                  }}
                  onDone={() => setEditingId(null)}
                />
              )}
              {mini && (
                <MiniBar
                  locked={commands.allLocked}
                  onDuplicate={commands.duplicate}
                  onToggleLock={commands.toggleLock}
                  onDelete={remove}
                  style={{ left: mini.left, top: mini.top }}
                />
              )}
            </div>
            {/* Hand tool or Space held: the workspace is grabbed, nothing on the slide can be picked or moved. */}
            {(hand || space) && (
              <div className={`cvs-panlayer${panning ? " is-grabbing" : ""}`} aria-hidden="true" onPointerDown={startPan} />
            )}
          </div>
        </div>
        <div className="cvs-foot">
          <label className="cvs-shell__title">
            <span>Tên slide</span>
            <input type="text" maxLength={200} value={slide.title} placeholder="Đặt tên để dễ tìm trong danh sách" disabled={disabled} onChange={(event) => onChange({ title: event.target.value }, `${slide.slide_id}:title`)} />
          </label>
          {/* Below the slide, never over it: a message must not hide content or catch clicks. */}
          <p className="cvs-notice" role="status" aria-label="Thông báo trang tự do">{message}</p>
          <div className="cvs-hintrow">
            <button ref={keysBtnRef} type="button" className="cvs-keys-btn" aria-label="Phím tắt" title="Phím tắt" onKeyDown={(event) => { if (event.key === "Escape" && showKeys) { event.stopPropagation(); closeKeys(); } }} aria-expanded={showKeys} aria-controls={`cvs-keys-${slide.slide_id}`} onClick={() => setShowKeys((v) => !v)}>
              <Icon name="keyboard" size={18} /><span aria-hidden="true">Phím tắt</span>
            </button>
            {showKeys && (
              <div
                id={`cvs-keys-${slide.slide_id}`}
                ref={keysRef}
                tabIndex={-1}
                className="cvs-keys"
                role="dialog"
                aria-label="Phím tắt"
                onKeyDown={(event) => { if (event.key === "Escape") { event.stopPropagation(); closeKeys(); } }}
              >
                <p className="cvs-hint">Bấm đúp vào chữ để sửa. Kéo để di chuyển, kéo góc để đổi cỡ. Ctrl+cuộn chuột (hoặc chụm hai ngón) để thu phóng, cuộn để di chuyển trang; giữ Space hoặc bấm H rồi kéo để kéo trang. Ctrl+0 vừa khung, Ctrl+1 100%.</p>
                <table>
                  <tbody>
                    {SHORTCUTS.map(([keys, what]) => <tr key={keys}><th scope="row"><kbd>{keys}</kbd></th><td>{what}</td></tr>)}
                  </tbody>
                </table>
              </div>
            )}
          </div>
          <div className="cvs-zoom" role="group" aria-label="Thu phóng">
            <button type="button" className={`cvs-zoom__btn${hand ? " is-on" : ""}`} aria-label="Công cụ bàn tay (H)" title="Kéo trang (H, hoặc giữ Space)" aria-pressed={hand} onClick={() => setHand((on) => !on)}>{HAND}</button>
            <button type="button" className="cvs-zoom__btn" aria-label="Thu nhỏ" title="Thu nhỏ (Ctrl+-)" disabled={scale * 100 <= ZOOM_MIN + 0.01} onClick={zoomOut}><Icon name="minus" size={18} /></button>
            <div className="cvs-zoom__pick">
              <button
                ref={zoomBtnRef}
                type="button"
                className="cvs-zoom__pct"
                aria-label="Mức thu phóng"
                title="Chọn mức thu phóng"
                aria-haspopup="menu"
                aria-expanded={zoomMenu}
                onClick={() => setZoomMenu((open) => !open)}
              >
                {pct}%<Icon name="chevron" size={14} />
              </button>
              {zoomMenu && (
                <div
                  ref={zoomMenuRef}
                  role="menu"
                  aria-label="Chọn mức thu phóng"
                  className="cvs-zoom__menu"
                  onKeyDown={(event) => {
                    if (event.key === "Escape") { event.preventDefault(); event.stopPropagation(); closeZoomMenu(); return; }
                    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
                      event.preventDefault();
                      event.stopPropagation();
                      const items = Array.from(zoomMenuRef.current?.querySelectorAll<HTMLButtonElement>("button") ?? []);
                      const at = items.indexOf(document.activeElement as HTMLButtonElement);
                      items[(at + (event.key === "ArrowDown" ? 1 : items.length - 1)) % items.length]?.focus();
                    }
                  }}
                >
                  {ZOOM_PRESETS.map((p) => (
                    <button key={p} type="button" role="menuitemradio" aria-checked={zoom !== null && Math.abs(zoom - p) < 0.01} onClick={() => { zoomTo(p); closeZoomMenu(); }}>{p}%</button>
                  ))}
                  <button type="button" role="menuitemradio" aria-checked={zoom === null} onClick={() => { zoomTo(null); closeZoomMenu(); }}>Vừa khung</button>
                </div>
              )}
            </div>
            <button type="button" className="cvs-zoom__btn" aria-label="Phóng to" title="Phóng to (Ctrl+=)" disabled={scale * 100 >= ZOOM_MAX - 0.01} onClick={zoomIn}><Icon name="plus" size={18} /></button>
            <button type="button" className={`cvs-zoom__fit${zoom === null ? " is-on" : ""}`} aria-label="Vừa khung" title="Vừa khung (Ctrl+0, Shift+1)" aria-pressed={zoom === null} onClick={() => zoomTo(null)}><Icon name="fit" size={18} /><span aria-hidden="true">Vừa khung</span></button>
          </div>
        </div>
      </div>
    </div>
  );
}
