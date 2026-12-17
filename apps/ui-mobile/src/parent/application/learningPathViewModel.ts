export type PathLesson = {
  pack_key: string; order: number; title_vi: string; subject_id: string;
  topic_vi: string | null; drawing_subject: string | null;
  lesson_id: string | null; version_id: string | null; available: boolean;
};
export type LearningPath = { revision: string; topics: { topic_key: string; title_vi: string; lessons: PathLesson[] }[] };

const record = (value: unknown): value is Record<string, unknown> => typeof value === 'object' && value !== null && !Array.isArray(value);
const nullableString = (value: unknown): value is string | null => value === null || typeof value === 'string';

export function readLearningPath(value: unknown): LearningPath | null {
  if (!record(value) || typeof value.revision !== 'string' || !Array.isArray(value.topics)) return null;
  for (const topic of value.topics) {
    if (!record(topic) || typeof topic.topic_key !== 'string' || typeof topic.title_vi !== 'string' || !Array.isArray(topic.lessons)) return null;
    for (const lesson of topic.lessons) {
      if (!record(lesson) || typeof lesson.pack_key !== 'string' || !Number.isInteger(lesson.order) || (lesson.order as number) < 1 || typeof lesson.title_vi !== 'string' || typeof lesson.subject_id !== 'string' || !nullableString(lesson.topic_vi) || !nullableString(lesson.drawing_subject) || !nullableString(lesson.lesson_id) || !nullableString(lesson.version_id) || typeof lesson.available !== 'boolean') return null;
      if (lesson.available && (!lesson.lesson_id || !lesson.version_id || !lesson.topic_vi || !lesson.drawing_subject)) return null;
    }
  }
  const path = value as LearningPath;
  return { ...path, topics: path.topics.map((topic) => ({ ...topic, lessons: [...topic.lessons].sort((a, b) => a.order - b.order) })) };
}

export async function loadPathLesson(item: PathLesson, get: (id: string) => Promise<import('../domain/types').LessonDetail>) {
  if (!item.available || !item.lesson_id || !item.version_id || !item.topic_vi || !item.drawing_subject) return null;
  const detail = await get(item.lesson_id);
  if (detail.lesson_id !== item.lesson_id || detail.version_id !== item.version_id || detail.access_source !== 'PUBLIC') return null;
  return { detail, topic: item.topic_vi, subject: item.drawing_subject };
}
