import { useRef, useState, type PointerEvent } from "react";
import { Play, Undo2 } from "lucide-react";
import { Button, FormField } from "../ui";
import { guideApi, type DrawingLayer, type GuideDoc } from "./guideApi";
import {
  MAX_STEPS, connectedGroup, deleteStrokes, drawingWarnings, inBox, keyOf, mergeIntoPrevious, moveStrokes, setStepText,
  splitToNewStep, swapSteps,
} from "./guideDrawingLogic";

interface Props { doc: GuideDoc; onChange: (next: GuideDoc) => void; onError: (text: string) => void; busy: boolean }
type Box = { x0: number; y0: number; x1: number; y1: number };

const pathOf = (points: number[][]) => points.map(([x, y], i) => `${i ? "L" : "M"}${x} ${y}`).join(" ");

/** Split the picture's strokes into drawing steps: move, split, delete and merge strokes, name each step, watch it draw. */
export function GuideDrawingEditor({ doc, onChange, onError, busy }: Props) {
  const layer = doc.drawing;
  const [current, setCurrent] = useState(0);
  const [selected, setSelected] = useState<ReadonlySet<string>>(new Set());
  const [box, setBox] = useState<Box | null>(null);
  const [history, setHistory] = useState<DrawingLayer[]>([]);
  const [play, setPlay] = useState(0);
  const [loading, setLoading] = useState(false);
  const svg = useRef<SVGSVGElement>(null);

  const apply = (next: DrawingLayer) => {
    if (!layer || next === layer) return;
    setHistory((h) => [...h.slice(-40), layer]);
    onChange({ ...doc, drawing: next });
    setSelected(new Set());
    setCurrent((c) => Math.min(c, next.steps.length - 1));
  };
  const editText = (patch: { part?: string; text?: string }) => layer && onChange({ ...doc, drawing: setStepText(layer, current, patch) });
  const start = async () => {
    setLoading(true);
    try {
      const draft = await guideApi.drawingDraft(doc.subject_id);
      if (!draft.steps.length) { onError("Chủ đề này chưa có bản tự động."); return; }
      onChange({ ...doc, drawing: draft }); setCurrent(0); setHistory([]);
    } catch (cause) { onError(cause instanceof Error ? cause.message : "Không tải được bản tự động."); }
    finally { setLoading(false); }
  };
  const undo = () => {
    const previous = history[history.length - 1];
    if (!previous) return;
    setHistory(history.slice(0, -1)); onChange({ ...doc, drawing: previous }); setSelected(new Set());
    setCurrent((c) => Math.min(c, previous.steps.length - 1));
  };
  const drop = () => {
    if (!window.confirm("Bỏ các bước vẽ đã chỉnh và dùng nét gốc của hệ thống?")) return;
    const { drawing: _gone, ...rest } = doc;
    onChange(rest as GuideDoc); setHistory([]); setSelected(new Set());
  };

  if (!layer) {
    return (
      <section className="gs-card" aria-label="Chia bước vẽ">
        <header><h3>Chia bước vẽ</h3></header>
        <div className="gs-body">
          <p className="gs-note">Chia nét của hình thành các bước vẽ cho bé: bắt đầu từ bản tự động, rồi kéo nét sang bước khác, tách, gộp hoặc xóa nét thừa.</p>
          <Button variant="primary" onClick={start} disabled={busy || loading}>{loading ? "Đang tải…" : "Bắt đầu từ bản tự động"}</Button>
        </div>
      </section>
    );
  }

  const step = layer.steps[Math.min(current, layer.steps.length - 1)];
  const warnings = drawingWarnings(layer, current);
  const point = (event: PointerEvent) => {
    const rect = svg.current!.getBoundingClientRect();
    return { x: ((event.clientX - rect.left) * 100) / rect.width, y: ((event.clientY - rect.top) * 100) / rect.height };
  };
  const toggle = (key: string) => setSelected((old) => { const next = new Set(old); if (next.has(key)) next.delete(key); else next.add(key); return next; });
  const words = step.text.trim().split(/\s+/).filter(Boolean).length;

  return (
    <section className="gs-card" aria-label="Chia bước vẽ">
      <header>
        <h3>Chia bước vẽ</h3>
        <div className="gs-row">
          <Button size="sm" variant="ghost" iconLeft={<Undo2 size={14} aria-hidden="true" />} onClick={undo} disabled={!history.length}>Hoàn tác</Button>
          <Button size="sm" variant="ghost" onClick={drop} disabled={busy}>Dùng nét gốc</Button>
        </div>
      </header>
      <div className="gs-body">
        <svg ref={svg} viewBox="0 0 100 100" className="gd-stage" role="img" aria-label={`Bước ${current + 1} trên ${layer.steps.length}`}
          onPointerDown={(event) => { if (event.target !== event.currentTarget) return; const p = point(event); setBox({ x0: p.x, y0: p.y, x1: p.x, y1: p.y }); event.currentTarget.setPointerCapture(event.pointerId); }}
          onPointerMove={(event) => { if (box) { const p = point(event); setBox({ ...box, x1: p.x, y1: p.y }); } }}
          onPointerUp={() => {
            if (!box) return;
            const small = Math.abs(box.x1 - box.x0) < 1 && Math.abs(box.y1 - box.y0) < 1;
            setSelected(small ? new Set() : inBox(layer, box)); setBox(null);
          }}>
          {layer.steps.map((item, si) => item.strokes.map((stroke, ki) => {
            const key = keyOf(si, ki);
            const on = selected.has(key);
            const color = on ? "#f59e0b" : si < current ? "#2b2438" : si === current ? "#e63946" : "#d6d0de";
            return (
              <g key={`${si}-${ki}-${si === current ? play : 0}`}>
                <path d={pathOf(stroke)} className={si === current && play ? "gd-line gd-anim" : "gd-line"} stroke={color} pathLength={1}
                  strokeWidth={on || si === current ? 0.9 : 0.75} opacity={si > current ? 0.55 : 1} />
                <path d={pathOf(stroke)} className="gd-hit" onClick={(event) => { event.stopPropagation(); toggle(key); }}
                  onDoubleClick={(event) => { event.stopPropagation(); setSelected(connectedGroup(layer, si, ki)); }} />
              </g>
            );
          }))}
          {box && <rect x={Math.min(box.x0, box.x1)} y={Math.min(box.y0, box.y1)} width={Math.abs(box.x1 - box.x0)} height={Math.abs(box.y1 - box.y0)} className="gd-box" />}
        </svg>
        <p className="gs-note">Bấm một nét để chọn, nhấp đúp để chọn cả cụm nối liền, kéo trên nền trống để chọn nhiều nét. Nét đang chọn màu cam.</p>

        <div className="gd-chips" role="tablist" aria-label="Các bước vẽ">
          {layer.steps.map((item, index) => (
            <button key={index} type="button" role="tab" aria-selected={index === current} className={`gd-chip${index === current ? " is-on" : ""}`}
              onClick={() => { setCurrent(index); setSelected(new Set()); }}>{index + 1}{item.part ? ` ${item.part}` : ""} <small>{item.strokes.length}</small></button>
          ))}
        </div>
        <div className="gs-row">
          <Button size="sm" onClick={() => apply(moveStrokes(layer, selected, current))} disabled={!selected.size}>Chuyển nét chọn vào bước này</Button>
          <Button size="sm" onClick={() => apply(moveStrokes(layer, selected, Math.max(0, current - 1)))} disabled={!selected.size || current === 0}>← Bước trước</Button>
          <Button size="sm" onClick={() => apply(moveStrokes(layer, selected, Math.min(layer.steps.length - 1, current + 1)))} disabled={!selected.size || current >= layer.steps.length - 1}>Bước sau →</Button>
          <Button size="sm" onClick={() => apply(splitToNewStep(layer, selected, current))} disabled={!selected.size || layer.steps.length >= MAX_STEPS}>Tách thành bước mới</Button>
          <Button size="sm" onClick={() => apply(deleteStrokes(layer, selected))} disabled={!selected.size}>Xóa nét chọn</Button>
        </div>
        <div className="gs-row">
          <Button size="sm" variant="ghost" onClick={() => apply(mergeIntoPrevious(layer, current))} disabled={current === 0}>Gộp vào bước trước</Button>
          <Button size="sm" variant="ghost" onClick={() => { apply(swapSteps(layer, current, current - 1)); setCurrent(current - 1); }} disabled={current === 0}>Đẩy bước lên</Button>
          <Button size="sm" variant="ghost" onClick={() => { apply(swapSteps(layer, current, current + 1)); setCurrent(current + 1); }} disabled={current >= layer.steps.length - 1}>Đẩy bước xuống</Button>
          <Button size="sm" variant="ghost" iconLeft={<Play size={14} aria-hidden="true" />} onClick={() => setPlay((n) => n + 1)}>Xem bước này vẽ</Button>
        </div>
        {warnings.length > 0 && <ul className="gs-problem" role="status">{warnings.map((text) => <li key={text}>{text}</li>)}</ul>}
        <FormField label="Tên bộ phận của bước">
          <input className="cozy-input" value={step.part} maxLength={40} placeholder="ví dụ: đầu, hai tai, mắt"
            onChange={(event) => editText({ part: event.target.value })} />
        </FormField>
        <FormField label={`Lời hướng dẫn cho bé (${words}/12 từ)`}>
          <textarea className="cozy-textarea" rows={2} maxLength={120} value={step.text} placeholder="Vẽ hai cái tai nhọn trên đầu."
            onChange={(event) => editText({ text: event.target.value })} />
        </FormField>
      </div>
    </section>
  );
}
