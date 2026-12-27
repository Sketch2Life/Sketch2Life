// How the rings on a step picture look and when they show (FEAT-113 amendment 7). The child's popup in the mobile app follows
// the same rules (apps/ui-mobile/src/parent/domain/ringStyle.ts); both have the same test cases, so the preview a teacher
// sees is the lesson a child gets.
import type { Box, Mark, RingColorName } from "./guideApi";

export const RING_COLORS = {
  orange: "#F29A1F", blue: "#2B7DE9", green: "#2FA84F", pink: "#E84393", purple: "#8E44AD", red: "#E63946",
} as const;
export type RingColor = RingColorName;
export const RING_ORDER: RingColor[] = ["orange", "blue", "green", "pink", "purple", "red"];
export const RING_NAMES: Record<RingColor, string> = { orange: "Cam", blue: "Xanh dương", green: "Xanh lá", pink: "Hồng", purple: "Tím", red: "Đỏ" };
export const WHOLE: Box = { x: 0, y: 0, w: 1, h: 1 };

/** Marks that share a label (the two ears) are one part: one colour, one number, told once. */
export const labelsOf = (marks: readonly Mark[]) => Array.from(new Set(marks.map((mark) => mark.label)));

/** The colour a teacher chose, else the colour of the part's place in the order. */
export function ringColor(mark: Mark, marks: readonly Mark[]): string {
  const place = Math.max(0, labelsOf(marks).indexOf(mark.label));
  return RING_COLORS[mark.color ?? RING_ORDER[place % RING_ORDER.length]];
}

/**
 * Which rings show. Before the voice starts every ring shows, numbered. While the voice tells the parts one by one, only the
 * ring of the part being told shows. When a part has been told its ring goes out, and when all are told none shows.
 */
export function visibleMarks(marks: readonly Mark[], active: string | null, told: boolean): Mark[] {
  if (told) return [];
  return active ? marks.filter((mark) => mark.label === active) : [...marks];
}

/** The smallest box holding the marks, with room around it so the part is seen among its surroundings. */
export function aroundBox(marks: readonly Mark[]): Box {
  const x0 = Math.min(...marks.map((mark) => mark.x));
  const y0 = Math.min(...marks.map((mark) => mark.y));
  const x1 = Math.max(...marks.map((mark) => mark.x + mark.w));
  const y1 = Math.max(...marks.map((mark) => mark.y + mark.h));
  const w = Math.min(Math.max((x1 - x0) * 1.5, 0.28), 1);
  const h = Math.min(Math.max((y1 - y0) * 1.5, 0.28), 1);
  return { x: Math.min(Math.max((x0 + x1) / 2 - w / 2, 0), 1 - w), y: Math.min(Math.max((y0 + y1) / 2 - h / 2, 0), 1 - h), w, h };
}

/** Where the picture looks: the part being told, else the whole picture when several parts will be told, else its own zoom. */
export function cameraView(marks: readonly Mark[], focus: Box | null | undefined, active: string | null): Box {
  const shown = active ? marks.filter((mark) => mark.label === active) : [];
  if (shown.length) return aroundBox(shown);
  return labelsOf(marks).length > 1 ? WHOLE : focus ?? WHOLE;
}
