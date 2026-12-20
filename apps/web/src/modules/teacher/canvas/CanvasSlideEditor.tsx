import "./canvas-editor.css";
import { useEffect, useLayoutEffect, useRef, useState, type RefObject } from "react";
import type { SlideBlock } from "../../../shared/slides/slideBlocks";
import { CanvasEditor } from "./CanvasEditor";
import { CanvasStage, type CanvasStageProps } from "./CanvasStage";
import { addElement, duplicateElement, removeElement, reorder, updateElement } from "./canvasModel";
import { MAX_ELEMENTS, STAGE_H, STAGE_W, canvasOf, isCanvasBlock, type CanvasBlock, type CanvasElement, type CanvasText } from "./canvasTypes";
import { SelectionBar } from "./SelectionBar";
import { TextOverlay } from "./TextOverlay";
import { ToolRail } from "./ToolRail";
import { WidgetBody } from "./WidgetLayer";

/**
 * FEAT-120: a free-form slide in the slides page. This module is loaded with React.lazy, so konva is only
 * downloaded when a free slide is shown.
 */

export interface CanvasSlide { slide_id: string; title: string; blocks?: SlideBlock[] }
export type CanvasSlidePatch = { title?: string; blocks?: SlideBlock[] };

const EMPTY: CanvasBlock = { type: "CANVAS", background: "#FFFFFF", elements: [] };
export const CANVAS_FULL_NOTICE = `Slide đã đủ ${MAX_ELEMENTS} phần tử. Hãy xóa bớt trước khi thêm.`;
const isFull = (error: unknown) => error instanceof Error && error.message === "CANVAS_FULL";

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
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const wrapRef = useRef<HTMLDivElement>(null);
  const stageRef = useRef<HTMLDivElement>(null);
  const size = useBoxSize(wrapRef);
  const width = Math.max(240, Math.floor(size.w || 720));
  const scale = width / STAGE_W;

  const full = canvas.elements.length >= MAX_ELEMENTS;
  const selected = canvas.elements.find((el) => el.id === selectedId) ?? null;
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

  const duplicate = (id: string) => {
    try {
      const result = duplicateElement(canvas, id);
      setCanvas(result.canvas);
      setSelectedId(result.id);
    } catch (error) {
      if (!isFull(error)) throw error;
      setNotice(CANVAS_FULL_NOTICE);
    }
  };

  const remove = (id: string) => {
    setEditingId(null);
    setSelectedId(null);
    setCanvas(removeElement(canvas, id));
  };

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
              selectedId={selected?.id ?? null}
              onSelect={(id) => { setSelectedId(id); if (id !== editingId) setEditingId(null); }}
              renderWidget={renderWidget}
              onEditText={(id) => { setSelectedId(id); setEditingId(id); }}
              onNotice={setNotice}
              disabled={disabled}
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
          onDuplicate={() => duplicate(selected.id)}
          onDelete={() => remove(selected.id)}
        />
      )}
      <p className="cvs-notice" role="status" aria-label="Thông báo trang tự do">{message}</p>
      <p className="cvs-hint">Bấm đúp vào chữ để sửa. Kéo để di chuyển, kéo góc để đổi cỡ. Delete để xóa, Ctrl+D để nhân bản, Ctrl+Z để hoàn tác.</p>
    </div>
  );
}
