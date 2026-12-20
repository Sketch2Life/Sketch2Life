import { useEffect, useMemo, useRef, useState } from "react";
import type { PointerEvent as ReactPointerEvent } from "react";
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
}

interface Guides { vertical: number[]; horizontal: number[] }
const NO_GUIDES: Guides = { vertical: [], horizontal: [] };
const KEEP_RATIO = new Set<CanvasElement["type"]>(["IMAGE", "WIDGET", "VIDEO"]);
const HIT_FILL = "rgba(0,0,0,0.005)";
const FULL_MESSAGE = `Bài đã đủ ${MAX_ELEMENTS} phần tử, hãy xoá bớt trước khi thêm.`;

const finite = (v: number, fallback: number) => (Number.isFinite(v) ? v : fallback);
const others = (canvas: CanvasBlock, id: string) => canvas.elements.filter((e) => e.id !== id).map(({ x, y, w, h }) => ({ x, y, w, h }));

/**
 * Selection, drag, resize, rotate and snap for a canvas slide.
 * Each element has an invisible Konva hit rectangle (centre-positioned like the drawn group) that carries the
 * pointer handlers and the Transformer. Widgets are HTML above the stage, so they also get a transparent HTML
 * frame that selects them on click and drags them with the pointer; their resize/rotate handles come from the
 * hit rectangle's Transformer.
 */
export function CanvasEditor({ canvas, occurrenceId, width, onChange, selectedId, onSelect, renderWidget, onEditText, onNotice }: CanvasEditorProps) {
  const scale = width / STAGE_W;
  const height = (width * STAGE_H) / STAGE_W;
  const [guides, setGuides] = useState<Guides>(NO_GUIDES);
  const rootRef = useRef<HTMLDivElement>(null);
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
  };

  /** Konva node centre -> element top-left (the stage draws groups about their centre). */
  const topLeft = (el: CanvasElement, node: Konva.Node) => ({ x: finite(node.x(), el.x + el.w / 2) - el.w / 2, y: finite(node.y(), el.y + el.h / 2) - el.h / 2 });

  const dragMove = (el: CanvasElement) => (e: { target: Konva.Node }) => {
    const p = topLeft(el, e.target);
    const snap = snapBox({ ...p, w: el.w, h: el.h }, others(canvas, el.id));
    setGuides(snap.guides);
  };
  const dragEnd = (el: CanvasElement) => (e: { target: Konva.Node }) => {
    const p = topLeft(el, e.target);
    const snap = snapBox({ ...p, w: el.w, h: el.h }, others(canvas, el.id));
    setGuides(NO_GUIDES);
    commit(el.id, { x: snap.x, y: snap.y, w: el.w, h: el.h, rotation: el.rotation }, `move:${el.id}`);
  };
  const transformEnd = (el: CanvasElement) => (e: { target: Konva.Node }) => {
    const node = e.target;
    const w = el.w * finite(node.scaleX(), 1);
    const h = el.h * finite(node.scaleY(), 1);
    node.scaleX(1);
    node.scaleY(1);
    const cx = finite(node.x(), el.x + el.w / 2);
    const cy = finite(node.y(), el.y + el.h / 2);
    commit(el.id, { x: cx - w / 2, y: cy - h / 2, w, h, rotation: finite(node.rotation(), el.rotation) }, `resize:${el.id}`);
  };

  const duplicate = () => {
    if (!selected) return;
    try {
      const result = duplicateElement(canvas, selected.id);
      onChange(result.canvas);
      onSelect(result.id);
    } catch {
      onNotice?.(FULL_MESSAGE);
    }
  };

  const onKeyDown = useCanvasKeys({
    enabled: selected !== null,
    onDelete: () => { if (selected) { onChange(removeElement(canvas, selected.id)); onSelect(null); } },
    onNudge: (dx, dy) => { if (selected) commit(selected.id, { x: selected.x + dx, y: selected.y + dy, w: selected.w, h: selected.h, rotation: selected.rotation }, `nudge:${selected.id}`); },
    onDuplicate: duplicate,
    onDeselect: () => onSelect(null),
    onReorder: (to) => { if (selected) onChange(reorder(canvas, selected.id, to)); },
  });

  /** Pointer drag for HTML widget frames. */
  const startWidgetDrag = (el: CanvasElement) => (event: ReactPointerEvent<HTMLDivElement>) => {
    onSelect(el.id);
    rootRef.current?.focus();
    const startX = event.clientX, startY = event.clientY;
    let moved = false;
    const move = (e: PointerEvent) => {
      const dx = (e.clientX - startX) / scale, dy = (e.clientY - startY) / scale;
      if (!moved && Math.hypot(dx, dy) < 3) return;
      moved = true;
      const snap = snapBox({ x: el.x + dx, y: el.y + dy, w: el.w, h: el.h }, others(canvas, el.id));
      setGuides(snap.guides);
    };
    const up = (e: PointerEvent) => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
      setGuides(NO_GUIDES);
      if (!moved) return;
      const snap = snapBox({ x: el.x + (e.clientX - startX) / scale, y: el.y + (e.clientY - startY) / scale, w: el.w, h: el.h }, others(canvas, el.id));
      commit(el.id, { x: snap.x, y: snap.y, w: el.w, h: el.h, rotation: el.rotation }, `move:${el.id}`);
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  };

  const widgetFrames = renderWidget ? canvas.elements.filter((e) => e.type === "WIDGET") : [];

  return (
    <div
      ref={rootRef}
      tabIndex={0}
      className="cvs"
      onKeyDown={onKeyDown}
      onPointerDown={(e) => { const t = e.target as HTMLElement; if (!/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName)) rootRef.current?.focus({ preventScroll: true }); }}
      style={{ position: "relative", width, height, outline: "none" }}
    >
      <CanvasStage canvas={canvas} occurrenceId={occurrenceId} width={width} selectedId={selected?.id} renderWidget={renderWidget}>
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
              draggable
              onClick={() => onSelect(el.id)}
              onTap={() => onSelect(el.id)}
              onDragStart={() => onSelect(el.id)}
              onDragMove={dragMove(el)}
              onDragEnd={dragEnd(el)}
              onTransformEnd={transformEnd(el)}
              onDblClick={() => { if (el.type === "TEXT") onEditText(el.id); }}
              onDblTap={() => { if (el.type === "TEXT") onEditText(el.id); }}
            />
          ))}
          {guides.vertical.map((x) => <Line key={`v${x}`} points={[x, 0, x, STAGE_H]} stroke="#EC4899" strokeWidth={1 / scale} listening={false} />)}
          {guides.horizontal.map((y) => <Line key={`h${y}`} points={[0, y, STAGE_W, y]} stroke="#EC4899" strokeWidth={1 / scale} listening={false} />)}
          <Transformer
            ref={trRef}
            rotateEnabled
            keepRatio={selected ? KEEP_RATIO.has(selected.type) : false}
            ignoreStroke
            boundBoxFunc={(oldBox, newBox) => (Math.abs(newBox.width) < 8 * scale || Math.abs(newBox.height) < 8 * scale ? oldBox : newBox)}
          />
        </Layer>
      </CanvasStage>
      {widgetFrames.map((el) => (
        <div
          key={el.id}
          data-widget-frame={el.id}
          onClick={() => onSelect(el.id)}
          onPointerDown={startWidgetDrag(el)}
          style={{ position: "absolute", left: el.x * scale, top: el.y * scale, width: el.w * scale, height: el.h * scale, transform: `rotate(${el.rotation}deg)`, cursor: "move", background: "transparent", touchAction: "none" }}
        />
      ))}
    </div>
  );
}
