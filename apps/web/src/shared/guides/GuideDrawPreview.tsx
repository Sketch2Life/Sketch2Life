import { useEffect, useState } from "react";
import { Pause, Play } from "lucide-react";
import { Button } from "../ui";
import { guideApi, type DrawingLayer, type Polyline } from "./guideApi";

interface Props { subject: string; layer?: DrawingLayer }
interface Shown { part: string; text: string; strokes: Polyline[] }

const STEP_MS = 1200;
const text = (points: [number, number][]) => points.map(([x, y]) => `${x},${y}`).join(" ");
const reduced = () => typeof window !== "undefined" && typeof window.matchMedia === "function" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/** The drawing lesson as the child gets it: the crayon picture faded, the earlier parts in black, the part being drawn in red. Follows the teacher's edits. */
export function GuideDrawPreview({ subject, layer }: Props) {
  const [system, setSystem] = useState<Shown[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [at, setAt] = useState(0);
  const [playing, setPlaying] = useState(false);
  useEffect(() => {
    if (layer) return;
    let alive = true;
    setSystem(null); setFailed(false);
    guideApi.lineart(subject)
      .then((steps) => { if (alive) setSystem(steps.map((step) => ({ part: "", text: "", strokes: step.map((stroke) => stroke.points) }))); })
      .catch(() => { if (alive) setFailed(true); });
    return () => { alive = false; };
  }, [subject, layer]);
  const steps: Shown[] = layer ? layer.steps : system ?? [];
  const count = steps.length;
  useEffect(() => { setAt((value) => Math.min(value, Math.max(0, count - 1))); }, [count]);
  useEffect(() => {
    if (!playing || !count) return;
    if (reduced()) { setPlaying(false); return; }
    const timer = window.setInterval(() => setAt((value) => { if (value >= count - 1) { setPlaying(false); return value; } return value + 1; }), STEP_MS);
    return () => window.clearInterval(timer);
  }, [playing, count]);

  if (failed) return <p className="gs-note" role="status">Chưa tải được nét vẽ của chủ đề này.</p>;
  if (!count) return <p className="gs-note" role="status">Đang tải nét vẽ…</p>;
  const now = steps[Math.min(at, count - 1)];
  const start = () => { if (at >= count - 1) setAt(0); setPlaying((value) => !value); };
  return (
    <div className="gdp">
      <div className="gdp-stage">
        <img className="gdp-photo" src={`/guide-covers/${subject}.jpg`} alt="" draggable={false} />
        <svg viewBox="0 0 100 100" aria-hidden="true" focusable="false">
          {steps.slice(0, at + 1).flatMap((step, si) => step.strokes.map((stroke, ki) => (
            <polyline key={`${si}-${ki}-${si === at ? at : ""}`} points={text(stroke)} pathLength={1} className={`gdp-line${si === at ? " is-new" : ""}`} />
          )))}
        </svg>
      </div>
      <div className="gs-pills" role="tablist" aria-label="Các bước vẽ">
        {steps.map((step, index) => (
          <button key={index} type="button" role="tab" aria-selected={index === at} title={step.part || undefined} className={`gs-pill${index === at ? " is-on" : ""}`}
            onClick={() => { setPlaying(false); setAt(index); }}>{index + 1}</button>
        ))}
      </div>
      <div className="gdp-footer">
        <p className="gdp-text"><strong>Nét vẽ {at + 1}/{count}</strong>{now.part ? <span>{now.part}</span> : null}{now.text ? <small>{now.text}</small> : null}</p>
        <Button size="sm" variant="primary" iconLeft={playing ? <Pause size={16} aria-hidden="true" /> : <Play size={16} aria-hidden="true" />} onClick={start}>{playing ? "Dừng" : "Phát"}</Button>
      </div>
    </div>
  );
}
