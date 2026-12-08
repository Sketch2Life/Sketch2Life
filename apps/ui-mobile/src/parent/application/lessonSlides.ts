/**
 * FEAT-117: a lesson shown as slides in the Parent app. The slides are made only from the lesson's own fields; nothing
 * is invented. When a stroke guide exists for the lesson's drawing subject, each drawing slide shows the strokes up to
 * its step.
 */
import type { Activity, LessonDetail } from '../domain/types';

export type LessonSlide =
  | Readonly<{ kind: 'overview'; title: string; topic: string; subject: string; objectives: string[] }>
  | Readonly<{ kind: 'drawing'; number: number; count: number; text: string; stageIndex: number | null }>
  | Readonly<{ kind: 'talk'; title: string; body: string }>
  | Readonly<{ kind: 'activity'; number: number; count: number; activity: Activity }>;

const STEP_LABEL = /(?=(?:^|\s)(?:bước|step)\s*\d+\s*[:.)\-–])/iu;
const STEP_PREFIX = /^(?:(?:bước|step)\s*)?\d+\s*[:.)\-–、：]\s*/iu;
const BULLET_PREFIX = /^[-*•]\s+/u;

/**
 * Splits the lesson's drawing steps. Teachers write them as "Bước 1: … Bước 2: …" on one line, as numbered lines, or as
 * plain lines; all three are read. Returns [] when there is no text.
 */
export function splitDrawingSteps(value: string | null | undefined): string[] {
  const text = value?.trim() ?? '';
  if (!text) return [];
  const labelled = text.split(STEP_LABEL).map((part) => part.trim()).filter(Boolean);
  const parts = labelled.length > 1
    ? labelled
    : text.split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
  return parts
    .map((part) => part.replace(STEP_PREFIX, '').replace(BULLET_PREFIX, '').trim())
    .filter(Boolean);
}

/** Which guide stage a drawing slide shows: the first slide the first stage, the last slide the finished drawing. */
export function stageForStep(stepIndex: number, stepCount: number, stageCount: number): number | null {
  if (stageCount <= 0 || stepCount <= 0) return null;
  if (stepCount === 1) return stageCount - 1;
  return Math.round((Math.min(Math.max(stepIndex, 0), stepCount - 1) * (stageCount - 1)) / (stepCount - 1));
}

/**
 * The slides, in order: overview, drawing steps, conversation hints, story direction, activities.
 * `guideStages` are the instructions of the stroke guide's stages, or null when there is no guide.
 */
export function buildLessonSlides(lesson: LessonDetail, guideStages: readonly string[] | null): LessonSlide[] {
  const slides: LessonSlide[] = [{
    kind: 'overview',
    title: lesson.title.trim(),
    topic: lesson.topic.trim(),
    subject: lesson.drawing_subject.trim(),
    objectives: lesson.objectives.map((item) => item.trim()).filter(Boolean),
  }];

  const steps = splitDrawingSteps(lesson.drawing_steps_text);
  const stageCount = guideStages?.length ?? 0;
  // With no written steps, the guide's own stage instructions are the steps.
  const drawingTexts = steps.length ? steps : (guideStages ?? []).map((item) => item.trim()).filter(Boolean);
  drawingTexts.forEach((text, index) => {
    slides.push({
      kind: 'drawing',
      number: index + 1,
      count: drawingTexts.length,
      text,
      stageIndex: stageForStep(index, drawingTexts.length, stageCount),
    });
  });

  if (lesson.subject_learning_notes.trim()) {
    slides.push({ kind: 'talk', title: 'Trò chuyện cùng bé', body: lesson.subject_learning_notes.trim() });
  }
  if (lesson.script_following_allowed && lesson.script_direction?.trim()) {
    slides.push({ kind: 'talk', title: 'Gợi ý kể chuyện', body: lesson.script_direction.trim() });
  }
  lesson.activities.forEach((activity, index) => {
    slides.push({ kind: 'activity', number: index + 1, count: lesson.activities.length, activity });
  });
  return slides;
}
