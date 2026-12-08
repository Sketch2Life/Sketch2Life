import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it, vi } from 'vitest';
import { buildLessonSlides, splitDrawingSteps, stageForStep } from '../src/parent/application/lessonSlides';
import { groupIsForChild, readParentGroupMembership, type ParentGroupMembership } from '../src/parent/application/parentFamily';
import { ParentApi } from '../src/parent/infrastructure/http/ParentApi';
import type { LessonDetail } from '../src/parent/domain/types';

vi.mock('../src/parent/infrastructure/config', () => ({
  parentConfig: { firebaseApiKey: 'synthetic-firebase-key', apiBaseUrl: 'https://api.synthetic.test' },
}));

const lesson: LessonDetail = {
  contract: 'ParentLessonDetailV1',
  lesson_id: 'l-1',
  version_id: 'v-1',
  title: 'Chú mèo con',
  topic: 'Động vật',
  target_age_band_ref: 'age-36-71-months-v1',
  target_age_band_version: 1,
  access_source: 'SHARED',
  version_no: 2,
  content_sha256: 'a'.repeat(64),
  objectives: ['Nhận ra tai và đuôi mèo', ' '],
  drawing_subject: 'con mèo',
  drawing_steps_text: 'Bước 1: Vẽ đầu tròn. Bước 2: Thêm hai tai. Bước 3: Vẽ thân. Bước 4: Thêm đuôi.',
  subject_learning_notes: 'Hỏi bé mèo kêu thế nào.',
  script_direction: 'Mèo đi tìm bạn.',
  script_following_allowed: true,
  access_expires_at: null,
  activities: [{
    title: 'Ra vườn tìm dấu chân', objective: 'Quan sát', materials_text: '', preparation_text: '',
    instructions_text: 'Đi cùng bé.', observation_notes: '', safety_notes: 'Rửa tay.', activity_kind: 'outdoor',
  }],
};

describe('FEAT-117 lesson slides', () => {
  it('reads drawing steps written inline, as numbered lines, or as plain lines', () => {
    expect(splitDrawingSteps(lesson.drawing_steps_text)).toEqual(['Vẽ đầu tròn.', 'Thêm hai tai.', 'Vẽ thân.', 'Thêm đuôi.']);
    expect(splitDrawingSteps('1. Vẽ đầu\n2) Vẽ tai\n3: Vẽ thân')).toEqual(['Vẽ đầu', 'Vẽ tai', 'Vẽ thân']);
    expect(splitDrawingSteps('- Vẽ đầu\n- Vẽ tai')).toEqual(['Vẽ đầu', 'Vẽ tai']);
    expect(splitDrawingSteps('Vẽ một chú mèo')).toEqual(['Vẽ một chú mèo']);
    expect(splitDrawingSteps('  ')).toEqual([]);
  });

  it('maps the first step to the first stroke stage and the last step to the finished drawing', () => {
    expect([0, 1, 2, 3].map((index) => stageForStep(index, 4, 6))).toEqual([0, 2, 3, 5]);
    expect(stageForStep(0, 1, 5)).toBe(4);
    expect(stageForStep(0, 3, 0)).toBeNull();
  });

  it('builds overview, every drawing step, the talk hints, the story direction and the activities, in order', () => {
    const slides = buildLessonSlides(lesson, ['a', 'b', 'c', 'd', 'e']);
    expect(slides.map((slide) => slide.kind)).toEqual(['overview', 'drawing', 'drawing', 'drawing', 'drawing', 'talk', 'talk', 'activity']);
    const overview = slides[0];
    expect(overview.kind === 'overview' && overview.objectives).toEqual(['Nhận ra tai và đuôi mèo']);
    const drawing = slides.filter((slide) => slide.kind === 'drawing');
    expect(drawing.map((slide) => slide.kind === 'drawing' && slide.stageIndex)).toEqual([0, 1, 3, 4]);
  });

  it('shows the step text alone when there is no stroke guide, and uses the guide stages when there are no steps', () => {
    const noGuide = buildLessonSlides(lesson, null).filter((slide) => slide.kind === 'drawing');
    expect(noGuide.every((slide) => slide.kind === 'drawing' && slide.stageIndex === null)).toBe(true);
    const noSteps = buildLessonSlides({ ...lesson, drawing_steps_text: '' }, ['Vẽ đầu', 'Vẽ tai', 'Vẽ thân', 'Vẽ đuôi'])
      .filter((slide) => slide.kind === 'drawing');
    expect(noSteps.map((slide) => slide.kind === 'drawing' && slide.text)).toEqual(['Vẽ đầu', 'Vẽ tai', 'Vẽ thân', 'Vẽ đuôi']);
  });

  it('picking a lesson for a session no longer opens the topic screen', () => {
    const source = readFileSync(join(__dirname, '../src/parent/presentation/navigation/useParentController.ts'), 'utf8');
    const choose = source.slice(source.indexOf('async function chooseLesson'), source.indexOf('function adoptLessonForSession'));
    expect(choose).toContain('adoptLessonForSession(detail)');
    expect(choose).not.toContain("setStep('topic')");
    const adopt = source.slice(source.indexOf('function adoptLessonForSession'), source.indexOf('/** FEAT-115: a lesson tapped'));
    expect(adopt).toContain('setTopic(lessonTopic)');
    expect(adopt).toContain('setIntendedDrawingSubject(lessonSubject)');
    expect(adopt).toContain("setStep('idea')");
    const app = readFileSync(join(__dirname, '../src/parent/presentation/ParentExpoApp.tsx'), 'utf8');
    expect(app).toContain("if (step === 'drawing-guide' && parent.lesson) return <LessonSlidesScreen");
  });

  it('"Dùng bài học này" in the library starts the session with the lesson, with no further tap', () => {
    const app = readFileSync(join(__dirname, '../src/parent/presentation/ParentExpoApp.tsx'), 'utf8');
    expect(app).toContain('onUseLesson={(detail) => void parent.startSessionWithLesson(detail, selectedProfile ?? null)}');
    const source = readFileSync(join(__dirname, '../src/parent/presentation/navigation/useParentController.ts'), 'utf8');
    const start = source.slice(source.indexOf('async function startSessionWithLesson'), source.indexOf('async function beginTopicPath'));
    expect(start).toContain('pendingSessionLesson.current = detail');
    expect(start).toContain('await continueWithProfile(target)');
    const cont = source.slice(source.indexOf('async function continueWithProfile'), source.indexOf('async function startSessionWithLesson'));
    expect(cont).toContain('if (lessonForSession) adoptLessonForSession(lessonForSession)');
    const gallery = readFileSync(join(__dirname, '../src/parent/presentation/screens/LessonGalleryScreen.tsx'), 'utf8');
    expect(gallery).toContain('disabled={isPicker && selectedVersion}');
  });
});

describe('FEAT-117 parent groups per child', () => {
  const base: ParentGroupMembership = {
    membership_id: 'm-1', parent_group_id: 'g-1', organization_id: 'o-1', state: 'ACTIVE',
    invited_at: '2026-12-01T08:00:00Z', expires_at: null, accepted_at: '2026-12-02T08:00:00Z', revision: 2,
  };

  it('shows a group only under the children it is for; an unlinked group shows under every child', () => {
    const forA = { ...base, child_profile_ids: ['AAAA-1'] };
    expect(groupIsForChild(forA, 'aaaa-1')).toBe(true);
    expect(groupIsForChild(forA, 'bbbb-2')).toBe(false);
    expect(groupIsForChild({ ...base, child_profile_ids: [] }, 'bbbb-2')).toBe(true);
    expect(groupIsForChild(base, 'bbbb-2')).toBe(true);
    expect(groupIsForChild(forA, null)).toBe(true);
  });

  it('reads child_profile_ids and keeps older answers without it valid', () => {
    expect(readParentGroupMembership({ ...base, child_profile_ids: ['p-1'] })?.child_profile_ids).toEqual(['p-1']);
    expect(readParentGroupMembership(base)?.child_profile_ids).toBeNull();
    expect(readParentGroupMembership({ ...base, child_profile_ids: [3] })?.child_profile_ids).toBeNull();
  });

  it('saves the children of a group with one PUT that replaces the set', async () => {
    const requests: { url: string; init?: RequestInit }[] = [];
    const fetcher = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      requests.push({ url: String(input), init });
      return new Response(JSON.stringify({ contract: 'ParentGroupMembershipV1', ...base, child_profile_ids: ['p-1'] }), { status: 200 });
    }) as unknown as typeof fetch;
    const api = new ParentApi({ getIdToken: async () => 'token' }, fetcher, 'https://api.synthetic.test');
    const saved = await api.setParentGroupChildren('m-1', ['p-1']);
    expect(saved.child_profile_ids).toEqual(['p-1']);
    expect(requests[0]?.url).toBe('https://api.synthetic.test/api/lesson-library/v1/me/parent-group-memberships/m-1/children');
    expect(requests[0]?.init?.method).toBe('PUT');
    expect(JSON.parse(String(requests[0]?.init?.body))).toEqual({ contract: 'SetParentGroupChildrenRequestV1', profile_ids: ['p-1'] });
  });
});
