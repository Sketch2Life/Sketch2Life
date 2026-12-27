import { describe, expect, it, vi } from 'vitest';
import { loadPathLesson, readLearningPath } from '../../../src/parent/application/learningPathViewModel';
import type { LessonDetail } from '../../../src/parent/domain/types';
import { pathQuestion } from '../../../src/parent/presentation/components/pathQuestions';
import { ParentApi } from '../../../src/parent/infrastructure/http/ParentApi';

vi.mock('../../../src/parent/infrastructure/config', () => ({ parentConfig: { apiBaseUrl: 'https://example.test' } }));

const lesson = { pack_key: 'rv3.doctor', order: 2, title_vi: 'Bác sĩ', subject_id: 'doctor', topic_vi: 'Nghề nghiệp', drawing_subject: 'bác sĩ', lesson_id: 'outside-first-50', version_id: 'v1', available: true };
const path = { revision: 'v1', topics: [{ topic_key: 'jobs', title_vi: 'Nghề nghiệp', lessons: [lesson, { ...lesson, pack_key: 'rv3.chef', order: 1, available: false, lesson_id: null, version_id: null }] }] };

describe('preschool learning path', () => {
  it('has a short draft question for each path pack only', () => {
    const subjects = 'cat dog fish chicken elephant car bicycle train boat airplane doctor teacher police_officer firefighter chef';
    for (const subject of subjects.split(' ')) {
      expect(pathQuestion('rv3.' + subject)).toMatch(/^[^?]{1,99}\?$/);
    }
    expect(pathQuestion()).toBeUndefined();
    expect(pathQuestion('other.cat')).toBeUndefined();
  });

  it('keeps titles and topic order while ordering lessons and retaining availability', () => {
    const parsed = readLearningPath(path)!;
    expect(parsed.topics[0].title_vi).toBe('Nghề nghiệp');
    expect(parsed.topics[0].lessons.map((item) => [item.order, item.available])).toEqual([[1, false], [2, true]]);
  });

  it('opens a published occupation directly by id and rejects unavailable or changed versions', async () => {
    const detail = { lesson_id: lesson.lesson_id, version_id: 'v1', access_source: 'PUBLIC' } as LessonDetail;
    const get = vi.fn(async () => detail);
    expect(await loadPathLesson(lesson, get)).toMatchObject({ topic: 'Nghề nghiệp', subject: 'bác sĩ', detail });
    expect(get).toHaveBeenCalledWith('outside-first-50');
    expect(await loadPathLesson({ ...lesson, available: false }, get)).toBeNull();
    expect(await loadPathLesson({ ...lesson, version_id: 'old' }, get)).toBeNull();
    expect(get).toHaveBeenCalledTimes(2);
  });

  it('gets the pinned recipe by pack key and keeps ordinary guides on the sketch endpoint', async () => {
    const fetcher = vi.fn().mockResolvedValue({ ok: true, status: 200, headers: new Headers(), json: async () => ({}) });
    const api = new ParentApi({ getIdToken: async () => 'token' }, fetcher, 'https://example.test');
    await api.getPathGuide(lesson.pack_key);
    await api.generateSketchGuide('con mèo');
    expect(fetcher.mock.calls.map(([url, init]) => [String(url), init.method])).toEqual([
      ['https://example.test/api/parent/v1/learning-path/rv3.doctor/guide', 'GET'],
      ['https://example.test/api/parent/v1/ai/sketch-guides', 'POST'],
    ]);
  });

  it('calls the endpoint and rejects malformed responses', async () => {
    const fetcher = vi.fn().mockResolvedValueOnce({ ok: true, status: 200, headers: new Headers(), json: async () => path })
      .mockResolvedValueOnce({ ok: true, status: 200, headers: new Headers(), json: async () => ({ topics: [] }) });
    const api = new ParentApi({ getIdToken: async () => 'token' }, fetcher, 'https://example.test');
    expect((await api.getLearningPath()).revision).toBe('v1');
    expect(String(fetcher.mock.calls[0][0])).toBe('https://example.test/api/parent/v1/learning-path');
    await expect(api.getLearningPath()).rejects.toMatchObject({ code: 'INVALID_API_RESPONSE' });
  });
});
