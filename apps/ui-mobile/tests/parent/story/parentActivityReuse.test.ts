import { describe, expect, it, vi } from 'vitest';
import { ParentApi } from '../../../src/parent/infrastructure/http/ParentApi';
import { readParentActivitySuggestionSetV1 } from '../../../src/parent/application/parentPhaseB';

vi.mock('../../../src/parent/infrastructure/config', () => ({
  parentConfig: { firebaseApiKey: 'synthetic-firebase-key', apiBaseUrl: 'https://parent.example.test' },
}));

describe('FEAT-094 activity suggestions after a reload', () => {
  it('rejects an empty suggestion set instead of offering an unselectable result', () => {
    const activity = {
      title: 'Activity', objective: 'Observe', materials_text: '', preparation_text: '',
      instructions_text: 'Look', observation_notes: '', safety_notes: '', activity_kind: 'indoor',
      source: 'PINNED_LESSON', source_lesson_id: 'lesson', source_lesson_title: 'Lesson',
      source_lesson_version_id: 'version', source_content_sha256: 'a'.repeat(64),
      source_activity_index: 0, match_reason: null,
    };
    const response = {
      contract: 'ParentActivitySuggestionSetV1', request_id: '00000000-0000-4000-8000-000000000001',
      story_run_id: 'run-1', suggestion_set_id: '00000000-0000-4000-8000-000000000002',
      set_revision: 1, understanding_revision: 2, selection_mode: 'CATALOG_SELECTION',
      catalog_candidate_count: 1, activities_snapshot_sha256: 'a'.repeat(64),
      review_required: true, modal_call_id: null, activities: [activity],
    };
    const expected = { runId: 'run-1', understandingRevision: 2 };
    expect(readParentActivitySuggestionSetV1(response, expected)?.activities).toHaveLength(1);
    expect(readParentActivitySuggestionSetV1({ ...response, activities: [] }, expected)).toBeNull();
    expect(readParentActivitySuggestionSetV1(response, { ...expected, understandingRevision: 3 })).toBeNull();
  });

  it('asks for the set that already exists, so a reopened app never starts a second one', async () => {
    const fetcher = vi.fn(async () => new Response('{}', { status: 200 }));
    const api = new ParentApi({ getIdToken: async () => 'synthetic-token' }, fetcher as unknown as typeof fetch, 'https://parent.example.test');

    await api.suggestActivitiesV1('run-1', 2, 'action-1');

    const [, init] = fetcher.mock.calls[0] as unknown as [string, RequestInit];
    expect(JSON.parse(String(init.body))).toEqual({ expected_understanding_revision: 2, reuse_latest: true });
  });
});
