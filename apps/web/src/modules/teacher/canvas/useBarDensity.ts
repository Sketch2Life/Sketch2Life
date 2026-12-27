/**
 * How much room the editing bars have, from the width of the editor's middle column in px (0 = not measured yet, e.g.
 * jsdom: full): "full" from 960; "compact" from 520 (words beside icons go, the font list narrows); "min" below that:
 * the ContextBar folds its controls behind one "Chỉnh sửa" button. What does not fit the row goes into "⋯" (FitRow).
 */
export type BarDensity = "full" | "compact" | "min";

export function barDensity(width: number): BarDensity {
  if (width <= 0 || width >= 960) return "full";
  return width >= 520 ? "compact" : "min";
}

export const useBarDensity = barDensity;
