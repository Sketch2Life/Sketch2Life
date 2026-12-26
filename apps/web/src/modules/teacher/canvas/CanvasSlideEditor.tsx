import "./editor-chrome.css";
import { useAutoDismiss } from "./useAutoDismiss";
import { useEffect, useLayoutEffect, useRef, useState, type KeyboardEvent, type PointerEvent as ReactPointerEvent, type RefObject } from "react";
import { lineCount } from "./canvasDecks";
import { fontSpecs, fontsOf } from "./canvasFonts";
import { BarRoom, LessonColours } from "./bars/barParts";
import { BRUSH_TARGET, brushKind, elementAt, type BrushKind } from "./styleBrush";
import { placeMini } from "./miniPlace";
import { CropOverlay } from "./CropOverlay";
import { applyCrop, startCrop, uncrop, type CropState } from "./cropGeometry";
import { useCanvasImage } from "./useCanvasImage";
import { fitNewText, fitTexts } from "./textFit";
import { fontsLoaded, whenFontsLoaded } from "./useFontsReady";
import { DropOverlay } from "./DropOverlay";
import { ContextBar } from "./ContextBar";
import { StatusPortal } from "./EditorShell";
import { PositionPanel } from "./PositionPanel";
import type { OverflowAction } from "./OverflowMenu";
import { itemActionList } from "./itemActions";
import { Pop } from "./bars/barParts";
import { UploadProgress } from "./UploadProgress";
import { useImageIntake, type ImageIntake } from "./useImageIntake";
import type { SlideBlock } from "../../../shared/slides/slideBlocks";
import { CanvasEditor } from "./CanvasEditor";
import { CanvasStage, type CanvasStageProps } from "./CanvasStage";
import { canvasCommands } from "./canvasCommands";
import { ELEMENT_CLIPBOARD_TYPE, hasClipboard, lockedIds, setLocked, elementStyleOf } from "./canvasEditorMemory";
import { Icon } from "./canvasIcons";
import { addElement, canPasteInto, clampBox, newShape, newText, overlayNotice, pruneSelection, selectionBounds, updateElement, type ArrangeMove } from "./canvasModel";
import { CANVAS_FULL_NOTICE, TEXT_LIMIT_NOTICE, MAX_ELEMENTS, STAGE_H, STAGE_W, canvasOf, isCanvasBlock, type CanvasBlock, type CanvasElement, type CanvasFontFamily, type CanvasImage, type CanvasVideo, type CanvasText, coloursOf, normalizeCanvas } from "./canvasTypes";
import { BackgroundBar, MiniBar, MultiSelectionBar, SelectionBar } from "./SelectionBar";
import { barDensity } from "./useBarDensity";
import { TextOverlay } from "./TextOverlay";
import {
  ZOOM_MAX, ZOOM_MIN, ZOOM_PRESETS, centredPan, clampPan, clampZoom, fitZoom, recallView, rememberView, stageWindow, wheelZoom, zoomAt,
  zoomIn as nextZoomIn, zoomOut as nextZoomOut, type Point, type Size, type ZoomView,
} from "./canvasZoom";
import type { LibraryItem, StagePoint } from "./panel/panelItems";
import type { DrawingBox } from "./useGuideDrawing";
import { libraryBounds, placeOnDrop, pointerToStage, sizeDropElements } from "./dropMath";
import { isImageSlotLabel } from "./canvasTemplates";
import { useStageDropTarget, type DropHint } from "./useStageDropTarget";
import { matchesPanelSearch } from "./panel/usePanelSearch";
import { SHORTCUTS, shortcutId, shortcutKeys } from "./shortcutMap";
import { Tooltip } from "./Tooltip";
import { EmptyState } from "./EmptyState";
import { isTyping } from "./useCanvasKeys";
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
const widthAt = (pct: number) => Math.round((STAGE_W * pct) / 100);
const samePan = (a: Point, b: Point) => Math.abs(a.x - b.x) < 0.01 && Math.abs(a.y - b.y) < 0.01;
const isButton = (el: EventTarget | null) => el instanceof HTMLElement && /^(BUTTON|A|SUMMARY)$/.test(el.tagName);
const HAND = (
  <svg width={18} height={18} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.75} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">
    <path d="M18 11V6a2 2 0 0 0-4 0M14 10V4a2 2 0 0 0-4 0v2M10 10.5V6a2 2 0 0 0-4 0v8" />
    <path d="M18 8a2 2 0 1 1 4 0v6a8 8 0 0 1-8 8h-2c-2.8 0-4.5-.86-6-2.34l-3.6-3.6a2 2 0 0 1 2.83-2.82L7 15" />
  </svg>
);

const MAX_PASTE_TEXT = 600;
/** The first-open hint on an empty slide is shown until dismissed once per browser session. */
const EMPTY_HINT_KEY = "s2l.editor-empty-hint";
const SHAPE_KEYS = { rectangle: "RECT", ellipse: "ELLIPSE", line: "LINE" } as const;

function pastedText(value: string): CanvasText {
  const text = value.replace(/\r\n?/g, "\n").slice(0, MAX_PASTE_TEXT).replace(/[\uD800-\uDBFF]$/, "");
  const length = text.length;
  const fontSize = length <= 40 ? 44 : length <= 140 ? 34 : 24;
  const w = 800;
  const h = Math.max(48, Math.min(STAGE_H - 48, Math.ceil(lineCount(text, fontSize, w) * fontSize * 1.3)));
  return { ...newText(), x: (STAGE_W - w) / 2, y: (STAGE_H - h) / 2, text, w, h, font_size: fontSize };
}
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
  const renderWidget: CanvasStageProps["renderWidget"] = (el, box) => <WidgetBody el={el} box={box} interactive occurrenceId={occurrenceId} referencePhotoId={referencePhotoId} />;
  return (
    <div ref={ref} className="ed-canvas-view" role="group" aria-label="Slide tự do">
      <CanvasStage canvas={canvasOf(slide) ?? EMPTY} occurrenceId={occurrenceId} width={width} renderWidget={renderWidget} />
    </div>
  );
}

/** Swaps the picture of an image: same id, width and centre; the height follows the new picture; exactly one source. */
export function replacedImage(selected: CanvasImage, picked: CanvasImage): CanvasImage {
  // The crop belonged to the old picture.
  const { asset_ref: _oldRef, photo_id: _oldPhoto, crop: _oldCrop, ...rest } = selected;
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
  panelAddRef?: RefObject<((item: LibraryItem) => boolean) | null>;
  /** Where a dropped drawing is about to appear, while it loads. */
  pendingDrawing?: DrawingBox;
  /** How many elements are selected: the slide strip must not delete a slide while there are any. */
  onSelectionCount?: (count: number) => void;
  onOpenUploads?: () => void;
  showTitle?: boolean;
  onIntakeChange?: (intake: ImageIntake | undefined) => void;
  /** Page-owned image import, so a batch can finish on its original slide after the editor switches slides. */
  beginImageImport?: () => (() => void) | null;
  onImportImages?: (images: (CanvasImage | CanvasVideo)[]) => number;
  /**
   * "inline" (default): a card in the page, the slide fitted to the width. "fill": the editor fills its box (the
   * full-screen editor) and "fit" uses the width and the height of the workspace.
   */
  layout?: "inline" | "fill";
  /** Fonts used anywhere in the lesson; without it, those of this slide. */
  usedFonts?: readonly CanvasFontFamily[];
  /** Colours used anywhere in the lesson; without it, those of this slide. */
  usedColours?: readonly string[];
}

/**
 * One free slide, laid out like a minimal Canva: the add panel on the left, ONE contextual bar on top, the slide
 * centred on a grey workspace (zoomable), a floating mini bar near the selection, and slide name, shortcuts and zoom
 * along the bottom. Every edit goes through the page history.
 */
export function CanvasSlideEditor({ slide, occurrenceId, referencePhotoId, disabled, onChange, onBackgroundAll, panelAddRef, onOpenUploads, onIntakeChange, showTitle = true, beginImageImport, onImportImages, layout = "inline", usedFonts, usedColours, pendingDrawing, onSelectionCount }: CanvasSlideEditorProps) {
  const fill = layout === "fill";
  const canvas = canvasOf(slide) ?? EMPTY;
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  /** The page itself was clicked: its bar (background colour) shows. With nothing picked there is no bar. */
  const [pageSelected, setPageSelected] = useState(false);
  useEffect(() => { setPageSelected(false); }, [slide.slide_id]);
  const [, setLockVersion] = useState(0);
  const [showKeys, setShowKeys] = useState(false);
  const [hintGone, setHintGone] = useState(() => { try { return sessionStorage.getItem(EMPTY_HINT_KEY) === "1"; } catch { return false; } });
  const dismissHint = () => { setHintGone(true); try { sessionStorage.setItem(EMPTY_HINT_KEY, "1"); } catch { /* Private storage may be disabled. */ } };
  const [keySearch, setKeySearch] = useState("");
  const shellRef = useRef<HTMLDivElement>(null);
  const [fileDrag, setFileDrag] = useState(false);
  const mounted = useRef(false);
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);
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
    keysRef.current?.querySelector("input")?.focus({ preventScroll: true });
    const outside = (event: Event) => {
      const t = event.target as Node;
      if (!keysRef.current?.contains(t) && !keysBtnRef.current?.contains(t)) setShowKeys(false);
    };
    document.addEventListener("pointerdown", outside, true);
    return () => document.removeEventListener("pointerdown", outside, true);
  }, [showKeys]);
  const closeKeys = () => { setShowKeys(false); keysBtnRef.current?.focus({ preventScroll: true }); };
  const [editingId, setEditingId] = useState<string | null>(null);
  /** The text box added a moment ago, with its placeholder: it opens selected, and opening it writes nothing. */
  const freshText = useRef<{ id: string; text: string } | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  // Short messages go away on their own; "the slide is full" stays, it is a state.
  const noticeHold = useAutoDismiss(notice, () => setNotice(null));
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
  const fitWidth = Math.max(1, Math.floor((STAGE_W * fitPct) / 100 + 1e-6));

  /**
   * Width, scale and clamped pan of a view, for the current workspace. `pct` is the zoom as stored (fractional, so a
   * slow pinch adds up); `shownPct` is what the whole-pixel slide width actually draws.
   */
  const resolve = (v: ZoomView, box: Size, fitW: number) => {
    const w = v.zoom === null ? fitW : widthAt(v.zoom);
    const content = { w, h: (w * STAGE_H) / STAGE_W };
    const shownPct = (w / STAGE_W) * 100;
    return { w, h: content.h, pct: v.zoom ?? shownPct, shownPct, pan: clampPan(v.pan ?? centredPan(box, content), box, content) };
  };
  const placed = resolve(view, vp, fitWidth);
  const width = placed.w;
  const height = placed.h;
  const pan = placed.pan;
  const scale = width / STAGE_W;
  const pct = Math.round(scale * 100);
  // The bars' room is this column; the panel beside it is not theirs.
  const density = barDensity(size.w);
  const area = stageWindow(vp, pan, { w: width, h: height });

  // Handlers read the latest view from a ref: several wheel events can arrive before React renders again.
  const viewRef = useRef(view);
  const live = useRef({ vp, fitWidth, fill, width });
  live.current = { vp, fitWidth, fill, width };
  const frame = useRef(0);
  useEffect(() => () => { if (frame.current) cancelAnimationFrame(frame.current); }, []);
  /**
   * A new view. `calm` (wheel, pan drags): the slide box moves at once by hand when only the pan changed, and React
   * renders at most once per frame. Otherwise (buttons, keys, the end of a drag) it renders now.
   */
  const commitView = (next: ZoomView, calm = false) => {
    viewRef.current = next;
    rememberView(viewKey, next);
    if (!calm || typeof requestAnimationFrame !== "function") {
      if (frame.current) { cancelAnimationFrame(frame.current); frame.current = 0; }
      setView(next);
      return;
    }
    const r = resolve(next, live.current.vp, live.current.fitWidth);
    if (r.w === live.current.width && stageRef.current) stageRef.current.style.transform = `translate(${r.pan.x}px, ${r.pan.y}px)`;
    if (frame.current) return;
    let ran = false;
    const id = requestAnimationFrame(() => { ran = true; frame.current = 0; setView(viewRef.current); });
    if (!ran) frame.current = id;
  };
  const current = () => resolve(viewRef.current, live.current.vp, live.current.fitWidth);
  /** To a percent (null: fit), keeping the slide point under `anchor` (workspace px; default its centre) in place. */
  const zoomTo = (next: number | null, anchor?: Point, calm = false) => {
    if (next === null) { commitView({ zoom: null, pan: null }); return; }
    const box = live.current.vp;
    const cur = current();
    // Stored unrounded: only the drawn width is a whole number of px.
    const target = clampZoom(next);
    const w = widthAt(target);
    const content = { w, h: (w * STAGE_H) / STAGE_W };
    const shown = (w / STAGE_W) * 100;
    if (anchor) { commitView({ zoom: target, pan: clampPan(zoomAt(cur.shownPct, shown, anchor, cur.pan), box, content) }, calm); return; }
    // No cursor (buttons, menu, keys): the slide point nearest the workspace centre ends up at the centre.
    const centre = { x: box.w / 2, y: box.h / 2 };
    const s = cur.shownPct / 100;
    const point = {
      x: Math.min(STAGE_W, Math.max(0, (centre.x - cur.pan.x) / s)),
      y: Math.min(STAGE_H, Math.max(0, (centre.y - cur.pan.y) / s)),
    };
    const t = shown / 100;
    commitView({ zoom: target, pan: clampPan({ x: centre.x - point.x * t, y: centre.y - point.y * t }, box, content) });
  };
  /** Moves the slide by screen px; false when the clamp left it where it was. */
  const panBy = (dx: number, dy: number) => {
    const cur = current();
    const next = clampPan({ x: cur.pan.x + dx, y: cur.pan.y + dy }, live.current.vp, { w: cur.w, h: cur.h });
    if (samePan(next, cur.pan)) return false;
    commitView({ zoom: viewRef.current.zoom, pan: next }, true);
    return true;
  };
  const handlers = useRef({ zoomTo, panBy, current });
  handlers.current = { zoomTo, panBy, current };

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
        h.zoomTo(wheelZoom(h.current().pct, event.deltaY * unit), { x: event.clientX - rect.left, y: event.clientY - rect.top }, true);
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
      if (!samePan(next, cur.pan)) commitView({ zoom: viewRef.current.zoom, pan: next }, true);
    };
    const up = (ev: PointerEvent) => {
      move(ev);
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
      window.removeEventListener("pointercancel", up);
      commitView(viewRef.current); // the drop renders at once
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
  const reportSelection = useRef(onSelectionCount);
  reportSelection.current = onSelectionCount;
  useEffect(() => { reportSelection.current?.(selection.length); }, [selection.length]);
  useEffect(() => () => reportSelection.current?.(0), []);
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
    if (!active || active === document.body) stageRef.current?.querySelector<HTMLElement>(".ed-canvas")?.focus({ preventScroll: true });
  }, [editingId]);

  const setCanvas = (next: CanvasBlock, mergeKey?: string) => {
    if (disabled) return;
    // A restyled, retyped or narrowed text grows with the change that caused it, so both are one undo step.
    const fitted = fitTexts(canvas, next);
    // The value that is already there (Enter, then leaving the field) is not an edit: no empty undo step.
    if (JSON.stringify(normalizeCanvas(fitted)) === JSON.stringify(normalizeCanvas(canvas))) return;
    const blocks = slide.blocks?.some(isCanvasBlock) ? slide.blocks.map((block) => (isCanvasBlock(block) ? fitted : block)) : [fitted];
    // The limit message is about the very write that is being made (and the growth that follows it): it stays.
    setNotice((current) => (current === TEXT_LIMIT_NOTICE ? current : null));
    onChange({ blocks }, mergeKey ? `${slide.slide_id}:${mergeKey}` : undefined);
  };

  /** A font hovered in the font menu: drawn on the slide, never written. */
  const [fontPreview, setFontPreview] = useState<{ ids: string[]; family: CanvasFontFamily } | null>(null);
  const dressed = (el: CanvasText): CanvasText => (fontPreview?.ids.includes(el.id) ? { ...el, font_family: fontPreview.family } : el);
  // While a text is typed in the overlay, the Konva copy is blank so the two never show at once.
  const shown: CanvasBlock = editing || fontPreview
    ? { ...canvas, elements: canvas.elements.map((el) => (el.type !== "TEXT" ? el : { ...dressed(el), text: el.id === editing?.id ? "" : el.text })) }
    : canvas;
  /** Edits from the canvas carry the shown copy; put the real text back before it reaches history. */
  const fromEditor = (next: CanvasBlock, mergeKey?: string) => {
    const real = editing || fontPreview
      ? { ...next, elements: next.elements.map((el) => {
        if (el.type !== "TEXT") return el;
        const own = canvas.elements.find((c) => c.id === el.id) as CanvasText | undefined;
        return { ...el, ...(el.id === editing?.id ? { text: editing.text } : null), ...(fontPreview?.ids.includes(el.id) ? { font_family: own?.font_family } : null) };
      }) }
      : next;
    setCanvas(real, mergeKey);
  };

  /** A style change from the bar: each text gets its own patch, all in one edit, once its new face can be measured. */
  const editTexts = (ids: readonly string[], change: (el: CanvasText) => Partial<CanvasText>, mergeKey?: string) => {
    const build = () => latest.current.canvas.elements.reduce(
      (next, el) => (el.type === "TEXT" && ids.includes(el.id) ? updateElement(next, el.id, change(el) as Partial<CanvasElement>) : next),
      latest.current.canvas,
    );
    const first = latest.current.canvas.elements.find((el): el is CanvasText => el.id === ids[0] && el.type === "TEXT");
    if (!first) return;
    const key = mergeKey ? `${mergeKey}:${Object.keys(change(first)).sort().join(",")}` : undefined;
    const write = () => {
      // After waiting for a font: nothing is written if this slide was left or a text is gone.
      const now = latest.current;
      if (!alive.current || now.slideId !== slide.slide_id || !ids.every((id) => now.canvas.elements.some((el) => el.id === id))) return;
      now.setCanvas(build(), key);
    };
    const specs = fontSpecs(build().elements.filter((el) => ids.includes(el.id)));
    if (fontsLoaded(specs)) write();
    else void whenFontsLoaded(specs).then(write);
  };
  const textBarProps = (texts: CanvasText[]) => ({
    elements: texts,
    apply: (change: (el: CanvasText) => Partial<CanvasText>, mergeKey?: string) => editTexts(texts.map((t) => t.id), change, mergeKey),
    usedFonts: usedFonts ?? fontsOf(canvas.elements),
    onFontPreview: (family: CanvasFontFamily | null) => setFontPreview(family ? { ids: texts.map((t) => t.id), family } : null),
    onNotice: setNotice,
  });
  /* ---------- Text style keys ---------- */

  // Ctrl+B / I / U and Ctrl+Shift+X, on the canvas and while typing in a text box. Listened on the window, first, so
  // the browser's own (bookmarks, view source…) never fire while the editor is open.
  const styleKeys = useRef((_event: globalThis.KeyboardEvent) => {});
  styleKeys.current = (event) => {
    const action = shortcutId(event);
    if (action !== "bold" && action !== "italic" && action !== "underline" && action !== "strike") return;
    event.preventDefault();
    const target = event.target as HTMLElement | null;
    // Another field (slide name, font search, notes) keeps its own text: nothing is restyled.
    const field = isTyping(target) && !target?.classList?.contains("ed-canvas-text-overlay") && !["range", "color"].includes((target as HTMLInputElement).type);
    if (field || disabled || event.repeat) return;
    const texts = canvas.elements.filter((el): el is CanvasText => el.type === "TEXT" && (editing ? el.id === editing.id : selection.includes(el.id)));
    if (!texts.length) return;
    const on = texts.every((t) => t[action]);
    editTexts(texts.map((t) => t.id), () => ({ [action]: !on }));
  };
  useEffect(() => {
    const keys = (event: globalThis.KeyboardEvent) => styleKeys.current(event);
    window.addEventListener("keydown", keys, true);
    return () => window.removeEventListener("keydown", keys, true);
  }, []);

  /* ---------- Copy-style brush ---------- */

  /** The style being carried, and the element it came from. */
  const [brush, setBrush] = useState<{ from: string; kind: BrushKind; style: ReturnType<typeof elementStyleOf> } | null>(null);
  const brushSource = brush && selected?.id === brush.from ? brush : null;
  useEffect(() => { if (brush && !brushSource) setBrush(null); }, [brush, brushSource]);
  const toggleBrush = () => {
    const kind = selected && brushKind(selected);
    if (!kind || brushSource || disabled) { setBrush(null); return; }
    setBrush({ from: selected.id, kind, style: elementStyleOf(selected as CanvasText) });
  };
  const brushOn = (point: { x: number; y: number }) => {
    if (!brushSource) return;
    const target = elementAt(canvas.elements, point);
    if (!target) { setBrush(null); return; }
    if (target.id === brushSource.from) return;
    if (brushKind(target) !== brushSource.kind) { setNotice(`Chưa dán được kiểu: hãy bấm vào ${BRUSH_TARGET[brushSource.kind]}.`); return; }
    if (locked.has(target.id)) { setNotice("Phần tử đang khóa. Mở khóa rồi dán kiểu."); return; }
    setBrush(null);
    setSelectedIds([target.id]);
    const { type, ...style } = brushSource.style;
    if (type === "TEXT") editTexts([target.id], () => style as Partial<CanvasText>);
    else setCanvas(updateElement(canvas, target.id, style as Partial<CanvasElement>));
  };
  const brushActive = Boolean(brushSource);
  useEffect(() => {
    if (!brushActive) return undefined;
    // Escape leaves the brush only; the selection stays.
    const escape = (event: globalThis.KeyboardEvent) => {
      if (event.key !== "Escape") return;
      event.preventDefault();
      event.stopImmediatePropagation();
      setBrush(null);
    };
    window.addEventListener("keydown", escape, true);
    return () => window.removeEventListener("keydown", escape, true);
  }, [brushActive]);

  const alive = useRef(true);
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);

  /* ---------- Cropping a picture ---------- */

  const [crop, setCrop] = useState<{ id: string; state: CropState } | null>(null);
  const picked = selected?.type === "IMAGE" ? selected : null;
  /** Only a picture that has loaded can be cropped (there is nothing to show of a missing one). */
  const pickedImage = useCanvasImage(picked ?? {}, occurrenceId);
  const cropping = crop && picked?.id === crop.id && pickedImage && !disabled ? picked : null;
  const startCropping = (id: string) => {
    const el = canvas.elements.find((e) => e.id === id);
    if (el?.type !== "IMAGE" || disabled || locked.has(id)) return;
    setSelectedIds([id]);
    setCrop({ id, state: startCrop(el) });
  };
  const applyCropping = () => {
    if (cropping && crop) setCanvas(updateElement(canvas, cropping.id, applyCrop(cropping, crop.state)));
    setCrop(null);
    stageRef.current?.querySelector<HTMLElement>(".ed-canvas")?.focus({ preventScroll: true });
  };
  const cancelCropping = () => {
    setCrop(null);
    stageRef.current?.querySelector<HTMLElement>(".ed-canvas")?.focus({ preventScroll: true });
  };
  const cropControls = picked && !locked.has(picked.id) && !disabled ? {
    active: Boolean(cropping),
    ready: Boolean(pickedImage),
    start: () => startCropping(picked.id),
    apply: applyCropping,
    cancel: cancelCropping,
    reset: () => { setCanvas(updateElement(canvas, picked.id, uncrop(picked))); setCrop(null); },
  } : undefined;
  // Picking something else ends the mode (the press outside has already applied it).
  useEffect(() => { if (crop && picked?.id !== crop.id) setCrop(null); }, [crop, picked?.id]);

  const selectedTexts = canvas.elements.filter((el): el is CanvasText => el.type === "TEXT" && selection.includes(el.id));

  // Ctrl+A picks the slide's elements wherever the focus is in the editor (the canvas handles its own).
  const selectAllRef = useRef<() => void>(() => {});
  selectAllRef.current = () => { if (!disabled) setSelectedIds(canvas.elements.map((el) => el.id)); };
  useEffect(() => {
    const onKey = (event: globalThis.KeyboardEvent) => {
      if (event.defaultPrevented || shortcutId(event) !== "selectAll" || isTyping(event.target)) return;
      // A dialog over the editor keeps its own Ctrl+A; the full-screen editor is itself a dialog and does not.
      const dialog = (event.target as Element).closest?.('[role="dialog"]');
      if (dialog && !dialog.contains(workRef.current)) return;
      event.preventDefault();
      selectAllRef.current();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const add = (element: CanvasElement) => {
    const next = addElement(canvas, element); // throws CANVAS_FULL; callers show the message
    setEditingId(null);
    setCanvas(next);
    setSelectedId(element.id);
  };

  const viewportCentre = () => {
    const placement = current();
    const scale = placement.w / STAGE_W;
    const area = live.current.vp;
    return scale && area.w && area.h ? {
      x: Math.max(0, Math.min(STAGE_W, (area.w / 2 - placement.pan.x) / scale)),
      y: Math.max(0, Math.min(STAGE_H, (area.h / 2 - placement.pan.y) / scale)),
    } : null;
  };
  const addPanelItem = (item: LibraryItem) => addAtPoint(item, viewportCentre(), undefined, true);

  const addAtPoint = (item: LibraryItem, at: StagePoint | null, slotId?: string, click = false) => {
    if (disabled) return false;
    const built = item.build(null);
    if ("refusal" in built) { setNotice(built.refusal); return false; }
    if (!built.elements.length) return false;
    let existing = canvas.elements;
    let additions = sizeDropElements(built.elements).map((element) => (element.type === "TEXT" ? fitNewText(element) : element));
    if (item.later) {
      // Fetched first: only the place is settled here (wholly inside the slide); nothing is added yet.
      const [first] = at ? placeOnDrop(additions, at, existing, current().w / STAGE_W).elements : additions;
      item.later(slide.slide_id, {
        x: Math.round(Math.max(0, Math.min(STAGE_W - first.w, first.x))),
        y: Math.round(Math.max(0, Math.min(STAGE_H - first.h, first.y))),
        w: first.w, h: first.h,
      });
      return false;
    }
    const slot = slotId ? existing.find(({ id }) => id === slotId) : null;
    const [image] = additions;
    if (slot && image.type === "IMAGE") {
      const ratio = Math.min(slot.w / image.w, slot.h / image.h);
      const w = image.w * ratio;
      const h = image.h * ratio;
      additions = [{ ...image, w, h, x: slot.x + (slot.w - w) / 2, y: slot.y + (slot.h - h) / 2 }];
      existing = existing.filter((element) => element.id !== slot.id && !isImageSlotLabel(element, slot));
    } else if (at) {
      if (click) {
        const box = libraryBounds(additions)!;
        let x = at.x - box.w / 2;
        let y = at.y - box.h / 2;
        while (existing.some((element) => Math.abs(element.x - x) < 1 && Math.abs(element.y - y) < 1 &&
          element.w === box.w && element.h === box.h)) { x += 24; y += 24; }
        additions = additions.map((element) => ({ ...element, x: element.x + x - box.x, y: element.y + y - box.y }));
      } else {
        additions = placeOnDrop(additions, at, existing, current().w / STAGE_W).elements;
      }
    }
    if (additions.length + existing.length > MAX_ELEMENTS) { setNotice(CANVAS_FULL_NOTICE); return false; }
    setEditingId(null);
    setCanvas({ ...canvas, elements: [...existing, ...additions.map((element) => ({ ...element, ...clampBox(element) }))] });
    setSelectedIds(additions.map((element) => element.id));
    if (item.kind === "TEXT" && additions.length === 1 && additions[0].type === "TEXT") {
      freshText.current = { id: additions[0].id, text: additions[0].text };
      setEditingId(additions[0].id);
    }
    return true;
  };
  const dropLayer = useRef<SVGSVGElement>(null);
  const paintDropHint = (hint: DropHint | null) => {
    const layer = dropLayer.current;
    if (!layer) return;
    layer.toggleAttribute("data-active", Boolean(hint));
    const box = layer.querySelector("rect");
    if (box && hint) {
      for (const [name, value] of Object.entries({ x: hint.rect.x, y: hint.rect.y, width: hint.rect.w, height: hint.rect.h })) {
        box.setAttribute(name, String(value));
      }
      box.toggleAttribute("data-slot", hint.kind === "slot");
    }
    layer.querySelectorAll("line").forEach((line, index) => {
      const guide = hint?.guides[index];
      line.toggleAttribute("data-active", Boolean(guide));
      if (!guide) return;
      const [x1, y1, x2, y2] = guide.axis === "x" ? [guide.value, 0, guide.value, STAGE_H] : [0, guide.value, STAGE_W, guide.value];
      for (const [name, value] of Object.entries({ x1, y1, x2, y2 })) line.setAttribute(name, String(value));
    });
  };
  useStageDropTarget({
    workRef, current, elements: canvas.elements, slideKind: slide.layout ?? "", disabled, onRefuse: setNotice,
    // A pointer drop announces itself through the status area, like a click add does in the panel.
    onDropItem: (item, point, slotId) => { if (addAtPoint(item, point === "slot" ? null : point, slotId)) setNotice(`Đã thêm ${item.label}`); },
    onPreview: paintDropHint,
  });
  const addPanelItemRef = useRef(addPanelItem);
  addPanelItemRef.current = addPanelItem;
  useLayoutEffect(() => {
    if (!panelAddRef) return;
    panelAddRef.current = (item) => addPanelItemRef.current(item);
    return () => { panelAddRef.current = null; };
  }, [panelAddRef]);

  const latest = useRef({ canvas, disabled, setCanvas, slideId: slide.slide_id });
  const composing = useRef(false);
  latest.current = { canvas, disabled, setCanvas, slideId: slide.slide_id };

  const lastPointer = useRef<StagePoint | null>(null);
  const toStagePoint = (clientX: number, clientY: number) => {
    const rect = workRef.current?.getBoundingClientRect();
    return rect ? pointerToStage({ x: clientX, y: clientY }, rect, current()) : null;
  };
  const { items, ingest, retry, dismiss } = useImageIntake({
    occurrenceId, slideId: slide.slide_id, freeSlots: MAX_ELEMENTS - canvas.elements.length, disabled,
    beginImageImport, toStage: viewportCentre, onNotice: setNotice,
    onImportImages(images) {
      const current = latest.current;
      const accepted = onImportImages ? onImportImages(images)
        : !mounted.current || current.disabled ? 0 : Math.min(images.length, MAX_ELEMENTS - current.canvas.elements.length);
      if (accepted && mounted.current) {
        const kept = images.slice(0, accepted);
        if (!onImportImages) current.setCanvas({ ...current.canvas, elements: [...current.canvas.elements, ...kept] });
        setSelectedIds(kept.map(({ id }) => id));
      }
      return accepted;
    },
  });
  useEffect(() => { onIntakeChange?.({ items, ingest, retry, dismiss }); }, [onIntakeChange, items, ingest, retry, dismiss]);
  useEffect(() => () => onIntakeChange?.(undefined), [onIntakeChange]);
  const intakeDrop = useRef<(event: DragEvent) => void>(() => {});
  intakeDrop.current = (event) => {
    if (disabled || composing.current || !event.dataTransfer?.files.length) return;
    event.preventDefault();
    ingest(Array.from(event.dataTransfer.files), toStagePoint(event.clientX, event.clientY), "drop");
  };
  useEffect(() => {
    const node = shellRef.current;
    const editor = node?.closest('[data-testid="editor-shell"]') ?? node;
    if (!editor || disabled) { setFileDrag(false); return; }
    let depth = 0;
    const isFiles = (event: Event) => (event as DragEvent).dataTransfer?.types.includes("Files");
    const enter = (event: Event) => {
      if (!isFiles(event)) return;
      depth += 1;
      setFileDrag(true);
    };
    const leave = (event: Event) => {
      if (!isFiles(event)) return;
      depth = Math.max(0, depth - 1);
      if (!depth) setFileDrag(false);
    };
    const over = (event: Event) => { if (isFiles(event)) event.preventDefault(); };
    const drop = (event: Event) => {
      depth = 0;
      setFileDrag(false);
      if (event.target instanceof Node && !node?.contains(event.target)) intakeDrop.current(event as DragEvent);
    };
    const escape = (event: globalThis.KeyboardEvent) => {
      if (event.key !== "Escape" || !depth) return;
      depth = 0;
      setFileDrag(false);
      event.preventDefault();
      event.stopImmediatePropagation();
    };
    editor.addEventListener("dragenter", enter);
    editor.addEventListener("dragleave", leave);
    editor.addEventListener("dragover", over);
    editor.addEventListener("drop", drop);
    window.addEventListener("keydown", escape, true);
    return () => {
      editor.removeEventListener("dragenter", enter);
      editor.removeEventListener("dragleave", leave);
      editor.removeEventListener("dragover", over);
      editor.removeEventListener("drop", drop);
      window.removeEventListener("keydown", escape, true);
    };
  }, [disabled]);

  const pasteExternal = (data: DataTransfer): boolean => {
    const files = Array.from(data.files);
    if (files.length) { ingest(files, lastPointer.current, "paste"); return true; }
    const value = data.getData("text/plain");
    if (!value.trim()) return false;
    if (full) { setNotice(CANVAS_FULL_NOTICE); return true; }
    add(pastedText(value));
    if (value.length > MAX_PASTE_TEXT) setNotice(`${TEXT_LIMIT_NOTICE}. Đã dán 600 ký tự đầu tiên.`);
    return true;
  };

  const commands = canvasCommands({
    occurrenceId,
    canvas, selectedIds: selection, locked, change: setCanvas, select: setSelectedIds, notice: setNotice, canPaste: canPasteInto(slide), lock, slideKey: slide.slide_id,
  });
  const remove = () => { setEditingId(null); commands.remove(); };
  const itemActions: OverflowAction[] = itemActionList(commands, { hasClipboard: hasClipboard(), at: () => lastPointer.current });
  const reorderLayer = (id: string, to: number) => {
    const from = canvas.elements.findIndex((element) => element.id === id);
    if (disabled || from < 0 || from === to || to < 0 || to >= canvas.elements.length) return;
    const elements = canvas.elements.slice();
    const [element] = elements.splice(from, 1);
    elements.splice(to, 0, element);
    setCanvas({ ...canvas, elements });
    const unseen = overlayNotice(canvas.elements, [id], to > from ? "forward" : "backward");
    if (unseen) setNotice(unseen);
  };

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
    if (event.defaultPrevented || composing.current || event.nativeEvent.isComposing || event.altKey || isTyping(event.target)) return;
    const action = shortcutId(event);
    if (action === "lock") event.preventDefault();
    else if (action === "zoomIn") { event.preventDefault(); zoomIn(); }
    else if (action === "zoomOut") { event.preventDefault(); zoomOut(); }
    else if (action === "fit") { event.preventDefault(); zoomTo(null); }
    else if (action === "actualSize") { event.preventDefault(); zoomTo(100); }
    else if (action === "help") { event.preventDefault(); setKeySearch(""); setShowKeys((on) => !on); }
    else if (action === "escape" && (hand || space)) { event.preventDefault(); setHand(false); setSpace(false); }
    else if (action === "panHeld" && !isButton(event.target)) { event.preventDefault(); if (!event.repeat && !event.shiftKey) setSpace(true); }
    else if (!event.repeat && (action === "hand" || action === "selectTool")) {
      event.preventDefault();
      setHand(action === "hand");
    } else if (!event.repeat && action && (action === "text" || action === "uploads" || Object.hasOwn(SHAPE_KEYS, action))) {
      event.preventDefault();
      if (disabled) return;
      if (full) { setNotice(CANVAS_FULL_NOTICE); return; }
      if (action === "uploads") { onOpenUploads?.(); return; }
      add(action === "text" ? newText() : newShape(SHAPE_KEYS[action as keyof typeof SHAPE_KEYS]));
    }
  };

  /* ---------- Floating mini bar ---------- */

  const bounds = selection.length ? selectionBounds(canvas.elements, selection) : null;
  let mini: { left: number; top: number } | null = null;
  if (bounds && !disabled && !editing && !pointing && !cropping) {
    // The bar may sit anywhere in the visible workspace (slide-box px), not only on the slide: at 10% the slide is
    // smaller than the bar, at 400% most of it is out of view. Without a measured workspace: the slide box.
    const room = vp.w > 0 && vp.h > 0
      ? { left: -pan.x, top: -pan.y, right: vp.w - pan.x, bottom: vp.h - pan.y }
      : { left: 0, top: 0, right: width, bottom: height };
    const left = bounds.x * scale;
    const right = (bounds.x + bounds.w) * scale;
    const upper = bounds.y * scale;
    const lower = (bounds.y + bounds.h) * scale;
    if (right >= room.left && left <= room.right && lower >= room.top && upper <= room.bottom) {
      const others = canvas.elements.filter((el) => !selection.includes(el.id))
        .map((el) => ({ left: el.x * scale, top: el.y * scale, right: (el.x + el.w) * scale, bottom: (el.y + el.h) * scale }));
      mini = placeMini({ left, top: upper, right, bottom: lower }, others, room, { w: MINI_W + (showTitle ? 0 : 40), h: MINI_H });
    }
  }

  const renderWidget: CanvasStageProps["renderWidget"] = (el, box) => <WidgetBody el={el} box={box} interactive={false} occurrenceId={occurrenceId} referencePhotoId={referencePhotoId} />;
  const message = notice ?? (full ? CANVAS_FULL_NOTICE : "");

  return (
    <div
      ref={shellRef}
      data-testid="editor-canvas-shell"
      className={`ed-root ed-canvas-shell${fill ? " ed-canvas-shell--fill" : ""}`}
      aria-busy={disabled || undefined}
      data-disabled={disabled || undefined}
      onKeyDown={onShellKeys}
      onCompositionStartCapture={() => { composing.current = true; }}
      onCompositionEndCapture={() => { composing.current = false; }}
      onBlurCapture={() => { composing.current = false; }}
      onPaste={(event) => {
        if (disabled || event.defaultPrevented || composing.current || isTyping(event.target)) return;
        if (event.clipboardData.getData(ELEMENT_CLIPBOARD_TYPE) === "1") {
          event.preventDefault();
          commands.paste();
        } else if (pasteExternal(event.clipboardData)) event.preventDefault();
        else if (hasClipboard() && !event.clipboardData.types?.includes("text/html")) { event.preventDefault(); commands.paste(); }
      }}
      onDragOver={(event) => {
        if (!disabled && event.dataTransfer.types.includes("Files")) {
          event.preventDefault();
          event.dataTransfer.dropEffect = "copy";
        }
      }}
      onDrop={(event) => {
        setFileDrag(false);
        intakeDrop.current(event.nativeEvent);
      }}
    >
      <div ref={mainRef} className="ed-canvas-main">
        <LessonColours.Provider value={usedColours ?? coloursOf([canvas])}>
        {/* Less the bar's padding and, when shown, the "Vị trí" button beside it. */}
        <BarRoom.Provider value={size.w ? size.w - 24 - (!showTitle && selection.length > 0 ? 90 : 0) : Number.POSITIVE_INFINITY}>
        <ContextBar idle={!showTitle && !selection.length && !pageSelected} kind={selection.length > 1 ? "multi" : selected ? selected.type.toLowerCase() : "none"}
          width={size.w} actions={!showTitle && selection.length > 0 ? <>
            <Pop label="Vị trí" wide trigger={<span>Vị trí</span>}>
              <PositionPanel elements={canvas.elements} selectedIds={selection} slideId={slide.slide_id}
                onArrange={commands.arrange} onAlign={commands.align} onSelect={setSelectedId}
                onToggleLock={(id) => lock([id], !locked.has(id))} onReorder={reorderLayer} />
            </Pop>
          </> : undefined}>
          {selected ? (
            <SelectionBar
              key={selected.id}
              element={selected}
              // Continuous edits (the colour picker) merge per field, so a fill drag and a stroke drag stay two steps.
              onPatch={(patch, mergeKey) => (selected.type === "TEXT"
                ? editTexts([selected.id], () => patch as Partial<CanvasText>, mergeKey)
                : setCanvas(updateElement(canvas, selected.id, patch), mergeKey ? `${mergeKey}:${Object.keys(patch).sort().join(",")}` : undefined))}
              onReorder={(to) => commands.arrange(to.toLowerCase() as ArrangeMove)}
              onAlign={commands.align}
              locked={locked.has(selected.id)}
              occurrenceId={occurrenceId}
              onReplaceImage={replaceImage}
              onCircle={disabled || full ? undefined : () => {
                const w = Math.round(selected.w * 0.4), h = Math.round(selected.h * 0.4);
                add({ ...newShape("ELLIPSE"), x: Math.round(selected.x + (selected.w - w) / 2), y: Math.round(selected.y + (selected.h - h) / 2), w, h, fill: "none", stroke: "#D6453D", stroke_width: 8 });
              }}
              density={density}
              externalPosition={!showTitle}
              usedFonts={usedFonts ?? fontsOf(canvas.elements)}
              onFontPreview={(family) => setFontPreview(family ? { ids: [selected.id], family } : null)}
              onNotice={setNotice}
              crop={cropControls}
              brush={!disabled && brushKind(selected) ? { active: brushActive, toggle: toggleBrush } : undefined}
            />
          ) : selection.length > 1 ? (
            <MultiSelectionBar count={selection.length} onAlign={commands.align} onDistribute={commands.distribute} onArrange={commands.arrange} density={density} externalPosition={!showTitle} text={selectedTexts.length === selection.length ? textBarProps(selectedTexts) : undefined} />
          ) : (
            <BackgroundBar color={canvas.background} onApplyAll={onBackgroundAll ? applyBackgroundToAll : undefined} onPick={pickBackground} density={density} />
          )}
        </ContextBar>
        </BarRoom.Provider>
        </LessonColours.Provider>
        <div data-testid="editor-stage-dropzone" className="ed-canvas-workwrap">
          <div
            ref={workRef}
            data-testid="editor-workspace" className="ed-canvas-work"
            data-panning={panning || undefined}
            style={fill ? undefined : { height: (fitWidth * STAGE_H) / STAGE_W + 2 * WORK_PAD }}
            onPointerMove={(event) => { lastPointer.current = toStagePoint(event.clientX, event.clientY); }}
            onPointerLeave={() => { lastPointer.current = null; }}
            onClick={(event) => {
              if (event.target !== event.currentTarget) return;
              setPageSelected(false);
              setSelectedIds([]);
              setEditingId(null);
              stageRef.current?.querySelector<HTMLElement>(".ed-canvas")?.focus({ preventScroll: true });
            }}
            // A middle-button drag pans; the stage never sees it.
            onPointerDownCapture={(event) => { if (event.button === 1) startPan(event); }}
            onMouseDownCapture={(event) => { if (event.button === 1) { event.preventDefault(); event.stopPropagation(); } }}
          >
            <div ref={stageRef} data-testid="editor-stage-box" className="ed-canvas-stagebox" style={{ width, height, transform: `translate(${pan.x}px, ${pan.y}px)` }}>
              <svg ref={dropLayer} data-testid="editor-drop-hint" className="ed-drop-hint" aria-hidden="true" viewBox={`0 0 ${STAGE_W} ${STAGE_H}`}>
                <rect vectorEffect="non-scaling-stroke" />
                <line vectorEffect="non-scaling-stroke" />
                <line vectorEffect="non-scaling-stroke" />
              </svg>
              {pendingDrawing && <div className="ed-pending-drawing" data-testid="editor-pending-drawing" role="status"
                style={{ left: `${(pendingDrawing.x / STAGE_W) * 100}%`, top: `${(pendingDrawing.y / STAGE_H) * 100}%`, width: `${(pendingDrawing.w / STAGE_W) * 100}%`, height: `${(pendingDrawing.h / STAGE_H) * 100}%` }}>
                Đang tải hình vẽ…
              </div>}
              <div onPointerDownCapture={() => { setPointing(true); if (editingId !== null) setEditingId(null); }}>
                <CanvasEditor
                  canvas={shown}
                  occurrenceId={occurrenceId}
                  width={width}
                  onChange={fromEditor}
                  selectedIds={cropping ? [] : selection}
                  hiddenId={cropping?.id}
                  onSelect={(ids) => { setSelectedIds(ids); setPageSelected(ids.length === 0); if (ids.length !== 1 || ids[0] !== editingId) setEditingId(null); }}
                  renderWidget={renderWidget}
                  onEditText={(id) => {
                    if (canvas.elements.find((el) => el.id === id)?.type === "IMAGE") { startCropping(id); return; }
                    freshText.current = null;
                    setSelectedId(id); setEditingId(id);
                  }}
                  onNotice={setNotice}
                  nativeClipboard
                  disabled={disabled}
                  locked={locked}
                  onLock={lock}
                  canPaste={canPasteInto(slide)}
                  slideKey={slide.slide_id}
                  area={area}
                />
              </div>
              {canvas.elements.length === 0 && !hintGone && !disabled && !editing && (
                <div data-testid="editor-empty-hint" className="ed-empty-hint">
                  <EmptyState icon="image" title="Kéo hình từ bên trái vào đây, hoặc dán ảnh bằng Ctrl+V." action={{ label: "Đã hiểu", onClick: dismissHint }} />
                </div>
              )}
              {brushSource && (
                <div data-testid="editor-brush" className="ed-brush-layer" onPointerDown={(event) => {
                  event.preventDefault();
                  // The layer covers the slide box, so its own corner is the slide's.
                  const box = event.currentTarget.getBoundingClientRect();
                  if (event.button === 0) brushOn({ x: (event.clientX - box.left) / scale, y: (event.clientY - box.top) / scale });
                }} />
              )}
              {cropping && crop && pickedImage && (
                <CropOverlay element={cropping} image={pickedImage} scale={scale} state={crop.state}
                  onChange={(state) => setCrop({ id: cropping.id, state })} onApply={applyCropping} onCancel={cancelCropping} />
              )}
              {editing && (
                <TextOverlay
                  key={editing.id}
                  element={dressed(editing)}
                  scale={scale}
                  stageOrigin={{ left: 0, top: 0 }}
                  onChange={(text) => setCanvas(updateElement(canvas, editing.id, { text }), `text:${editing.id}`)}
                  // Same merge key as the typing: one undo takes back the text and the growth together.
                  // At the size cap the clamped height stops changing: stop there, or the overlay would ask forever.
                  // A hovered font must not resize the box.
                  onGrow={fontPreview ? undefined : (h) => {
                    // The untouched placeholder of a new box was sized when it was added: the browser's own measure of it is not an edit.
                    if (freshText.current?.id === editing.id && freshText.current.text === editing.text) return;
                    const next = updateElement(canvas, editing.id, { h });
                    if (next.elements.find((el) => el.id === editing.id)?.h !== editing.h) setCanvas(next, `text:${editing.id}`);
                  }}
                  onDone={() => setEditingId(null)}
                  selectAll={freshText.current?.id === editing.id}
                  onLimit={() => setNotice(TEXT_LIMIT_NOTICE)}
                />
              )}
              {items.filter(({ state, at }) => at && (state === "queued" || state === "uploading")).map((item) => (
                <div key={item.id} data-testid="editor-upload-placeholder" data-state={item.state} className="ed-upload-placeholder" aria-hidden="true"
                  style={{ left: `${(item.at!.x / STAGE_W) * 100}%`, top: `${(item.at!.y / STAGE_H) * 100}%` }}>
                  {item.thumbnail && <img src={item.thumbnail} alt="" />}
                </div>
              ))}
              {mini && (
                <MiniBar
                  locked={commands.allLocked}
                  onDuplicate={commands.duplicate}
                  onToggleLock={commands.toggleLock}
                  onDelete={remove}
                  actions={!showTitle ? itemActions : undefined}
                  style={{ left: mini.left, top: mini.top }}
                />
              )}
            </div>
            <DropOverlay visible={fileDrag} />
            <UploadProgress items={items} overlay />
            {/* Hand tool or Space held: the workspace is grabbed, nothing on the slide can be picked or moved. */}
            {(hand || space) && (
              <div
                data-testid="editor-pan-layer" className="ed-canvas-panlayer"
                aria-hidden="true"
                onPointerDown={(event) => { if (event.button === 0) startPan(event); }}
                onContextMenu={(event) => event.preventDefault()}
              />
            )}
          </div>
                  {/* A toast at the bottom of the workspace: it takes no layout row and never catches the pointer. */}
          <p data-testid="editor-notice" className="ed-canvas-notice" role="status" aria-label="Thông báo trang tự do" tabIndex={message ? 0 : undefined} {...noticeHold}>{message}</p>
        </div>
        <StatusPortal><div data-testid="editor-footer" className="ed-root ed-canvas-foot" onKeyDown={undefined}>
          {showTitle && <label className="ed-canvas-shell__title">
            <span>Tên slide</span>
            <input type="text" maxLength={200} value={slide.title} placeholder="Đặt tên để dễ tìm trong danh sách" disabled={disabled} onChange={(event) => onChange({ title: event.target.value }, `${slide.slide_id}:title`)} />
          </label>}
          <div className="ed-canvas-hintrow">
            <Tooltip label="Phím tắt" shortcut={shortcutKeys("help")?.split(" ")[0]}>
              <button ref={keysBtnRef} data-testid="editor-shortcuts-toggle" type="button" className="ed-canvas-keys-btn" aria-label="Phím tắt" onKeyDown={(event) => { if (event.key === "Escape" && showKeys) { event.stopPropagation(); closeKeys(); } }} aria-expanded={showKeys} aria-controls={`ed-canvas-keys-${slide.slide_id}`} onClick={() => { setKeySearch(""); setShowKeys((v) => !v); }}>
                <Icon name="keyboard" size={18} /><span aria-hidden="true">Phím tắt</span>
              </button>
            </Tooltip>
            {showKeys && (
              <div
                id={`ed-canvas-keys-${slide.slide_id}`}
                ref={keysRef}
                tabIndex={-1}
                className="ed-canvas-keys"
                role="dialog"
                aria-label="Phím tắt"
                onKeyDown={(event) => { if (event.key === "Escape") { event.stopPropagation(); closeKeys(); } }}
              >
                <p className="ed-canvas-hint">Bấm đúp vào chữ để sửa. Kéo để di chuyển, kéo góc để đổi cỡ. Ctrl+cuộn chuột (hoặc chụm hai ngón) để thu phóng, cuộn để di chuyển trang; giữ Space hoặc bấm H rồi kéo để kéo trang. Ctrl+0 vừa khung, Ctrl+1 100%.</p>
                <input type="search" aria-label="Tìm phím tắt" placeholder="Tìm phím tắt" value={keySearch} onChange={(event) => setKeySearch(event.target.value)} />
                <table>
                  <tbody>
                    {SHORTCUTS.filter(({ keys, label, group }) => matchesPanelSearch(`${keys} ${label} ${group}`, keySearch)).map(({ id, keys, label }) => <tr key={id}><th scope="row"><kbd>{keys}</kbd></th><td>{label}</td></tr>)}
                  </tbody>
                </table>
              </div>
            )}
          </div>
          <div data-testid="editor-zoom" className="ed-canvas-zoom" role="group" aria-label="Thu phóng">
            <Tooltip label="Kéo trang" shortcut="H, hoặc giữ Space">
              <button type="button" className={`ed-canvas-zoom__btn${hand ? " is-on" : ""}`} aria-label="Công cụ bàn tay (H)" aria-pressed={hand} onClick={() => setHand((on) => !on)}>{HAND}</button>
            </Tooltip>
            <Tooltip label="Thu nhỏ" shortcut={shortcutKeys("zoomOut")}>
              <button type="button" className="ed-canvas-zoom__btn" aria-label="Thu nhỏ" disabled={placed.pct <= ZOOM_MIN + 0.01} onClick={zoomOut}><Icon name="minus" size={18} /></button>
            </Tooltip>
            <div className="ed-canvas-zoom__pick">
              <Tooltip label="Chọn mức thu phóng">
                <button
                  ref={zoomBtnRef}
                  type="button"
                  className="ed-canvas-zoom__pct"
                  aria-label="Mức thu phóng"
                  aria-haspopup="menu"
                  aria-expanded={zoomMenu}
                  onClick={() => setZoomMenu((open) => !open)}
                >
                  {pct}%<Icon name="chevron" size={14} />
                </button>
              </Tooltip>
              {zoomMenu && (
                <div
                  ref={zoomMenuRef}
                  role="menu"
                  aria-label="Chọn mức thu phóng"
                  className="ed-canvas-zoom__menu"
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
            <Tooltip label="Phóng to" shortcut={shortcutKeys("zoomIn")?.split(" ")[0]}>
              <button type="button" className="ed-canvas-zoom__btn" aria-label="Phóng to" disabled={placed.pct >= ZOOM_MAX - 0.01} onClick={zoomIn}><Icon name="plus" size={18} /></button>
            </Tooltip>
            <Tooltip label="Vừa khung" shortcut={shortcutKeys("fit")}>
              <button type="button" className={`ed-canvas-zoom__fit${zoom === null ? " is-on" : ""}`} aria-label="Vừa khung" aria-pressed={zoom === null} onClick={() => zoomTo(null)}><Icon name="fit" size={18} /><span aria-hidden="true">Vừa khung</span></button>
            </Tooltip>
          </div>
        </div></StatusPortal>
      </div>
    </div>
  );
}
