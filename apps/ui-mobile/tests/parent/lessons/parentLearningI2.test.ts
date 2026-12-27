import { describe, expect, it, vi } from 'vitest';
import type { ParentActionIdentity, ParentApiPort } from '../../../src/parent/application/ports/ParentPorts';
import { ParentLearningUseCases } from '../../../src/parent/application/use-cases/ParentLearningUseCases';
import { ParentApplicationError } from '../../../src/parent/application/ParentApplicationError';
import type { ParentStoryRunCreateV1, ParentStoryRunV1, ParentStoryContextConfirmationV1 } from '../../../src/parent/domain/types';

const storyRun: ParentStoryRunV1 = {
  run_id: 'synthetic-run',
  run_revision: 1,
  run_state: 'INPUT_PROCESSING',
  parent_profile_id: 'synthetic-profile',
  profile_revision_ref: 'synthetic-profile-revision',
  context_revision: 4,
  context_confirmed: false,
  context_snapshot: {
    schema_version: 'sketch2life.parent-context.v1',
    profile_revision_ref: 'synthetic-profile-revision',
    age_months: 72,
    interests_summary: 'mây và diều',
    topic: 'mây',
    adult_confirmed_idea: 'vẽ một chiếc diều',
  },
  context_snapshot_sha256: 'synthetic-context-hash',
  lesson_pin_snapshot: {
    schema_version: 'sketch2life.parent-lesson-pin.v1',
    lesson_id: 'lesson-1',
    version_id: 'version-3',
    version_no: 3,
    content_sha256: 'lesson-hash',
    title: 'Synthetic lesson',
    topic: 'Synthetic topic',
    drawing_subject: 'Synthetic kite',
    subject_learning_notes: 'Synthetic notes',
    script_following_allowed: false,
    activities: [],
  },
  current_input_revision: null,
  understanding_revision: null,
  subject_label: null,
  candidate: null,
  story_revision_id: null,
  story_revision_no: null,
  story_status: null,
  story_sha256: null,
  story: null,
  job_state: null,
  retryable: false,
  error_code: null,
  created_at: '2026-11-19T00:00:00.000Z',
  updated_at: '2026-11-19T00:00:00.000Z',
};

function createUseCases() {
  const api = {
    createStoryRunV1: vi.fn(async (_input: ParentStoryRunCreateV1, _identity: ParentActionIdentity) => ({ request_id: 'request-1', story_run: storyRun })),
    confirmStoryRunContextV1: vi.fn(async (_runId: string, _input: ParentStoryContextConfirmationV1, _identity: ParentActionIdentity) => ({ request_id: 'request-2', story_run: storyRun })),
  };
  return { api, useCases: new ParentLearningUseCases(api as unknown as ParentApiPort) };
}

describe('ParentLearningUseCases I2 pre-drawing flow', () => {
  it('creates a story run after photo without requiring a lesson pin', async () => {
    const { api, useCases } = createUseCases();

    await useCases.createRunAfterPhotoV1({
      profileId: 'synthetic-profile',
      topic: '  khu vườn  ',
      adultIdea: '  chú bướm tìm bạn  ',
      lessonPin: null,
      actionIdentity: 'story-after-photo-1',
    });

    expect(api.createStoryRunV1).toHaveBeenCalledWith({
      parent_profile_id: 'synthetic-profile',
      topic: 'khu vườn',
      adult_confirmed_idea: 'chú bướm tìm bạn',
    }, 'story-after-photo-1');
    const request = api.createStoryRunV1.mock.calls[0][0];
    expect(request).not.toHaveProperty('lesson_version');
    expect(request).not.toHaveProperty('image_base64');
    expect(request).not.toHaveProperty('activity');
  });

  it('requires a lesson pin and creates a run without image or legacy consent/context fields', async () => {
    const { api, useCases } = createUseCases();
    const lessonPin = { lesson_id: 'lesson-1', version_id: 'version-3', content_sha256: 'lesson-hash' };

    const result = await useCases.createRunBeforeDrawingV1({
      profileId: 'synthetic-profile',
      topic: '  mây  ',
      adultIdea: '  vẽ một chiếc diều  ',
      lessonPin,
      actionIdentity: 'story-action-1',
    });

    expect(api.createStoryRunV1).toHaveBeenCalledWith({
      parent_profile_id: 'synthetic-profile',
      topic: 'mây',
      adult_confirmed_idea: 'vẽ một chiếc diều',
      lesson_version: lessonPin,
    }, 'story-action-1');
    const request = api.createStoryRunV1.mock.calls[0][0];
    expect(request).not.toHaveProperty('photo');
    expect(request).not.toHaveProperty('consent_policy_version');
    expect(request).not.toHaveProperty('expected_profile_revision_id');
    expect(request).not.toHaveProperty('context_confirmed');
    expect(result.story_run).toBe(storyRun);
  });

  it('does not begin a run without a complete selected lesson pin', async () => {
    const { api, useCases } = createUseCases();
    const invalidPins = [
      null,
      { lesson_id: 'lesson-1', version_id: 'version-3', content_sha256: ' ' },
    ];

    for (const lessonPin of invalidPins) {
      const invalid = {
        profileId: 'synthetic-profile', topic: 'mây', adultIdea: 'diều', lessonPin, actionIdentity: 'story-action',
      } as unknown as Parameters<typeof useCases.createRunBeforeDrawingV1>[0];
      await expect(useCases.createRunBeforeDrawingV1(invalid)).rejects.toThrow('Hãy chọn bài học trước khi bắt đầu.');
    }
    expect(api.createStoryRunV1).not.toHaveBeenCalled();
  });

  it('confirms the server-returned context snapshot and preserves the same action identity on retry', async () => {
    const { api, useCases } = createUseCases();

    await useCases.confirmRunContextV1(storyRun, 'context-action-1');
    await useCases.confirmRunContextV1(storyRun, 'context-action-1');

    expect(api.confirmStoryRunContextV1).toHaveBeenNthCalledWith(1, 'synthetic-run', {
      expected_context_revision: 4,
      context_snapshot_sha256: 'synthetic-context-hash',
      confirmed: true,
    }, 'context-action-1');
    expect(api.confirmStoryRunContextV1).toHaveBeenNthCalledWith(2, 'synthetic-run', {
      expected_context_revision: 4,
      context_snapshot_sha256: 'synthetic-context-hash',
      confirmed: true,
    }, 'context-action-1');
  });

  it('recovers ACTIVE_RUN_EXISTS with one active-run read and does not retry creation', async () => {
    const api = {
      createStoryRunV1: vi.fn(async () => { throw new ParentApplicationError('ACTIVE_RUN_EXISTS', 'A run is already active.', 'request-1', 409); }),
      getActiveStoryRunV1: vi.fn(async () => ({ request_id: 'active-request', story_run: storyRun })),
    };
    const useCases = new ParentLearningUseCases(api as unknown as ParentApiPort);

    const result = await useCases.createRunBeforeDrawingV1({
      profileId: 'synthetic-profile', topic: 'mây', adultIdea: 'diều',
      lessonPin: { lesson_id: 'lesson-1', version_id: 'version-3', content_sha256: 'lesson-hash' },
      actionIdentity: 'story-action-once',
    });

    expect(api.createStoryRunV1).toHaveBeenCalledTimes(1);
    expect(api.getActiveStoryRunV1).toHaveBeenCalledTimes(1);
    expect(result.story_run).toBe(storyRun);
  });

  it('rethrows ACTIVE_RUN_EXISTS when the active-run endpoint returns null', async () => {
    const conflict = new ParentApplicationError('ACTIVE_RUN_EXISTS', 'A run is already active.', 'request-1', 409);
    const api = {
      createStoryRunV1: vi.fn(async () => { throw conflict; }),
      getActiveStoryRunV1: vi.fn(async () => ({ story_run: null })),
    };
    const useCases = new ParentLearningUseCases(api as unknown as ParentApiPort);

    await expect(useCases.createRunBeforeDrawingV1({
      profileId: 'synthetic-profile', topic: 'mây', adultIdea: 'diều',
      lessonPin: { lesson_id: 'lesson-1', version_id: 'version-3', content_sha256: 'lesson-hash' },
      actionIdentity: 'story-action-once',
    })).rejects.toBe(conflict);

    expect(api.createStoryRunV1).toHaveBeenCalledTimes(1);
    expect(api.getActiveStoryRunV1).toHaveBeenCalledTimes(1);
  });
});
