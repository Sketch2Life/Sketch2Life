// Pure edits of the drawing-step layer (FEAT-113 amendment 6). A stroke is addressed by "step:index".
import type { DrawingLayer, DrawingStep } from "./guideApi";

export const MIN_STEPS = 8;
export const MAX_STEPS = 14;
export const MAX_STROKES_PER_STEP = 12;
export const MAX_WORDS = 12;

export const keyOf = (step: number, stroke: number) => `${step}:${stroke}`;
const parse = (key: string): [number, number] => { const [a, b] = key.split(":").map(Number); return [a, b]; };

/** Remove the selected strokes from every step and return them (in step order) with the rest. */
function take(layer: DrawingLayer, selected: ReadonlySet<string>) {
  const taken: DrawingStep["strokes"] = [];
  const steps = layer.steps.map((step, si) => ({
    ...step,
    strokes: step.strokes.filter((stroke, ki) => { if (selected.has(keyOf(si, ki))) { taken.push(stroke); return false; } return true; }),
  }));
  return { taken, steps };
}
const dropEmpty = (steps: DrawingStep[]) => steps.filter((step) => step.strokes.length > 0);

export function moveStrokes(layer: DrawingLayer, selected: ReadonlySet<string>, target: number): DrawingLayer {
  if (!selected.size || target < 0 || target >= layer.steps.length) return layer;
  const { taken, steps } = take(layer, selected);
  steps[target] = { ...steps[target], strokes: [...steps[target].strokes, ...taken] };
  return { steps: dropEmpty(steps) };
}

export function splitToNewStep(layer: DrawingLayer, selected: ReadonlySet<string>, after: number): DrawingLayer {
  if (!selected.size || layer.steps.length >= MAX_STEPS) return layer;
  const { taken, steps } = take(layer, selected);
  const anchor = layer.steps[after];
  const kept = dropEmpty(steps);
  const at = anchor ? Math.min(kept.indexOf(steps[after]) + 1 || kept.length, kept.length) : kept.length;
  kept.splice(at, 0, { part: "", text: "", strokes: taken });
  return { steps: kept };
}

export function deleteStrokes(layer: DrawingLayer, selected: ReadonlySet<string>): DrawingLayer {
  if (!selected.size) return layer;
  return { steps: dropEmpty(take(layer, selected).steps) };
}

export function mergeIntoPrevious(layer: DrawingLayer, index: number): DrawingLayer {
  if (index <= 0 || index >= layer.steps.length) return layer;
  const steps = layer.steps.slice();
  const [gone] = steps.splice(index, 1);
  steps[index - 1] = { ...steps[index - 1], strokes: [...steps[index - 1].strokes, ...gone.strokes] };
  return { steps };
}

export function swapSteps(layer: DrawingLayer, index: number, other: number): DrawingLayer {
  if (other < 0 || other >= layer.steps.length || index < 0 || index >= layer.steps.length) return layer;
  const steps = layer.steps.slice();
  [steps[index], steps[other]] = [steps[other], steps[index]];
  return { steps };
}

export function setStepText(layer: DrawingLayer, index: number, patch: Partial<Pick<DrawingStep, "part" | "text">>): DrawingLayer {
  return { steps: layer.steps.map((step, i) => (i === index ? { ...step, ...patch } : step)) };
}

/** Strokes of step ``index`` whose ends touch a stroke of the same step (a group a teacher can pick with a double tap). */
export function connectedGroup(layer: DrawingLayer, step: number, stroke: number, near = 2.1): Set<string> {
  const strokes = layer.steps[step]?.strokes ?? [];
  const ends = (s: DrawingStep["strokes"][number]) => [s[0], s[s.length - 1]];
  const close = (a: number[], b: number[]) => Math.hypot(a[0] - b[0], a[1] - b[1]) <= near;
  const seen = new Set([stroke]);
  const queue = [stroke];
  while (queue.length) {
    const current = queue.pop() as number;
    strokes.forEach((other, i) => {
      if (!seen.has(i) && ends(strokes[current]).some((a) => ends(other).some((b) => close(a, b)))) { seen.add(i); queue.push(i); }
    });
  }
  return new Set([...seen].map((i) => keyOf(step, i)));
}

export function inBox(layer: DrawingLayer, box: { x0: number; y0: number; x1: number; y1: number }): Set<string> {
  const [x0, x1] = [Math.min(box.x0, box.x1), Math.max(box.x0, box.x1)];
  const [y0, y1] = [Math.min(box.y0, box.y1), Math.max(box.y0, box.y1)];
  const found = new Set<string>();
  layer.steps.forEach((step, si) => step.strokes.forEach((stroke, ki) => {
    const cx = stroke.reduce((a, p) => a + p[0], 0) / stroke.length;
    const cy = stroke.reduce((a, p) => a + p[1], 0) / stroke.length;
    if (cx >= x0 && cx <= x1 && cy >= y0 && cy <= y1) found.add(keyOf(si, ki));
  }));
  return found;
}

export function drawingWarnings(layer: DrawingLayer, current: number): string[] {
  const out: string[] = [];
  if (layer.steps.length < MIN_STEPS) out.push(`Cần ít nhất ${MIN_STEPS} bước vẽ cho bé 3–6 tuổi (hiện ${layer.steps.length}).`);
  const step = layer.steps[current];
  if (step) {
    if (step.strokes.length > MAX_STROKES_PER_STEP) out.push(`Bước này có nhiều nét (${step.strokes.length}), nên tách nhỏ.`);
    if (step.text.trim().split(/\s+/).filter(Boolean).length > MAX_WORDS) out.push(`Lời hướng dẫn dài hơn ${MAX_WORDS} từ.`);
  }
  return out;
}
