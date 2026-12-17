// How the rings on a step picture look and when they show (FEAT-113 amendment 7). The teacher's preview in the web app follows the
// same rules (apps/web/src/shared/guides/guideRings.ts); both have the same test cases, so what a teacher previews is what a child gets.
import type { GuidePhotoBoxV1, GuidePhotoMarkV1 } from './svgGuide';

export const RING_COLORS = {
  orange: '#F29A1F', blue: '#2B7DE9', green: '#2FA84F', pink: '#E84393', purple: '#8E44AD', red: '#E63946',
} as const;
export type RingColor = keyof typeof RING_COLORS;
export const RING_ORDER: ReadonlyArray<RingColor> = ['orange', 'blue', 'green', 'pink', 'purple', 'red'];
export const WHOLE: GuidePhotoBoxV1 = { x: 0, y: 0, w: 1, h: 1 };

type Marks = ReadonlyArray<GuidePhotoMarkV1>;

/** Marks that share a label (the two ears) are one part: one colour, one number, told once. */
export const labelsOf = (marks: Marks): string[] => Array.from(new Set(marks.map((mark) => mark.label)));

/** The colour a teacher chose, else the colour of the part's place in the order. */
export function ringColor(mark: GuidePhotoMarkV1, marks: Marks): string {
  const place = Math.max(0, labelsOf(marks).indexOf(mark.label));
  return RING_COLORS[mark.color ?? RING_ORDER[place % RING_ORDER.length]];
}

/** Every ring before the voice; only the told part during it; none once every part has been told. */
export function visibleMarks(marks: Marks, active: string | null, told: boolean): GuidePhotoMarkV1[] {
  if (told) return [];
  return active ? marks.filter((mark) => mark.label === active) : [...marks];
}

/** The smallest box holding the marks, with room around it so the part is seen among its surroundings. */
export function aroundBox(marks: Marks): GuidePhotoBoxV1 {
  const x0 = Math.min(...marks.map((mark) => mark.x));
  const y0 = Math.min(...marks.map((mark) => mark.y));
  const x1 = Math.max(...marks.map((mark) => mark.x + mark.w));
  const y1 = Math.max(...marks.map((mark) => mark.y + mark.h));
  const w = Math.min(Math.max((x1 - x0) * 1.5, 0.28), 1);
  const h = Math.min(Math.max((y1 - y0) * 1.5, 0.28), 1);
  return { x: Math.min(Math.max((x0 + x1) / 2 - w / 2, 0), 1 - w), y: Math.min(Math.max((y0 + y1) / 2 - h / 2, 0), 1 - h), w, h };
}

/** Where the picture looks: the part being told, else the whole picture when several parts will be told, else its own zoom. */
export function cameraView(marks: Marks, focus: GuidePhotoBoxV1 | null | undefined, active: string | null): GuidePhotoBoxV1 {
  const shown = active ? marks.filter((mark) => mark.label === active) : [];
  if (shown.length) return aroundBox(shown);
  return labelsOf(marks).length > 1 ? WHOLE : focus ?? WHOLE;
}
