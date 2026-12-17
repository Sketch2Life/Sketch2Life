import { readFileSync } from 'node:fs';
import { describe, expect, it, vi } from 'vitest';
import type { LessonSummary } from '../../../src/parent/domain/types';
import { ParentApi } from '../../../src/parent/infrastructure/http/ParentApi';
import { ALL_LESSONS_TOPIC, buildLessonCatalogViewModel, searchLessons } from '../../../src/parent/presentation/screens/catalogViewModel';

vi.mock('../../../src/parent/infrastructure/config', () => ({
  parentConfig: { firebaseApiKey: 'synthetic-firebase-key', apiBaseUrl: 'https://parent.example.test' },
}));

const lesson = (id: string, title: string, topic: string): LessonSummary => ({
  lesson_id: id,
  version_id: `${id}-v1`,
  title,
  topic,
  target_age_band_ref: 'synthetic-age-band',
  target_age_band_version: 1,
  activity_count: 1,
  access_source: 'PUBLIC',
});

const lessons = [
  lesson('butterfly', 'Vòng đời con bướm', 'Thiên nhiên'),
  lesson('garden', 'Khu vườn nhỏ', 'Thiên nhiên'),
  lesson('road', 'Đường đến trường', 'An toàn'),
];
const ids = (found: LessonSummary[]) => found.map((item) => item.lesson_id);

describe('FEAT-105 lesson search', () => {
  it('finds a lesson typed without Vietnamese accents, in any case', () => {
    expect(ids(searchLessons(lessons, 'con buom'))).toEqual(['butterfly']);
    expect(ids(searchLessons(lessons, '  CON   BƯỚM '))).toEqual(['butterfly']);
    expect(ids(searchLessons(lessons, 'duong'))).toEqual(['road']);
  });

  it('matches title and topic, every word of the question, and an accented title stored decomposed', () => {
    expect(ids(searchLessons(lessons, 'thien nhien'))).toEqual(['butterfly', 'garden']);
    expect(ids(searchLessons(lessons, 'vuon thien'))).toEqual(['garden']);
    expect(ids(searchLessons(lessons, 'vuon an toan'))).toEqual([]);
    expect(ids(searchLessons([lesson('d', 'Con bướm'.normalize('NFD'), '')], 'bướm'))).toEqual(['d']);
    expect(ids(searchLessons(lessons, '   '))).toEqual(['butterfly', 'garden', 'road']);
  });

  it('narrows the chosen topic by the search and says when nothing matches', () => {
    const found = buildLessonCatalogViewModel(lessons, 'Thiên nhiên', 'buom');
    expect(ids(found.visibleLessons)).toEqual(['butterfly']);
    expect(found.emptyState).toBeNull();
    expect(found.topics).toEqual([ALL_LESSONS_TOPIC, 'An toàn', 'Thiên nhiên']);
    expect(buildLessonCatalogViewModel(lessons, ALL_LESSONS_TOPIC, 'khủng long')).toMatchObject({
      visibleLessons: [], emptyState: 'no-match',
    });
    expect(buildLessonCatalogViewModel([], ALL_LESSONS_TOPIC, 'buom').emptyState).toBe('no-lessons');
  });
});

function pagedApi(pages: { items: LessonSummary[]; next_cursor: string | null }[]) {
  let page = 0;
  const fetcher = vi.fn(async () => new Response(JSON.stringify({
    contract: 'ParentLessonListResponse.v1', ...pages[Math.min(page++, pages.length - 1)],
  }), { status: 200 }));
  const api = new ParentApi({ getIdToken: async () => 'synthetic-token' }, fetcher as unknown as typeof fetch, 'https://parent.example.test');
  const urls = () => fetcher.mock.calls.map((call) => (call as unknown as [string])[0]);
  return { api, urls };
}

describe('FEAT-105 the whole lesson list is searchable', () => {
  const base = 'https://parent.example.test/api/lesson-library/v1/me/lessons?source=ALL&limit=50';

  it('follows the cursor to the last page and returns the lessons together', async () => {
    const { api, urls } = pagedApi([
      { items: [lessons[0]!], next_cursor: 'page 2' },
      { items: [lessons[1]!], next_cursor: null },
    ]);
    const response = await api.listLessons();
    expect(ids(response.items)).toEqual(['butterfly', 'garden']);
    expect(response.next_cursor).toBeNull();
    expect(urls()).toEqual([base, `${base}&cursor=page%202`]);
  });

  it('stops after ten pages and keeps the cursor that is left', async () => {
    const { api, urls } = pagedApi([{ items: [lessons[0]!], next_cursor: 'again' }]);
    const response = await api.listLessons();
    expect(urls()).toHaveLength(10);
    expect(response.next_cursor).toBe('again');
  });
});

describe('FEAT-105 library screens', () => {
  const read = (name: string) => readFileSync(`src/parent/presentation/screens/${name}.tsx`, 'utf8');

  it('opens on a searchable list, with invitations behind one button', () => {
    const gallery = read('LessonGalleryScreen');
    expect(gallery).toContain("'Kho giáo án'");
    expect(gallery).toContain('<LessonSearchField');
    expect(gallery).not.toContain('function Door');
    expect(gallery).not.toContain('<Door');
    expect(gallery).toContain('Không tìm thấy giáo án');
    expect(gallery).toContain('Xóa tìm kiếm');
    expect(gallery).toContain('title="Lời mời"');
    expect(gallery).toContain('props.onClearError?.(); setInbox(false);');
  });

  it('names the search for a screen reader and lets it be cleared', () => {
    const field = readFileSync('src/parent/presentation/components/LessonSearchField.tsx', 'utf8');
    expect(field).toContain('accessibilityLabel="Tìm giáo án"');
    expect(field).toContain('accessibilityLabel="Xóa chữ đang tìm"');
  });

  it('searches in the lesson picker too', () => {
    const picker = read('LessonPickerScreen');
    expect(picker).toContain('<LessonSearchField');
    expect(picker).toContain('searchLessons(props.lessons, query)');
    expect(picker).toContain('Không tìm thấy giáo án');
  });
});
