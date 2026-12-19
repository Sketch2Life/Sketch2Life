// FEAT-118: a lesson as view-only slides made of blocks. The shapes match the web (apps/web/src/shared/slides/slideBlocks.ts).
import type { GuidePhotoMarkV1 } from './svgGuide';

export type LessonSlideLayout = 'TEXT' | 'TITLE' | 'PHOTO_TEXT' | 'OBSERVE' | 'DRAW_STEPS' | 'CLIP' | 'QUESTIONS' | 'VOCAB' | 'SAFETY';
export type LessonSlideBlock =
  | Readonly<{ type: 'TEXT'; text: string }>
  | Readonly<{ type: 'BULLETS'; items: ReadonlyArray<string> }>
  | Readonly<{ type: 'PHOTO'; photo_id: string; aspect?: number; marks?: ReadonlyArray<GuidePhotoMarkV1>; caption?: string; credit?: string }>
  | Readonly<{ type: 'CLIP'; video_id: string; label?: string; credit?: string }>
  | Readonly<{ type: 'DRAW_STEPS'; steps: ReadonlyArray<Readonly<{ text: string; strokes: ReadonlyArray<ReadonlyArray<readonly [number, number]>> }>> }>
  | Readonly<{ type: 'QUESTIONS'; items: ReadonlyArray<Readonly<{ text: string; answer?: string }>> }>
  | Readonly<{ type: 'VOCAB'; items: ReadonlyArray<Readonly<{ term: string; plain: string }>> }>
  | Readonly<{ type: 'SAFETY'; items: ReadonlyArray<string> }>;
export type LessonBlockSlide = Readonly<{ title: string; layout: LessonSlideLayout; blocks: ReadonlyArray<LessonSlideBlock> }>;
export type LessonBlockSlides = Readonly<{ lessonId: string; subjectId: string | null; slides: ReadonlyArray<LessonBlockSlide> }>;

const LAYOUTS = new Set(['TEXT', 'TITLE', 'PHOTO_TEXT', 'OBSERVE', 'DRAW_STEPS', 'CLIP', 'QUESTIONS', 'VOCAB', 'SAFETY']);
const BLOCKS = new Set(['TEXT', 'BULLETS', 'PHOTO', 'CLIP', 'DRAW_STEPS', 'QUESTIONS', 'VOCAB', 'SAFETY']);
const isRecord = (value: unknown): value is Record<string, unknown> => typeof value === 'object' && value !== null && !Array.isArray(value);

/** Reads the server's answer. A block it does not know (a newer server) is skipped, so an older app still shows the rest. */
export function readLessonBlockSlides(value: unknown): LessonBlockSlides | null {
  if (!isRecord(value) || value.contract !== 'ParentLessonSlidesV1' || typeof value.lesson_id !== 'string' || !Array.isArray(value.slides)) return null;
  const slides: LessonBlockSlide[] = [];
  for (const raw of value.slides) {
    if (!isRecord(raw) || typeof raw.title !== 'string' || !Array.isArray(raw.blocks)) return null;
    const blocks = raw.blocks.filter((block): block is LessonSlideBlock => isRecord(block) && typeof block.type === 'string' && BLOCKS.has(block.type));
    slides.push({ title: raw.title, layout: (typeof raw.layout === 'string' && LAYOUTS.has(raw.layout) ? raw.layout : 'TEXT') as LessonSlideLayout, blocks });
  }
  return slides.length ? { lessonId: value.lesson_id, subjectId: typeof value.subject_id === 'string' ? value.subject_id : null, slides } : null;
}
