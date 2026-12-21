import "./canvas-editor.css";
import { useEffect, useLayoutEffect, useRef, useState, type RefObject } from "react";
import type { SlideBlock } from "../../../shared/slides/slideBlocks";
import { CanvasEditor } from "./CanvasEditor";
import { CanvasStage, type CanvasStageProps } from "./CanvasStage";
import { canvasCommands } from "./canvasCommands";
import { lockedIds, setLocked } from "./canvasEditorMemory";
import { addElement, canPasteInto, pruneSelection, reorder, updateElement } from "./canvasModel";
import { CANVAS_FULL_NOTICE, MAX_ELEMENTS, STAGE_H, STAGE_W, canvasOf, isCanvasBlock, type CanvasBlock, type CanvasElement, type CanvasText } from "./canvasTypes";
import { MultiSelectionBar, SelectionBar } from "./SelectionBar";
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

export interface CanvasSlideEditorProps {
  slide: CanvasSlide;
  occurrenceId: string;
  referencePhotoId?: string;
  /** While the page saves, the editor is inert. */
  disabled?: boolean;
  /** One edit. A merge key (already scoped to this slide) folds a run of edits into one undo step. */
  onChange: (patch: CanvasSlidePatch, mergeKey?: string) => void;
}

/** Tool rail + canvas + text overlay + selection bar for one free slide. Every edit goes through the page history. */
export function CanvasSlideEditor({ slide, occurrenceId, referencePhotoId, disabled, onChange }: CanvasSlideEditorProps) {
  const canvas = canvasOf(slide) ?? EMPTY;
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [, setLockVersion] = useState(0);
  const [showKeys, setShowKeys] = useState(false);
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
  const wrapRef = useRef<HTMLDivElement>(null);
  const stageRef = useRef<HTMLDivElement>(null);
  const size = useBoxSize(wrapRef);
  const width = Math.max(240, Math.floor(size.w || 720));
  const scale = width / STAGE_W;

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

  const renderWidget: CanvasStageProps["renderWidget"] = (el, box) => <WidgetBody el={el} box={box} interactive={false} referencePhotoId={referencePhotoId} />;
  const message = notice ?? (full ? CANVAS_FULL_NOTICE : "");

  return (
    <div className="cvs-shell" aria-busy={disabled || undefined} data-disabled={disabled || undefined}>
      <div className="cvs-shell__head">
        <label className="cvs-shell__title">
          <span>Tên slide</span>
          <input type="text" maxLength={200} value={slide.title} placeholder="Đặt tên để dễ tìm trong danh sách" disabled={disabled} onChange={(event) => onChange({ title: event.target.value }, `${slide.slide_id}:title`)} />
        </label>
        <ToolRail onAdd={add} occurrenceId={occurrenceId} full={full} />
      </div>
      <div ref={wrapRef} className="cvs-stagewrap">
        <div ref={stageRef} className="cvs-stagebox" style={{ width, height: (width * STAGE_H) / STAGE_W }}>
          <div onPointerDownCapture={() => { if (editingId !== null) setEditingId(null); }}>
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
        </div>
      </div>
      {selected && (
        <SelectionBar
          key={selected.id}
          element={selected}
          // Continuous edits (the colour picker) merge per field, so a fill drag and a stroke drag stay two steps.
          onPatch={(patch, mergeKey) => setCanvas(updateElement(canvas, selected.id, patch), mergeKey ? `${mergeKey}:${Object.keys(patch).sort().join(",")}` : undefined)}
          onReorder={(to) => setCanvas(reorder(canvas, selected.id, to))}
          onDuplicate={commands.duplicate}
          onDelete={remove}
          onAlign={commands.align}
          locked={locked.has(selected.id)}
          onToggleLock={commands.toggleLock}
        />
      )}
      {selection.length > 1 && (
        <MultiSelectionBar
          count={selection.length}
          locked={commands.allLocked}
          onAlign={commands.align}
          onDistribute={commands.distribute}
          onArrange={commands.arrange}
          onDuplicate={commands.duplicate}
          onDelete={remove}
          onToggleLock={commands.toggleLock}
        />
      )}
      <p className="cvs-notice" role="status" aria-label="Thông báo trang tự do">{message}</p>
      <div className="cvs-hintrow">
        <p className="cvs-hint">Bấm đúp vào chữ để sửa. Kéo để di chuyển, kéo góc để đổi cỡ. Shift+bấm hoặc kéo trên nền để chọn nhiều.</p>
        <button ref={keysBtnRef} type="button" className="cvs-keys-btn" onKeyDown={(event) => { if (event.key === "Escape" && showKeys) { event.stopPropagation(); closeKeys(); } }} aria-expanded={showKeys} aria-controls={`cvs-keys-${slide.slide_id}`} onClick={() => setShowKeys((v) => !v)}>Phím tắt</button>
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
            <table>
              <tbody>
                {SHORTCUTS.map(([keys, what]) => <tr key={keys}><th scope="row"><kbd>{keys}</kbd></th><td>{what}</td></tr>)}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
