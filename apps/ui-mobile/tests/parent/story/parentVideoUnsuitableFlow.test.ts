/**
 * Release blocker (owner decisions 2026-12-03, section 4): the Parent marks a video unsuitable from the mobile
 * app (gate G5). Real code under test: `useParentController`, `VideoScreen` with the shared UI components,
 * `ParentLearningUseCases`, `ParentApi`. Replaced: React hooks (small test host), native modules, `fetch`.
 * The stand-in server refuses a body that does not match the backend golden contract, as the real route does.
 * Not covered: a real device, a real backend, real playback.
 */
import { readFileSync } from 'node:fs';
import React from 'react';
import { describe, expect, it, vi } from 'vitest';

vi.mock('react', async (importOriginal) => {
  const actual = await importOriginal<Record<string, unknown>>();
  const { hooks } = await import('../../support/hookHost');
  const react = { ...(actual.default as object ?? actual), ...hooks };
  return { ...actual, ...hooks, default: react };
});
vi.mock('react-native', () => ({
  View: 'View', Text: 'Text', TouchableOpacity: 'TouchableOpacity', ScrollView: 'ScrollView',
  ActivityIndicator: 'ActivityIndicator', Modal: 'Modal', TextInput: 'TextInput',
  StyleSheet: { create: <T,>(styles: T) => styles },
  AppState: { currentState: 'active', addEventListener: () => ({ remove: () => undefined }) },
  BackHandler: { addEventListener: () => ({ remove: () => undefined }) },
  Platform: { OS: 'android', select: (options: Record<string, unknown>) => options.android ?? options.default },
}));
vi.mock('expo-av', () => ({
  Video: 'Video', ResizeMode: { CONTAIN: 'contain' }, VideoFullscreenUpdate: { PLAYER_WILL_PRESENT: 0, PLAYER_WILL_DISMISS: 2 },
}));
vi.mock('expo-screen-orientation', () => ({
  OrientationLock: { LANDSCAPE: 5 }, lockAsync: async () => undefined, unlockAsync: async () => undefined,
}));
vi.mock('@expo/vector-icons', () => ({ Ionicons: 'Ionicons' }));
vi.mock('react-native-svg', () => ({ default: 'Svg', Circle: 'Circle', Path: 'Path' }));
vi.mock('react-native-safe-area-context', () => ({ SafeAreaView: 'SafeAreaView' }));
vi.mock('expo-crypto', () => ({}));
vi.mock('expo-file-system', () => ({ documentDirectory: null }));
vi.mock('../../../src/parent/infrastructure/config', () => ({ parentConfig: { apiBaseUrl: 'https://api.example.test' } }));

import type { ParentApplicationModule } from '../../../src/parent/application/ports/ParentApplicationModule';
import { VIDEO_REASON_CODES, VIDEO_REASON_LABELS, VIDEO_REQUEST_REASON_CODES, VIDEO_REQUEST_REASON_LABELS } from '../../../src/parent/application/parentPhaseB';
import { ParentLearningUseCases } from '../../../src/parent/application/use-cases/ParentLearningUseCases';
import type { ParentStoryRunV1 } from '../../../src/parent/domain/types';
import { ParentApi } from '../../../src/parent/infrastructure/http/ParentApi';
import { safeParentFlowErrorMessage } from '../../../src/parent/presentation/navigation/parentFlowV1';
import { useParentController } from '../../../src/parent/presentation/navigation/useParentController';
import { VideoScreen } from '../../../src/parent/presentation/screens/VideoScreen';
import { createHost } from '../../support/hookHost';

const RUN = '11111111-1111-4111-8111-111111111111';
const GENERATION = '33333333-3333-4333-8333-333333333333';
const STORY = '44444444-4444-4444-8444-444444444444';

const OFFER = 'Video chưa phù hợp';
const CONFIRM = 'Đánh dấu video chưa phù hợp';
const CANCEL = 'Không đánh dấu';
const OPEN_VIDEO = 'Mở video';
const QUESTION = 'Video chưa phù hợp vì sao?';
/** The one reason that both the app and the backend contract know today (see the contract tests below). */
const SHARED_REASON = VIDEO_REASON_LABELS.OTHER;

type Schema = {
  required: string[];
  additionalProperties: boolean;
  properties: Record<string, { type: string; format?: string; minimum?: number; enum?: string[] }>;
};
const golden = JSON.parse(readFileSync(
  new URL('../../../../../backend/tests/contract/golden/story_run_video_openapi_head.json', import.meta.url), 'utf8',
)) as {
  operations: Record<string, { parameters: Array<{ in: string; name: string; required: boolean; schema: { maxLength?: number } }> }>;
  schemas: Record<string, Schema>;
};
const OPERATION = 'post /v1/story-runs/{run_id}/video-unsuitable';
const requestSchema = golden.schemas.ParentVideoUnsuitableRequestV1;
const goldenCodes = requestSchema.properties.reason_code.enum as string[];
const keyRule = golden.operations[OPERATION].parameters.find((item) => item.name === 'Idempotency-Key')!;

function contractProblems(body: Record<string, unknown>): string[] {
  const problems: string[] = [];
  for (const name of requestSchema.required) if (!(name in body)) problems.push(`missing ${name}`);
  for (const [name, value] of Object.entries(body)) {
    const rule = requestSchema.properties[name];
    if (!rule) { problems.push(`extra ${name}`); continue; }
    if (rule.type === 'integer' && !(Number.isInteger(value) && (value as number) >= (rule.minimum ?? -Infinity))) problems.push(name);
    if (rule.type === 'string' && typeof value !== 'string') problems.push(name);
    if (rule.format === 'uuid' && !/^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(String(value))) problems.push(name);
    if (rule.enum && !rule.enum.includes(String(value))) problems.push(`${name}=${String(value)}`);
  }
  return problems;
}

function readyRun(video: Record<string, unknown> = {}, run: Record<string, unknown> = {}): ParentStoryRunV1 {
  return {
    run_id: RUN, run_revision: 7, run_state: 'VIDEO_READY', parent_profile_id: 'p', profile_revision_ref: 'r',
    context_revision: 1, context_confirmed: true, context_snapshot: null, context_snapshot_sha256: 'a'.repeat(64),
    lesson_pin_snapshot: null, current_input_revision: 2, understanding_revision: 1, subject_label: 'bướm',
    candidate: null, story_revision_id: STORY, story_revision_no: 2, story_status: 'CONFIRMED',
    story_sha256: 'a'.repeat(64), story: null, job_state: 'SUCCEEDED', retryable: false, error_code: null,
    created_at: '2026-12-03T00:00:00Z', updated_at: '2026-12-03T00:00:00Z',
    video: {
      current_generation_id: GENERATION, generation_no: 1, kind: 'INITIAL', state: 'READY', job: null, scenes: [],
      playback: { state: 'AVAILABLE', asset_ref: 'vid_x', token_route: `/v1/story-runs/${RUN}/playback-token` },
      video_requests_used: 1, video_requests_remaining: 2, admission_pending: false, history: [], ...video,
    },
    ...run,
  } as unknown as ParentStoryRunV1;
}

type Sent = { method: string; path: string; headers: Record<string, string>; body: Record<string, unknown> | null };
/** What the next mark meets: nothing, a refusal, no connection, or a lost answer after the server applied it. */
type Fault = { status: number; code: string } | 'offline' | 'answer-lost' | 'changed-elsewhere';

function reply(status: number, body: unknown): Response {
  return {
    ok: status >= 200 && status < 300, status, headers: new Headers(), json: async () => body,
    body: { cancel: async () => undefined },
  } as unknown as Response;
}

function standInServer(initial: ParentStoryRunV1) {
  const server = {
    run: initial,
    sent: [] as Sent[],
    faults: [] as Fault[],
    offline: false,
    marks: () => server.sent.filter((item) => item.path.endsWith('/video-unsuitable')),
  };
  function applyMark(): void {
    server.run = readyRun(
      { ...server.run.video, state: 'REJECTED_BY_ADULT', playback: { state: 'UNAVAILABLE', asset_ref: null, token_route: null } },
      { run_state: 'SCRIPT_REVIEW', run_revision: server.run.run_revision + 1, story_confirmation_required: true },
    );
  }
  const fetcher = (async (url: string, init: RequestInit) => {
    const path = new URL(url).pathname;
    const method = String(init.method);
    const body = init.body ? JSON.parse(String(init.body)) as Record<string, unknown> : null;
    server.sent.push({ method, path, headers: init.headers as Record<string, string>, body });
    if (server.offline) throw new TypeError('Network request failed');
    if (method === 'GET' && path === `/v1/story-runs/${RUN}`) return reply(200, { request_id: 'req-read', story_run: server.run });
    if (method === 'POST' && path === `/v1/story-runs/${RUN}/playback-token`) {
      return reply(200, {
        request_id: 'req-grant',
        playback: {
          token: `ptk1.${'x'.repeat(40)}`, expires_at: new Date(Date.now() + 600_000).toISOString(),
          stream_path: `/v1/story-runs/${RUN}/playback`, media_type: 'video/mp4', asset_ref: 'vid_x',
        },
      });
    }
    if (method === 'GET' && path === `/v1/story-runs/${RUN}/playback`) return reply(206, {});
    if (method === 'POST' && path === `/v1/story-runs/${RUN}/video-unsuitable`) {
      const fault = server.faults.shift();
      if (fault === 'offline') throw new TypeError('Network request failed');
      if (fault === 'answer-lost') { applyMark(); throw new TypeError('Network request failed'); }
      if (fault === 'changed-elsewhere') { applyMark(); return reply(409, { code: 'STALE_REVISION', request_id: 'req-stale' }); }
      if (fault) return reply(fault.status, { code: fault.code, request_id: 'req-refused' });
      if (contractProblems(body ?? {}).length > 0) return reply(400, { code: 'INVALID_REQUEST', request_id: 'req-invalid' });
      applyMark();
      return reply(200, { request_id: 'req-mark', story_run: server.run });
    }
    return reply(404, { code: 'RESOURCE_NOT_FOUND', request_id: 'req-unknown' });
  }) as unknown as typeof fetch;
  return { server, fetcher };
}

/** The real controller feeding the real screen, wired as `ParentExpoApp` wires them (checked below). */
async function openVideoStep(initial: ParentStoryRunV1 = readyRun()) {
  const { server, fetcher } = standInServer(initial);
  const api = new ParentApi({ getIdToken: async () => 'firebase-id-token' } as never, fetcher, 'https://api.example.test');
  const application = { learning: new ParentLearningUseCases(api, null), publicSettings: {} } as unknown as ParentApplicationModule;
  let parent!: ReturnType<typeof useParentController>;
  function App(): React.JSX.Element {
    parent = useParentController(application);
    if (parent.step !== 'video') return React.createElement('OtherStep', { step: parent.step });
    return React.createElement(VideoScreen, {
      panel: parent.videoPanel,
      quotaExceeded: parent.videoQuotaExceeded,
      quotaSummary: null,
      onOpenQuota: () => undefined,
      runId: parent.contextRun?.run_id ?? null,
      activity: null,
      busy: ['video-request', 'video-playback', 'video-unsuitable', 'video-complete', 'video-refresh'].includes(parent.busy) ? parent.busy : '',
      error: parent.error,
      playback: parent.playback,
      reason: parent.videoReason,
      markingUnsuitable: parent.markingUnsuitable,
      onReason: parent.setVideoReason,
      onRequest: () => void parent.requestVideo(),
      onPlay: () => void parent.playVideo(),
      onPlaybackError: parent.onPlaybackError,
      onStartUnsuitable: parent.startUnsuitable,
      onCancelUnsuitable: parent.cancelUnsuitable,
      onConfirmUnsuitable: () => void parent.markVideoUnsuitable(),
      onComplete: () => void parent.completeRun(),
      onBackToStory: () => parent.leaveWait('story'),
      onOpenHistory: () => parent.leaveWait('history'),
      onRefresh: () => void parent.refreshVideo(),
      onBack: () => parent.leaveWait(parent.videoBackStep),
    });
  }
  const host = createHost(() => React.createElement(App));
  host.render();
  void parent.openVideoStep(RUN);
  await host.settle();
  const shows = {
    player: () => host.nodes().some((node) => node.type === 'Video'),
    openButton: () => host.control(OPEN_VIDEO) !== undefined,
    alert: () => host.textOf(host.nodes().filter((node) => node.props.accessibilityRole === 'alert')).trim(),
    reasons: () => host.nodes().filter((node) => node.props.accessibilityRole === 'radio').map((node) => host.textOf(node.children).trim()),
  };
  return { server, host, shows, parent: () => parent };
}

it('warns after three consecutive offline video reads and clears on recovery', async () => {
  const app = await openVideoStep();
  app.server.offline = true;
  for (let i = 1; i <= 3; i++) {
    await app.parent().pollVideoQuietly();
    app.host.render();
    expect(app.parent().videoConnectionNotice.includes('Mất kết nối')).toBe(i === 3);
  }
  app.server.offline = false;
  await app.parent().pollVideoQuietly();
  app.host.render();
  expect(app.parent().videoConnectionNotice).toBe('');
});

async function chooseReason(app: Awaited<ReturnType<typeof openVideoStep>>, label = SHARED_REASON) {
  await app.host.press(OFFER);
  await app.host.press(label);
}

describe('Parent marks a video unsuitable: when it is offered', () => {
  it('is the same wiring that the app uses', () => {
    const source = readFileSync(new URL('../../../src/parent/presentation/ParentExpoApp.tsx', import.meta.url), 'utf8');
    for (const line of [
      'panel={parent.videoPanel}', 'playback={parent.playback}', 'reason={parent.videoReason}',
      'markingUnsuitable={parent.markingUnsuitable}', 'onReason={parent.setVideoReason}',
      'onStartUnsuitable={parent.startUnsuitable}', 'onCancelUnsuitable={parent.cancelUnsuitable}',
      'onConfirmUnsuitable={() => void parent.markVideoUnsuitable()}',
    ]) expect(source).toContain(line);
  });

  it('offers the action on a playable video while video requests remain', async () => {
    const app = await openVideoStep();
    expect(app.shows.openButton()).toBe(true);
    expect(app.host.control(OFFER)).toBeDefined();
  });

  it('offers the mark at the request limit and does not offer another request after marking', async () => {
    const app = await openVideoStep(readyRun({ video_requests_used: 3, video_requests_remaining: 0 }));
    expect(app.host.control(OFFER)).toBeDefined();
    await chooseReason(app);
    await app.host.press(CONFIRM);
    expect(app.server.marks()).toHaveLength(1);
    expect(app.parent().videoPanel.canRequest).toBe(false);
    expect(app.parent().videoPanel.requestsRemaining).toBe(0);
  });

  it('offers regeneration reasons separately and clears a reason when entering the mark form', async () => {
    const app = await openVideoStep(readyRun({}, { run_state: 'SCRIPT_REVIEW', story_confirmation_required: false }));
    expect(app.shows.reasons()).toEqual(VIDEO_REQUEST_REASON_CODES.map((code) => VIDEO_REQUEST_REASON_LABELS[code]));
    await app.host.press(VIDEO_REQUEST_REASON_LABELS.QUALITY_LOW);
    expect(app.parent().videoReason).toBe('QUALITY_LOW');
    app.parent().startUnsuitable();
    await app.host.settle();
    expect(app.parent().videoReason).toBeNull();
    expect(app.shows.reasons()).toEqual(VIDEO_REASON_CODES.map((code) => VIDEO_REASON_LABELS[code]));
  });

  it.each([
    ['the video is not playable', readyRun({ playback: { state: 'UNAVAILABLE', asset_ref: null, token_route: null } })],
    ['the run is at script review', readyRun({ state: 'REJECTED_BY_ADULT' }, { run_state: 'SCRIPT_REVIEW' })],
    ['the run is completed', readyRun({}, { run_state: 'COMPLETED' })],
  ])('does not offer it when %s', async (_case, run) => {
    const app = await openVideoStep(run);
    expect(app.parent().step).toBe('video');
    expect(app.host.control(OFFER)).toBeUndefined();
  });
});

describe('Parent marks a video unsuitable: reason, cancel and success', () => {
  it('needs a reason before anything is sent', async () => {
    const app = await openVideoStep();
    await app.host.press(OFFER);
    expect(app.host.text()).toContain(QUESTION);
    expect(app.shows.reasons()).toEqual(VIDEO_REASON_CODES.map((code) => VIDEO_REASON_LABELS[code]));
    expect(await app.host.press(CONFIRM)).toBe('disabled');
    await app.parent().markVideoUnsuitable();
    expect(app.server.marks()).toHaveLength(0);
    await app.host.press(SHARED_REASON);
    expect(app.host.control(CONFIRM)?.props.disabled).toBe(false);
  });

  it('sends nothing on cancel and forgets the chosen reason', async () => {
    const app = await openVideoStep();
    await chooseReason(app);
    const before = app.server.sent.length;
    await app.host.press(CANCEL);
    expect(app.server.sent).toHaveLength(before);
    expect(app.host.text()).not.toContain(QUESTION);
    expect(app.parent().videoReason).toBeNull();
    expect(app.shows.openButton()).toBe(true);
    await app.host.press(OFFER);
    expect(await app.host.press(CONFIRM)).toBe('disabled');
  });

  it('sends the exact request of the golden contract', async () => {
    const app = await openVideoStep();
    await chooseReason(app);
    await app.host.press(CONFIRM);
    expect(app.server.marks()).toHaveLength(1);
    const [mark] = app.server.marks();
    expect(`${mark.method.toLowerCase()} ${mark.path.replace(RUN, '{run_id}')}`).toBe(OPERATION);
    expect(mark.body).toEqual({ expected_revision: 7, generation_id: GENERATION, reason_code: 'OTHER' });
    expect(contractProblems(mark.body!)).toEqual([]);
    expect(keyRule).toMatchObject({ in: 'header', required: true });
    expect(mark.headers['Idempotency-Key']).toMatch(/^[\x21-\x7E]+$/);
    expect(mark.headers['Idempotency-Key'].length).toBeLessThanOrEqual(keyRule.schema.maxLength!);
    expect(mark.headers.Authorization).toBe('Bearer firebase-id-token');
  });

  it('stops showing the video at once and puts the run at script review', async () => {
    const app = await openVideoStep();
    await app.host.press(OPEN_VIDEO);
    expect(app.shows.player()).toBe(true);
    await chooseReason(app);
    await app.host.press(CONFIRM);
    expect(app.parent().step).toBe('story');
    expect(app.parent().contextRun?.run_state).toBe('SCRIPT_REVIEW');
    expect(app.parent().playback).toBeNull();
    expect(app.parent().markingUnsuitable).toBe(false);
    expect(app.parent().videoReason).toBeNull();
    expect(app.parent().videoPanel).toMatchObject({ canPlay: false, canMarkUnsuitable: false, needsScriptReview: true });
    // Coming back to the video step shows no player, no way to open the video and no second mark.
    void app.parent().openVideoStep(RUN);
    await app.host.settle();
    expect(app.parent().step).toBe('video');
    expect(app.shows.player()).toBe(false);
    expect(app.shows.openButton()).toBe(false);
    expect(app.host.control(OFFER)).toBeUndefined();
    expect(app.host.control(CONFIRM)).toBeUndefined();
    expect(app.host.text()).toContain('Bạn đã đánh dấu video chưa phù hợp.');
  });
});

describe('Parent marks a video unsuitable: refusals, network failure and the action identity', () => {
  it.each([
    ['a stale revision', { status: 409, code: 'STALE_REVISION' }, 'Buổi học đã thay đổi. Hãy mở lại buổi học để xem trạng thái mới nhất.'],
    ['the regeneration limit', { status: 409, code: 'VIDEO_REGENERATION_LIMIT_REACHED' }, safeParentFlowErrorMessage({ code: 'VIDEO_REGENERATION_LIMIT_REACHED' })],
  ])('says so after %s, claims no success, and uses a new identity next time', async (_case, fault, message) => {
    const app = await openVideoStep();
    await chooseReason(app);
    app.server.faults.push(fault);
    await app.host.press(CONFIRM);
    expect(app.shows.alert()).toBe(message);
    expect(app.parent().step).toBe('video');
    expect(app.parent().contextRun?.run_state).toBe('VIDEO_READY');
    expect(app.shows.openButton()).toBe(true);
    expect(app.host.text()).not.toContain('Bạn đã đánh dấu video chưa phù hợp.');
    expect(app.host.control(CONFIRM)?.props.disabled).toBe(false);
    await app.host.press(CONFIRM);
    const [first, second] = app.server.marks();
    expect(second.headers['Idempotency-Key']).not.toBe(first.headers['Idempotency-Key']);
    expect(app.parent().step).toBe('story');
  });

  it.each<[string, Fault]>([
    ['a network failure', 'offline'],
    ['a rate limit', { status: 429, code: 'RATE_LIMITED' }],
    ['a server error', { status: 503, code: 'STORAGE_UNAVAILABLE' }],
  ])('keeps the video state and reuses the same identity after %s', async (_case, fault) => {
    const app = await openVideoStep();
    await chooseReason(app);
    app.server.faults.push(fault);
    await app.host.press(CONFIRM);
    expect(app.shows.alert()).not.toBe('');
    expect(app.parent().step).toBe('video');
    expect(app.parent().contextRun?.run_state).toBe('VIDEO_READY');
    expect(app.host.control(CONFIRM)?.props.disabled).toBe(false);
    await app.host.press(CONFIRM);
    const [first, second] = app.server.marks();
    expect(second.headers['Idempotency-Key']).toBe(first.headers['Idempotency-Key']);
    expect(second.body).toEqual(first.body);
    expect(app.parent().step).toBe('story');
  });

  it('uses a new identity when the reason changes after a failure', async () => {
    const app = await openVideoStep();
    await chooseReason(app);
    app.server.faults.push('offline', 'offline');
    await app.host.press(CONFIRM);
    await app.host.press(VIDEO_REASON_LABELS[VIDEO_REASON_CODES[0]]);
    await app.host.press(CONFIRM);
    const [first, second] = app.server.marks();
    expect(second.headers['Idempotency-Key']).not.toBe(first.headers['Idempotency-Key']);
  });

  it('sends no mark when the run cannot be read first', async () => {
    const app = await openVideoStep();
    await chooseReason(app);
    app.server.offline = true;
    await app.host.press(CONFIRM);
    expect(app.server.marks()).toHaveLength(0);
    expect(app.shows.alert()).toBe(safeParentFlowErrorMessage({ code: 'NETWORK_ERROR' }));
    expect(app.parent().step).toBe('video');
    expect(app.shows.openButton()).toBe(true);
  });

  it('reloads after a stale refusal and drops the video and the form when the run moved on', async () => {
    const app = await openVideoStep();
    await app.host.press(OPEN_VIDEO);
    await chooseReason(app);
    app.server.faults.push('changed-elsewhere');
    await app.host.press(CONFIRM);
    expect(app.server.marks()).toHaveLength(1);
    expect(app.parent().contextRun?.run_state).toBe('SCRIPT_REVIEW');
    expect(app.parent().playback).toBeNull();
    expect(app.parent().markingUnsuitable).toBe(false);
    expect(app.host.control(CONFIRM)).toBeUndefined();
  });

  it('shows no video and no mark form once it learns that a lost answer had marked the video', async () => {
    const app = await openVideoStep();
    await chooseReason(app);
    app.server.faults.push('answer-lost');
    await app.host.press(CONFIRM);
    expect(app.shows.alert()).toBe(safeParentFlowErrorMessage({ code: 'NETWORK_ERROR' }));
    await app.host.press(CONFIRM);
    expect(app.server.marks()).toHaveLength(1);
    expect(app.parent().contextRun?.run_state).toBe('SCRIPT_REVIEW');
    expect(app.shows.player()).toBe(false);
    expect(app.shows.openButton()).toBe(false);
    // There is no ready video any more, so the screen must not keep asking to mark one.
    expect(app.host.control(CONFIRM)).toBeUndefined();
    expect(app.host.text()).not.toContain(QUESTION);
  });
});

describe('Parent marks a video unsuitable: reason codes against the backend golden contract', () => {
  it('knows exactly the reason codes of the contract', () => {
    expect([...VIDEO_REASON_CODES].sort()).toEqual([...goldenCodes].sort());
  });

  it('gets every reason offered on screen accepted', async () => {
    const refused: string[] = [];
    for (const code of VIDEO_REASON_CODES) {
      const app = await openVideoStep();
      await chooseReason(app, VIDEO_REASON_LABELS[code]);
      await app.host.press(CONFIRM);
      if (app.parent().contextRun?.run_state !== 'SCRIPT_REVIEW') {
        refused.push(`${VIDEO_REASON_LABELS[code]} -> ${String(app.server.marks()[0]?.body?.reason_code)}`);
      }
    }
    expect(refused).toEqual([]);
  });
});
