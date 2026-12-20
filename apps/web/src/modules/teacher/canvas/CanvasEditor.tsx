import { useEffect, useMemo, useRef, useState } from "react";
import { Layer, Line, Rect, Transformer } from "react-konva";
import type Konva from "konva";
import { CanvasStage, type CanvasStageProps } from "./CanvasStage";
import { clampBox, duplicateElement, removeElement, reorder, snapBox, updateElement } from "./canvasModel";
import { MAX_ELEMENTS, STAGE_H, STAGE_W, type CanvasBlock, type CanvasElement } from "./canvasTypes";
import { useCanvasKeys } from "./useCanvasKeys";

export interface CanvasEditorProps {
  canvas: CanvasBlock;
  occurrenceId: string;
  width: number;
  onChange: (next: CanvasBlock, mergeKey?: string) => void;
  selectedId: string | null;
  onSelect: (id: string | null) => void;
  renderWidget?: CanvasStageProps["renderWidget"];
  onEditText: (id: string) => void;
  /** Visible message, e.g. when the 60-element limit refuses a copy. */
  onNotice?: (message: string) => void;
  /** While the page is busy: no drag, resize or rotate, and a drop that was already under way goes back. */
  disabled?: boolean;
}

interface Guides { vertical: number[]; horizontal: number[] }
const NO_GUIDES: Guides = { vertical: [], horizontal: [] };
const KEEP_RATIO = new Set<CanvasElement["type"]>(["IMAGE", "WIDGET", "VIDEO"]);
const HIT_FILL = "rgba(0,0,0,0.005)";
const FULL_MESSAGE = `Bài đã đủ ${MAX_ELEMENTS} phần tử, hãy xoá bớt trước khi thêm.`;

const isFull = (error: unknown) => error instanceof Error && error.message === "CANVAS_FULL";
const EDIT_CSS = ".cvs [data-widget]{pointer-events:none}";
type Preview = { id: string; box: { x: number; y: number; w: number; h: number; rotation: number } };
const finite = (v: number, fallback: number) => (Number.isFinite(v) ? v : fallback);
const others = (canvas: CanvasBlock, id: string) => canvas.elements.filter((e) => e.id !== id).map(({ x, y, w, h }) => ({ x, y, w, h }));

/**
 * Selection, drag, resize, rotate and snap for a canvas slide.
 * Each element (widgets too) has an invisible Konva hit rectangle, centre-positioned like the drawn group, that
 * carries the pointer handlers and the Transformer, so click order follows array order. Widgets are HTML above
 * the stage; a scoped style turns their pointer events off while editing so the hit rectangles receive them.
 * While dragging or transforming, a local preview box is drawn by the stage; onChange fires only at the end.
 */
export function CanvasEditor({ canvas, occurrenceId, width, onChange, selectedId, onSelect, renderWidget, onEditText, onNotice, disabled = false }: CanvasEditorProps) {
  const scale = width / STAGE_W;
  const height = (width * STAGE_H) / STAGE_W;
  const [guides, setGuidesState] = useState<Guides>(NO_GUIDES);
  const [preview, setPreview] = useState<Preview | null>(null);
  const setGuides = (next: Guides) => setGuidesState((cur) => (JSON.stringify(cur) === JSON.stringify(next) ? cur : next));
  const rootRef = useRef<HTMLDivElement>(null);
  const shown = useMemo<CanvasBlock>(() => {
    if (!preview) return canvas;
    const box = clampBox(preview.box);
    return { ...canvas, elements: canvas.elements.map((e) => (e.id === preview.id ? ({ ...e, ...box } as CanvasElement) : e)) };
  }, [canvas, preview]);
  const trRef = useRef<Konva.Transformer>(null);
  const hitRefs = useRef<Record<string, Konva.Rect | null>>({});
  const selected = useMemo(() => canvas.elements.find((e) => e.id === selectedId) ?? null, [canvas, selectedId]);

  useEffect(() => {
    const tr = trRef.current;
    if (!tr) return;
    const node = selected ? hitRefs.current[selected.id] : null;
    tr.nodes(node ? [node] : []);
    tr.getLayer()?.batchDraw();
  }, [selected, canvas]);

  const commit = (id: string, box: { x: number; y: number; w: number; h: number; rotation: number }, key: string) => {
    const clamped = clampBox(box);
    onChange(updateElement(canvas, id, clamped), key);
    return clamped;
  };
  /** Put the hit node on a box: a committed value equal to the old prop is not re-applied by React. */
  const place = (node: Konva.Node, box: { x: number; y: number; w: number; h: number; rotation: number }) => {
    node.position({ x: box.x + box.w / 2, y: box.y + box.h / 2 });
    node.rotation(box.rotation);
  };

  /** Konva node centre -> element top-left (the stage draws groups about their centre). */
  const topLeft = (el: CanvasElement, node: Konva.Node) => ({ x: finite(node.x(), el.x + el.w / 2) - el.w / 2, y: finite(node.y(), el.y + el.h / 2) - el.h / 2 });

  const dragBox = (el: CanvasElement, node: Konva.Node) => {
    const p = topLeft(el, node);
    const snap = snapBox({ ...p, w: el.w, h: el.h }, others(canvas, el.id));
    return { snap, box: { x: snap.x, y: snap.y, w: el.w, h: el.h, rotation: el.rotation } };
  };
  const dragMove = (el: CanvasElement) => (e: { target: Konva.Node }) => {
    if (disabled) return;
    const { snap, box } = dragBox(el, e.target);
    setGuides(snap.guides);
    setPreview({ id: el.id, box });
  };
  const dragEnd = (el: CanvasElement) => (e: { target: Konva.Node }) => {
    setGuides(NO_GUIDES);
    setPreview(null);
    if (disabled) { place(e.target, el); return; }
    const { box } = dragBox(el, e.target);
    // A snapped or clamped drop can equal the old x/y prop, which React then does not re-apply: move the hit node by hand.
    place(e.target, commit(el.id, box, `move:${el.id}`));
  };
  /** Scale is folded into size (absolute, so a flip cannot make it negative); the centre is the pivot. */
  const scaledBox = (el: CanvasElement, node: Konva.Node) => {
    const w = el.w * Math.abs(finite(node.scaleX(), 1));
    const h = el.h * Math.abs(finite(node.scaleY(), 1));
    const cx = finite(node.x(), el.x + el.w / 2);
    const cy = finite(node.y(), el.y + el.h / 2);
    return { x: cx - w / 2, y: cy - h / 2, w, h, rotation: finite(node.rotation(), el.rotation) };
  };
  const transforming = (el: CanvasElement) => (e: { target: Konva.Node }) => { if (!disabled) setPreview({ id: el.id, box: scaledBox(el, e.target) }); };
  const transformEnd = (el: CanvasElement) => (e: { target: Konva.Node }) => {
    const box = scaledBox(el, e.target);
    e.target.scaleX(1);
    e.target.scaleY(1);
    setPreview(null);
    // A clamped size or a normalised rotation can equal the old props: put the node on what was committed.
    place(e.target, disabled ? el : commit(el.id, box, `resize:${el.id}`));
  };

  const duplicate = () => {
    if (!selected) return;
    try {
      const result = duplicateElement(canvas, selected.id);
      onChange(result.canvas);
      onSelect(result.id);
    } catch (error) {
      if (!isFull(error)) throw error;
      onNotice?.(FULL_MESSAGE);
    }
  };

  const onKeyDown = useCanvasKeys({
    enabled: selected !== null && !disabled,
    onDelete: () => { if (selected) { onChange(removeElement(canvas, selected.id)); onSelect(null); } },
    onNudge: (dx, dy) => { if (selected) commit(selected.id, { x: selected.x + dx, y: selected.y + dy, w: selected.w, h: selected.h, rotation: selected.rotation }, `nudge:${selected.id}`); },
    onDuplicate: duplicate,
    onDeselect: () => onSelect(null),
    onReorder: (to) => { if (selected) onChange(reorder(canvas, selected.id, to)); },
  });

  return (
    <div
      ref={rootRef}
      tabIndex={0}
      className="cvs"
      onKeyDown={onKeyDown}
      onPointerDown={(e) => { const t = e.target as HTMLElement; if (!/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName)) rootRef.current?.focus({ preventScroll: true }); }}
      style={{ position: "relative", width, height, outline: "none" }}
    >
      <style>{EDIT_CSS}</style>
      <CanvasStage canvas={shown} occurrenceId={occurrenceId} width={width} selectedId={selected?.id} renderWidget={renderWidget}>
        <Layer>
          <Rect id="canvas-bg" x={0} y={0} width={STAGE_W} height={STAGE_H} fill={HIT_FILL} onClick={() => onSelect(null)} onTap={() => onSelect(null)} />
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
              draggable={!disabled}
              onClick={() => onSelect(el.id)}
              onTap={() => onSelect(el.id)}
              onDragStart={() => onSelect(el.id)}
              onDragMove={dragMove(el)}
              onDragEnd={dragEnd(el)}
              onTransform={transforming(el)}
              onTransformEnd={transformEnd(el)}
              onDblClick={() => { if (el.type === "TEXT") onEditText(el.id); }}
              onDblTap={() => { if (el.type === "TEXT") onEditText(el.id); }}
            />
          ))}
          {guides.vertical.map((x) => <Line key={`v${x}`} points={[x, 0, x, STAGE_H]} stroke="#EC4899" strokeWidth={1 / scale} listening={false} />)}
          {guides.horizontal.map((y) => <Line key={`h${y}`} points={[0, y, STAGE_W, y]} stroke="#EC4899" strokeWidth={1 / scale} listening={false} />)}
          <Transformer
            ref={trRef}
            rotateEnabled={!disabled}
            resizeEnabled={!disabled}
            keepRatio={selected ? KEEP_RATIO.has(selected.type) : false}
            ignoreStroke
            flipEnabled={false}
            boundBoxFunc={(oldBox, newBox) => (Math.abs(newBox.width) < 8 * scale || Math.abs(newBox.height) < 8 * scale ? oldBox : newBox)}
          />
        </Layer>
      </CanvasStage>
    </div>
  );
}
