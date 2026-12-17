import type { Box } from "./guideApi";

/** Where the picture moves so that the box fills the frame: the first zoom of a step. */
export function zoomTransform(focus: Box): string {
  const scale = Math.min(4, 1 / Math.max(focus.w, focus.h));
  const cx = focus.x + focus.w / 2;
  const cy = focus.y + focus.h / 2;
  const clampTo = (value: number) => Math.min(0, Math.max(1 - scale, value));
  return `translate(${clampTo(0.5 - scale * cx) * 100}%, ${clampTo(0.5 - scale * cy) * 100}%) scale(${scale})`;
}
