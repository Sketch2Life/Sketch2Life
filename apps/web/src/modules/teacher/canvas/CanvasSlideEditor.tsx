import "./canvas-editor.css";
import { useEffect, useLayoutEffect, useRef, useState, type KeyboardEvent, type RefObject } from "react";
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
import { ToolRail } from "./ToolRail";
import { WidgetBody } from "./WidgetLayer";

/**
 * FEAT-120: a free-form slide in the slides page. This module is loaded with React.lazy, so konva is only
 * downloaded when a free slide is shown.
 */

export interface CanvasSlide { slide_id: string; title: string; layout?: string | null; blocks?: SlideBlock[] }
export type CanvasSlidePatch = { title?: string; blocks?: SlideBlock[] };

const EMPTY: CanvasBlock = { type: "CANVAS", background: "#FFFFFF", elements: [] };

/* Zoom (Task 21): "fit" by default; buttons, Ctrl+wheel and Ctrl+= / Ctrl+- / Ctrl+0 move in 10% steps, 50% to 200%. */
const ZOOM_MIN = 50;
const ZOOM_MAX = 200;
const ZOOM_STEP = 10;
/** Grey workspace padding around the slide, in screen px. */
const WORK_PAD = 24;
/** Floating mini bar: three 36px buttons, 4px padding and gaps. */
const MINI_W = 3 * 36 + 2 * 4 + 2 * 2 + 2;
const MINI_H = 46;
const MINI_GAP = 10;
/** Konva's rotate handle sits 50px above the Transformer box: the bar goes above it, never on it. */
const ROTATE_HANDLE = 50 + 6;
const zoomInFrom = (pct: number) => Math.min(ZOOM_MAX, Math.floor(pct / ZOOM_STEP) * ZOOM_STEP + ZOOM_STEP);
const zoomOutFrom = (pct: number) => Math.max(ZOOM_MIN, Math.ceil(pct / ZOOM_STEP) * ZOOM_STEP - ZOOM_STEP);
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
  /** Percent, or null for "fit". */
  const [zoom, setZoom] = useState<number | null>(null);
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
  const wrapRef = useRef<HTMLDivElement>(null);
  const size = useBoxSize(mainRef);
  const wrap = useBoxSize(wrapRef);
  const fitWidth = fill && wrap.w > 0 && wrap.h > 0
    ? Math.max(240, Math.floor(Math.min(wrap.w - 2 * WORK_PAD, ((wrap.h - 2 * WORK_PAD) * STAGE_W) / STAGE_H)))
    : Math.max(240, Math.floor(size.w ? size.w - 2 * WORK_PAD : 720));
  const width = zoom === null ? fitWidth : Math.round((STAGE_W * zoom) / 100);
  const height = (width * STAGE_H) / STAGE_W;
  const scale = width / STAGE_W;
  const pct = Math.round(scale * 100);
  const density = barDensity(size.w);
  const pctRef = useRef(pct);
  pctRef.current = pct;

  // Ctrl+wheel zooms the slide, not the page: React's wheel listener is passive, so this one is added by hand.
  useEffect(() => {
    const el = workRef.current;
    if (!el) return undefined;
    const wheel = (event: WheelEvent) => {
      if (!event.ctrlKey && !event.metaKey) return;
      event.preventDefault();
      if (event.deltaY === 0) return;
      setZoom(event.deltaY < 0 ? zoomInFrom(pctRef.current) : zoomOutFrom(pctRef.current));
    };
    el.addEventListener("wheel", wheel, { passive: false });
    return () => el.removeEventListener("wheel", wheel);
  }, []);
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

  const zoomIn = () => setZoom(zoomInFrom(pct));
  const zoomOut = () => setZoom(zoomOutFrom(pct));
  const onShellKeys = (event: KeyboardEvent<HTMLDivElement>) => {
    if (!(event.ctrlKey || event.metaKey) || event.altKey || isField(event.target)) return;
    if (event.key === "=" || event.key === "+") { event.preventDefault(); zoomIn(); }
    else if (event.key === "-") { event.preventDefault(); zoomOut(); }
    else if (event.key === "0") { event.preventDefault(); setZoom(null); }
  };

  /* ---------- Floating mini bar ---------- */

  const bounds = selection.length ? selectionBounds(canvas.elements, selection) : null;
  let mini: { left: number; top: number } | null = null;
  if (bounds && !disabled && !editing && !pointing) {
    let top = bounds.y * scale - ROTATE_HANDLE - MINI_H - MINI_GAP;
    if (top < 0) top = (bounds.y + bounds.h) * scale + MINI_GAP;
    if (top + MINI_H > height) top = Math.max(0, bounds.y * scale + MINI_GAP);
    const centre = (bounds.x + bounds.w / 2) * scale;
    mini = { left: Math.min(Math.max(centre, MINI_W / 2), Math.max(MINI_W / 2, width - MINI_W / 2)), top };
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
        <div ref={wrapRef} className="cvs-workwrap">
          <div ref={workRef} className="cvs-work" style={fill ? undefined : { height: (fitWidth * STAGE_H) / STAGE_W + 2 * WORK_PAD }}>
            <div ref={stageRef} className="cvs-stagebox" style={{ width, height }}>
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
                <p className="cvs-hint">Bấm đúp vào chữ để sửa. Kéo để di chuyển, kéo góc để đổi cỡ. Ctrl+cuộn chuột để thu phóng.</p>
                <table>
                  <tbody>
                    {SHORTCUTS.map(([keys, what]) => <tr key={keys}><th scope="row"><kbd>{keys}</kbd></th><td>{what}</td></tr>)}
                  </tbody>
                </table>
              </div>
            )}
          </div>
          <div className="cvs-zoom" role="group" aria-label="Thu phóng">
            <button type="button" className="cvs-zoom__btn" aria-label="Thu nhỏ" title="Thu nhỏ (Ctrl+-)" disabled={pct <= ZOOM_MIN} onClick={zoomOut}><Icon name="minus" size={18} /></button>
            <span className="cvs-zoom__pct" aria-label="Mức thu phóng" aria-live="polite">{pct}%</span>
            <button type="button" className="cvs-zoom__btn" aria-label="Phóng to" title="Phóng to (Ctrl+=)" disabled={pct >= ZOOM_MAX} onClick={zoomIn}><Icon name="plus" size={18} /></button>
            <button type="button" className={`cvs-zoom__fit${zoom === null ? " is-on" : ""}`} aria-label="Vừa khung" title="Vừa khung (Ctrl+0)" aria-pressed={zoom === null} onClick={() => setZoom(null)}><Icon name="fit" size={18} /><span aria-hidden="true">Vừa khung</span></button>
          </div>
        </div>
      </div>
    </div>
  );
}
