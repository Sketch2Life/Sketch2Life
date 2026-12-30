import { parentConfig } from '../config';
import { readLearningPath } from '../../application/learningPathViewModel';
import { ParentApplicationError, type ParentApplicationErrorMetadata, type ParentSafeFieldError } from '../../application/ParentApplicationError';
import type { ParentCapabilityId } from '../../application/ports/ParentCapabilityPorts';
import type {
  AuthTokenPort,
  ParentActionIdentity,
  ParentApiPort,
  ParentDrawingMediaType,
} from '../../application/ports/ParentPorts';
import type {
  ConsentPolicy,
  LessonDetail,
  LessonInvitation,
  LessonSummary,
  ParentCandidate,
  ParentActivityListV1,
  ParentActivitySuggestionSetV1,
  ParentActivitySelectionRequestV1,
  ParentCustomSubjectValidationV1,
  ParentDrawingSubjectSuggestionSetV1,
  ParentSubjectRoleV1,
  ParentTopicSuggestionSetV1,
  ParentGroupInvitation,
  ParentLessonDeliveryPage,
  ParentNotification,
  ParentNotificationPage,
  ParentNotificationReadAllV1,
  ParentProfile,
  ParentProfileCreateV1,
  ParentProfileDeletePendingV1,
  ParentProfilePageV1,
  ParentProfilePatchV1,
  ParentProfileRecordV1,
  ParentProfileReferenceV1,
  ParentProfileViewV1,
  ParentProfileShareGrant,
  ParentProfileSharePage,
  ParentRunLifecycleReceipt,
  ParentStoryRunLifecycleEnvelopeV1,
  ParentStoryRunResultV1,
  ParentActiveStoryRunEnvelopeV1,
  ParentStoryRunHistoryPage,
  ParentVideoQuota,
  ParentQuotaProduct,
  ParentQuotaInvoicePage,
  ParentQuotaPaymentSettings,
  ParentQuotaCheckoutResult,
  ParentQuotaReconcileResult,
  ParentQuotaCancelResult,
  ParentStoryContextConfirmationV1,
  ParentStoryRevisionResultV1,
  ParentStoryRunCreateV1,
  ParentStoryRunEnvelopeV1,
  ParentDrawingAnalysisResumeV1,
  ParentStoryRunV1,
  ParentStoryScriptConfirmationV1,
  ParentStorySubjectConfirmationAcceptedV1,
  ParentPlaybackSourceV1,
  ParentPlaybackTokenResponseV1,
  ParentRunAssetAcceptedV1,
  ParentRunIdeaAcceptedV1,
  ParentRunIdeaRequestV1,
  ParentRunTranscriptV1,
  ParentStoryRewriteAcceptedV1,
  ParentStoryRewriteRequestV1,
  ParentTranscriptConfirmedV1,
  ParentVideoGenerationAcceptedV1,
  ParentVideoRequestV1,
  ParentVideoUnsuitableRequestV1,
  StoryRun,
} from '../../domain/types';
import type { ParentPaymentProvider } from '../../application/parentQuota';
import {
  readContextEntryEnvelope,
  readContextEntryPage,
  readLessonFeedback,
  readLessonFeedbackReplyPage,
  readLessonFeedbackState,
  readParentGroupMembership,
  readParentGroupMembershipPage,
  CONTEXT_SOURCE_KIND,
  type ContextEntry,
  type ContextEntryKind,
  type ContextEntryPage,
  type LessonFeedback,
  type LessonFeedbackReplyPage,
  type ParentGroupMembership,
  type ParentGroupMembershipPage,
} from '../../application/parentFamily';
import {
  readShareDeliveryPage,
  readShareGrant,
  readShareGrantPage,
  type ShareDeliveryPage,
  type ShareField,
  type ShareGrant,
  type ShareGrantPage,
} from '../../application/parentShares';
import {
  readParentQuotaCancelResult,
  readParentQuotaCheckoutResult,
  readParentQuotaInvoices,
  readParentQuotaPaymentSettings,
  readParentQuotaProducts,
  readParentQuotaReconcileResult,
  readParentVideoQuota,
} from '../../application/parentQuota';
import type { SharedGuideItemV1, SvgTopicStrokeGuideDraftV1 } from '../../domain/svgGuide';
import { buildPlaybackSource, isPlaybackGrantForRun } from '../../application/parentPhaseB';
import {
  readNotificationPageV1,
  readNotificationReadAllV1,
  readNotificationV1,
} from '../../application/parentNotifications';

const PHASE_A_ACTIVITY_ERROR_CODES = new Set([
  'AUTH_REQUIRED', 'INVALID_TOKEN', 'INVALID_REQUEST', 'INVALID_IDEMPOTENCY_KEY',
  'RESOURCE_NOT_FOUND', 'INVALID_STATE_TRANSITION', 'STALE_REVISION', 'SUBJECT_NOT_CONFIRMED',
  'PARENT_ACTIVITY_SELECTION_REQUIRED', 'PARENT_STORY_RUN_STORE_UNAVAILABLE', 'DEPENDENCY_UNAVAILABLE',
]);

export class ParentApiError extends ParentApplicationError {
  constructor(code: string, requestId: string, status?: number, metadata: ParentApplicationErrorMetadata = {}) {
    super(code, apiErrorMessage(code), requestId, status, metadata);
    this.name = 'ParentApiError';
  }
}

/** Firebase answers that mean this session can no longer be used; anything else is a transient failure. */
const SESSION_LOST_CODES = new Set([
  'AUTH_REQUIRED', 'TOKEN_EXPIRED', 'INVALID_REFRESH_TOKEN', 'INVALID_GRANT_TYPE',
  'USER_DISABLED', 'USER_NOT_FOUND', 'MISSING_REFRESH_TOKEN',
]);

/** Turns a failed `getIdToken()` into the right API error: no session is a 401, a network failure is not. */
export function tokenFailure(error: unknown, requestId: string): ParentApiError {
  const code = typeof error === 'object' && error !== null ? (error as { code?: unknown }).code : undefined;
  return typeof code === 'string' && SESSION_LOST_CODES.has(code)
    ? new ParentApiError('AUTH_REQUIRED', requestId, 401)
    : new ParentApiError('NETWORK_ERROR', requestId);
}

export class ParentApiUnavailableError extends ParentApiError {
  readonly state = 'unavailable' as const;
  readonly reason = 'route-not-in-be-handoff' as const;

  constructor(readonly capability: ParentCapabilityId) {
    super('CAPABILITY_UNAVAILABLE', 'local-unavailable');
    this.name = 'ParentApiUnavailableError';
  }
}

export class ParentApi implements ParentApiPort {
  constructor(
    private readonly auth: AuthTokenPort,
    private readonly fetcher: typeof fetch = (input, init) => fetch(input, init),
    private readonly apiBaseUrl: string = parentConfig.apiBaseUrl,
  ) {}

  getConsentPolicy() {
    return this.unavailable<{ request_id: string; policy: ConsentPolicy }>('consent');
  }

  listProfiles() {
    return this.unavailable<{ request_id: string; profiles: ParentProfile[] }>('profiles');
  }

  listProfilesV1(limit = 25, cursor?: string | null) {
    if (!Number.isInteger(limit) || limit < 1 || limit > 100) {
      return Promise.reject(new ParentApiError('INVALID_LIMIT', 'local-request'));
    }
    const query = new URLSearchParams({ limit: String(limit) });
    if (cursor !== undefined && cursor !== null) query.set('cursor', cursor);
    return this.request<ParentProfilePageV1>(`/v1/parent/profiles?${query.toString()}`, 'GET');
  }

  getProfileV1(profileId: string) {
    return this.request<ParentProfileRecordV1>(`/v1/parent/profiles/${encodeURIComponent(profileId)}`, 'GET');
  }

  createProfileV1(input: ParentProfileCreateV1, actionIdentity: ParentActionIdentity) {
    assertIdempotencyKey(actionIdentity, 128, true);
    return this.request<ParentProfileReferenceV1>(
      '/v1/parent/profiles',
      'POST',
      input,
      30_000,
      { 'Idempotency-Key': actionIdentity },
    );
  }

  patchProfileV1(profileId: string, input: ParentProfilePatchV1, actionIdentity: ParentActionIdentity) {
    assertIdempotencyKey(actionIdentity, 128, true);
    return this.request<ParentProfileViewV1>(
      `/v1/parent/profiles/${encodeURIComponent(profileId)}`,
      'PATCH',
      input,
      30_000,
      { 'Idempotency-Key': actionIdentity },
    );
  }

  requestProfileDeletionV1(profileId: string, actionIdentity: ParentActionIdentity) {
    assertIdempotencyKey(actionIdentity, 128, true);
    return this.request<ParentProfileDeletePendingV1>(
      `/v1/parent/profiles/${encodeURIComponent(profileId)}`,
      'DELETE',
      undefined,
      30_000,
      { 'Idempotency-Key': actionIdentity },
    );
  }

  createProfile(input: {
    age_months: number;
    display_name: string;
    interests_summary: string;
    consent_accepted: true;
    consent_policy_version: string;
  }) {
    void input;
    return this.unavailable<{ request_id: string; profile: ParentProfile }>('profiles');
  }

  updateProfile(profileId: string, input: {
    expected_revision: number;
    age_months: number;
    display_name: string;
    interests_summary: string;
  }) {
    void profileId;
    void input;
    return this.unavailable<{ request_id: string; profile: ParentProfile }>('profiles');
  }

  grantAuthorization(profileId: string, policyVersion: string) {
    void profileId;
    void policyVersion;
    return this.unavailable<{ request_id: string; profile: ParentProfile }>('consent');
  }

  revokeAuthorization(profileId: string) {
    void profileId;
    return this.unavailable<{ request_id: string; profile: ParentProfile }>('consent');
  }

  archiveProfile(profileId: string) {
    void profileId;
    return this.unavailable<{ request_id: string; profile: ParentProfile }>('profiles');
  }

  getActiveStoryRun() {
    return this.unavailable<{ request_id: string; story_run: StoryRun | null }>('story-creation');
  }

  getStoryRun(runId: string) {
    void runId;
    return this.unavailable<{ request_id: string; story_run: StoryRun }>('story-creation');
  }

  getActiveStoryRunV1() {
    return this.request<ParentActiveStoryRunEnvelopeV1>('/v1/story-runs/active/current', 'GET');
  }

  getStoryRunV1(runId: string) {
    return this.request<ParentStoryRunResultV1>(`/v1/story-runs/${encodeURIComponent(runId)}`, 'GET');
  }

  listActivitiesV1(runId: string) {
    const query = new URLSearchParams({ story_run_id: runId });
    return this.request<ParentActivityListV1>(`/v1/activities?${query.toString()}`, 'GET');
  }

  suggestActivitiesV1(runId: string, expectedUnderstandingRevision: number, actionIdentity: ParentActionIdentity) {
    assertVisibleAsciiKey(actionIdentity);
    return this.request<ParentActivitySuggestionSetV1>(
      `/api/parent/v1/ai/story-runs/${encodeURIComponent(runId)}/activity-suggestions`,
      'POST',
      // A reopened app or a reload takes the set the run already has instead of generating a second one.
      { expected_understanding_revision: expectedUnderstandingRevision, reuse_latest: true },
      1_850_000,
      { 'Idempotency-Key': actionIdentity },
    );
  }

  selectActivityV1(runId: string, input: ParentActivitySelectionRequestV1, actionIdentity: ParentActionIdentity) {
    assertVisibleAsciiKey(actionIdentity);
    return this.request<ParentStoryRunEnvelopeV1>(
      `/v1/story-runs/${encodeURIComponent(runId)}/activity-selection`,
      'POST',
      input,
      30_000,
      { 'Idempotency-Key': actionIdentity },
    ).then(liveRunOrLifecycleError);
  }

  createStoryRunV1(input: ParentStoryRunCreateV1, actionIdentity: ParentActionIdentity) {
    assertVisibleAsciiKey(actionIdentity);
    return this.request<ParentStoryRunEnvelopeV1>(
      '/v1/story-runs',
      'POST',
      {
        parent_profile_id: input.parent_profile_id,
        topic: input.topic,
        adult_confirmed_idea: input.adult_confirmed_idea,
        ...(input.lesson_version === undefined ? {} : { lesson_version: input.lesson_version === null ? null : {
          lesson_id: input.lesson_version.lesson_id,
          version_id: input.lesson_version.version_id,
          content_sha256: input.lesson_version.content_sha256,
        } }),
      },
      30_000,
      { 'Idempotency-Key': actionIdentity },
    );
  }

  confirmStoryRunContextV1(runId: string, input: ParentStoryContextConfirmationV1, actionIdentity: ParentActionIdentity) {
    assertVisibleAsciiKey(actionIdentity);
    return this.request<ParentStoryRunEnvelopeV1>(
      `/v1/story-runs/${encodeURIComponent(runId)}/context-confirmation`,
      'POST',
      input,
      30_000,
      { 'Idempotency-Key': actionIdentity },
    ).then(liveRunOrLifecycleError);
  }

  confirmStoryRunSubjectV1(
    runId: string,
    revision: number,
    subject: string,
    actionIdentity: ParentActionIdentity,
    subjectRoles?: ParentSubjectRoleV1[],
  ) {
    assertVisibleAsciiKey(actionIdentity);
    return this.request<ParentStorySubjectConfirmationAcceptedV1>(
      `/v1/story-runs/${encodeURIComponent(runId)}/subject-confirmation`,
      'POST',
      {
        expected_understanding_revision: revision,
        confirmed_subject: subject,
        ...(subjectRoles && subjectRoles.length > 0 ? { subject_roles: subjectRoles } : {}),
      },
      30_000,
      { 'Idempotency-Key': actionIdentity },
    ).then(liveRunOrLifecycleError);
  }

  confirmStoryRunScriptV1(runId: string, revision: number, sha256: string, actionIdentity: ParentActionIdentity) {
    assertVisibleAsciiKey(actionIdentity);
    return this.request<ParentStoryScriptConfirmationV1>(
      `/v1/story-runs/${encodeURIComponent(runId)}/script-confirmation`,
      'POST',
      { expected_revision: revision, story_sha256: sha256 },
      30_000,
      { 'Idempotency-Key': actionIdentity },
    ).then(liveRunOrLifecycleError);
  }

  createStoryRevisionV1(
    runId: string,
    revision: number,
    rewriteInstruction: string | undefined,
    actionIdentity: ParentActionIdentity,
  ) {
    assertIdempotencyKey(actionIdentity, 200);
    return this.request<ParentStoryRevisionResultV1>(
      `/api/parent/v1/ai/story-runs/${encodeURIComponent(runId)}/story-revisions`,
      'POST',
      {
        expected_understanding_revision: revision,
        ...(rewriteInstruction?.trim() ? { rewrite_instruction: rewriteInstruction.trim() } : {}),
      },
      1_850_000,
      { 'Idempotency-Key': actionIdentity },
    ).then(liveRunOrLifecycleError);
  }

  /** FEAT-099: the pictures of one story revision's scenes; an empty list when there are none. */
  getSceneStillsV1(runId: string, revisionId: string, redraw = false) {
    const query = new URLSearchParams({ story_revision_id: revisionId });
    if (redraw) query.set('redraw', 'true'); // the drawn subject is redrawn: slow the first time
    return this.request<unknown>(`/api/parent/v1/ai/story-runs/${encodeURIComponent(runId)}/scene-stills?${query.toString()}`, 'GET', undefined, redraw ? 300_000 : 60_000);
  }

  /** FEAT-081 C3b: the caller's run history, 25 per page, newest first (summary only). */
  listStoryRuns(profileId?: string, cursor?: string | null) {
    const query = new URLSearchParams({ limit: '25' });
    if (cursor) query.set('cursor', cursor);
    if (profileId) query.set('parent_profile_id', profileId);
    return this.request<ParentStoryRunHistoryPage>(`/v1/story-runs?${query.toString()}`, 'GET', undefined, 30_000);
  }

  cancelStoryRun(runId: string) {
    void runId;
    return this.unavailable<ParentRunLifecycleReceipt>('run-history');
  }

  deleteStoryRun(runId: string) {
    void runId;
    return this.unavailable<ParentRunLifecycleReceipt>('run-history');
  }

  /** FR-C-08 cancel: 202 with the lifecycle projection. The key is 1 to 128 printable ASCII characters. */
  cancelStoryRunV1(runId: string, expectedRevision: number, actionIdentity: ParentActionIdentity) {
    assertVisibleAsciiKey(actionIdentity);
    return this.request<ParentStoryRunLifecycleEnvelopeV1>(
      `/v1/story-runs/${encodeURIComponent(runId)}/cancel`,
      'POST',
      { expected_revision: expectedRevision },
      30_000,
      { 'Idempotency-Key': actionIdentity },
    );
  }

  /** FR-C-08 delete of a COMPLETED, FAILED or ABANDONED run: 202 with the lifecycle projection; the request has no body. */
  deleteStoryRunV1(runId: string, actionIdentity: ParentActionIdentity) {
    assertVisibleAsciiKey(actionIdentity);
    return this.request<ParentStoryRunLifecycleEnvelopeV1>(
      `/v1/story-runs/${encodeURIComponent(runId)}`,
      'DELETE',
      undefined,
      30_000,
      { 'Idempotency-Key': actionIdentity },
    );
  }

  /**
   * T-2b (SRS l.1664): attaches a completed `RUN_ARTWORK` upload to the run as its drawing. 202, no job
   * reference; the analysis is followed through `GET /v1/story-runs/{id}`. The key is 1 to 128 visible ASCII.
   */
  attachRunAssetV1(runId: string, assetRef: string, expectedRunRevision: number | null, actionIdentity: ParentActionIdentity) {
    assertVisibleAsciiKey(actionIdentity);
    return this.request<ParentRunAssetAcceptedV1>(
      `/v1/story-runs/${encodeURIComponent(runId)}/assets`,
      'POST',
      { asset_ref: assetRef, ...(expectedRunRevision === null ? {} : { expected_run_revision: expectedRunRevision }) },
      30_000,
      { 'Idempotency-Key': actionIdentity },
    ).then(liveRunOrLifecycleError);
  }

  /** Retry dispatch of the already attached queued drawing; never uploads or resends its image. */
  resumeDrawingAnalysisV1(runId: string, inputRevision: number) {
    return this.request<ParentDrawingAnalysisResumeV1>(
      `/v1/story-runs/${encodeURIComponent(runId)}/drawing-analysis/resume`,
      'POST',
      { expected_input_revision: inputRevision },
      30_000,
    );
  }

  /** T-2c (SRS l.1665): text and/or `audio_ref`, or one transcript correction. 202; the ASR job reference is parked (Q-J). */
  addRunIdeaV1(runId: string, input: ParentRunIdeaRequestV1, actionIdentity: ParentActionIdentity) {
    assertVisibleAsciiKey(actionIdentity);
    return this.request<ParentRunIdeaAcceptedV1>(
      `/v1/story-runs/${encodeURIComponent(runId)}/idea`,
      'POST',
      input,
      30_000,
      { 'Idempotency-Key': actionIdentity },
    ).then(liveRunOrLifecycleError);
  }

  /** T-2c: the adult's read of the current transcript (a child's words: `no-store` on the server, never logged here). */
  getRunTranscriptV1(runId: string) {
    return this.request<ParentRunTranscriptV1>(`/v1/story-runs/${encodeURIComponent(runId)}/transcript`, 'GET');
  }

  /** T-2c (TD-04): confirms one exact transcript revision and hash. 200. */
  confirmRunTranscriptV1(runId: string, revision: number, sha256: string, actionIdentity: ParentActionIdentity) {
    assertVisibleAsciiKey(actionIdentity);
    return this.request<ParentTranscriptConfirmedV1>(
      `/v1/story-runs/${encodeURIComponent(runId)}/transcript-confirmation`,
      'POST',
      { expected_transcript_revision: revision, transcript_sha256: sha256, confirmed: true },
      30_000,
      { 'Idempotency-Key': actionIdentity },
    ).then(liveRunOrLifecycleError);
  }

  /** T-2d (SRS l.1668, FR-P-07): one more story revision, asynchronous. 202; 409 `STORY_REWRITE_LIMIT_REACHED` at the cap. */
  createStoryRewriteV1(runId: string, input: ParentStoryRewriteRequestV1, actionIdentity: ParentActionIdentity) {
    assertVisibleAsciiKey(actionIdentity);
    return this.request<ParentStoryRewriteAcceptedV1>(
      `/v1/story-runs/${encodeURIComponent(runId)}/story-rewrites`,
      'POST',
      input,
      30_000,
      { 'Idempotency-Key': actionIdentity },
    ).then(liveRunOrLifecycleError);
  }

  /** T-1a (SRS l.1670): asks for a video of the confirmed script. 202 `ADMISSION_PENDING` or `ACCEPTED`. */
  requestVideoGenerationV1(runId: string, input: ParentVideoRequestV1, actionIdentity: ParentActionIdentity) {
    assertVisibleAsciiKey(actionIdentity);
    return this.request<ParentVideoGenerationAcceptedV1>(
      `/v1/story-runs/${encodeURIComponent(runId)}/video-generations`,
      'POST',
      input,
      30_000,
      { 'Idempotency-Key': actionIdentity },
    ).then(liveRunOrLifecycleError);
  }

  /** T-1b (SRS l.1671): marks the current ready video unsuitable; the run returns to the script review. 200 run envelope. */
  markVideoUnsuitableV1(runId: string, input: ParentVideoUnsuitableRequestV1, actionIdentity: ParentActionIdentity) {
    assertVisibleAsciiKey(actionIdentity);
    return this.request<ParentStoryRunEnvelopeV1>(
      `/v1/story-runs/${encodeURIComponent(runId)}/video-unsuitable`,
      'POST',
      input,
      30_000,
      { 'Idempotency-Key': actionIdentity },
    ).then(liveRunOrLifecycleError);
  }

  /** T-1b (SRS l.1672): finishes the run at `VIDEO_READY`; not a video approval. 200 run envelope. */
  completeRunV1(runId: string, expectedRevision: number, actionIdentity: ParentActionIdentity) {
    assertVisibleAsciiKey(actionIdentity);
    return this.request<ParentStoryRunEnvelopeV1>(
      `/v1/story-runs/${encodeURIComponent(runId)}/complete`,
      'POST',
      { expected_revision: expectedRevision },
      30_000,
      { 'Idempotency-Key': actionIdentity },
    ).then(liveRunOrLifecycleError);
  }

  /**
   * T-1c (SRS l.1676, l.1691-1693): issues a short-lived grant and returns what a native player needs. The
   * grant is a bearer secret: it travels only in the `X-Playback-Token` header, never in a URL, a log or an
   * error. The address is rebuilt from the configured base URL and the run id; a `stream_path` that names
   * anything else is refused, so the Firebase bearer can never be sent to another host. One 1-byte ranged
   * read proves the grant works; a 401 means the grant (or the session) expired, and the grant is issued
   * once more before giving up. A 401 on the second issue is the session and surfaces as such.
   */
  async openPlaybackV1(runId: string): Promise<ParentPlaybackSourceV1> {
    const issued = await this.issuePlaybackTokenV1(runId);
    const first = await this.probePlayback(runId, issued);
    if (first.ok) return first.source;
    if (first.status !== 401) throw first.error;
    const reissued = await this.issuePlaybackTokenV1(runId);
    const second = await this.probePlayback(runId, reissued);
    if (second.ok) return second.source;
    // The session was valid (the grant was issued twice) but the stream still refuses the grant: not a sign-in problem.
    if (second.status === 401) throw new ParentApiError('PLAYBACK_TOKEN_REJECTED', second.error.requestId ?? 'local-request');
    throw second.error;
  }

  private issuePlaybackTokenV1(runId: string) {
    return this.request<ParentPlaybackTokenResponseV1>(
      `/v1/story-runs/${encodeURIComponent(runId)}/playback-token`,
      'POST',
      undefined,
      30_000,
    );
  }

  private async probePlayback(
    runId: string,
    response: ParentPlaybackTokenResponseV1,
  ): Promise<{ ok: true; source: ParentPlaybackSourceV1 } | { ok: false; status: number; error: ParentApiError }> {
    const requestId = createRequestId();
    const baseUrl = this.apiBaseUrl.replace(/\/+$/, '');
    if (!baseUrl) throw new ParentApiError('API_UNAVAILABLE', requestId);
    const grant = response?.playback;
    if (!isPlaybackGrantForRun(grant, runId)) throw new ParentApiError('INVALID_API_RESPONSE', requestId, 200);
    const source = buildPlaybackSource({ baseUrl, runId, grant, bearer: await this.auth.getIdToken().catch((error: unknown) => { throw tokenFailure(error, requestId); }), nowMs: Date.now() });
    if (!source) throw new ParentApiError('INVALID_API_RESPONSE', requestId, 200);
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 30_000);
    try {
      const probe = await this.fetcher(source.uri, {
        method: 'GET',
        headers: { ...source.headers, 'X-Request-ID': requestId, Range: 'bytes=0-0' },
        signal: controller.signal,
      });
      if (probe.status === 200 || probe.status === 206) {
        await probe.body?.cancel?.().catch(() => undefined);
        return { ok: true, source };
      }
      const payload = await probe.json().catch(() => null) as Record<string, unknown> | null;
      return { ok: false, status: probe.status, error: apiErrorFromResponse(payload, probe.status, requestId, probe.headers) };
    } catch (error) {
      if (error instanceof ParentApiError) throw error;
      if (error instanceof Error && error.name === 'AbortError') throw new ParentApiError('REQUEST_TIMEOUT', requestId, 408);
      throw new ParentApiError('NETWORK_ERROR', requestId);
    } finally {
      clearTimeout(timeout);
    }
  }

  /** The search works on the phone, so every page is read (at most ten of fifty). */
  async listLessons() {
    const path = '/api/lesson-library/v1/me/lessons?source=ALL&limit=50';
    const readPage = (cursor: string | null) => this.request<{ contract: string; items: LessonSummary[]; next_cursor: string | null }>(
      cursor ? `${path}&cursor=${encodeURIComponent(cursor)}` : path, 'GET', undefined, 30_000,
    );
    let page = await readPage(null);
    const items = [...(page.items ?? [])];
    for (let pages = 1; page.next_cursor && pages < 10; pages += 1) {
      page = await readPage(page.next_cursor);
      items.push(...(page.items ?? []));
    }
    return { ...page, items };
  }

  listLessonInvitations() {
    return this.request<{ contract: string; items: LessonInvitation[]; next_cursor: string | null }>(
      '/api/lesson-library/v1/me/lesson-invitations?limit=50',
      'GET',
    );
  }

  // Both the gallery and group screens can retry the same invitation. The path includes the action.
  private readonly invitationKeys = new Map<string, string>();

  private async answerInvitation<T>(path: string, read: (value: unknown) => T | null): Promise<T> {
    const key = this.invitationKeys.get(path) ?? createIdempotencyKey();
    this.invitationKeys.set(path, key);
    try {
      const result = await this.readChecked(path, read, 'POST', undefined, { 'Idempotency-Key': key });
      if (this.invitationKeys.get(path) === key) this.invitationKeys.delete(path);
      return result;
    } catch (cause) {
      if (cause instanceof ParentApiError && cause.status !== undefined
        && cause.status >= 400 && cause.status < 500 && ![408, 429].includes(cause.status)
        && !cause.retryable && this.invitationKeys.get(path) === key) {
        this.invitationKeys.delete(path);
      }
      throw cause;
    }
  }

  acceptLessonInvitation(invitationId: string) {
    return this.answerInvitation(
      `/api/lesson-library/v1/me/lesson-invitations/${encodeURIComponent(invitationId)}/accept`,
      (value) => value,
    );
  }

  declineLessonInvitation(invitationId: string) {
    return this.answerInvitation(
      `/api/lesson-library/v1/me/lesson-invitations/${encodeURIComponent(invitationId)}/decline`,
      (value) => value,
    );
  }

  listParentGroupInvitations() {
    return this.request<{ contract: string; items: ParentGroupInvitation[]; next_cursor: string | null }>(
      '/api/lesson-library/v1/me/parent-group-invitations?limit=50',
      'GET',
    );
  }

  acceptParentGroupInvitation(membershipId: string) {
    return this.answerInvitation(
      `/api/lesson-library/v1/me/parent-group-invitations/${encodeURIComponent(membershipId)}/accept`,
      (value) => value,
    );
  }

  listParentGroupMemberships(): Promise<ParentGroupMembershipPage> {
    return this.readChecked('/api/lesson-library/v1/me/parent-group-memberships?limit=50', readParentGroupMembershipPage);
  }

  declineParentGroupInvitation(membershipId: string): Promise<ParentGroupMembership> {
    return this.answerInvitation(
      `/api/lesson-library/v1/me/parent-group-invitations/${encodeURIComponent(membershipId)}/decline`,
      readParentGroupMembership,
    );
  }

  listParentGroupInvitationPage(): Promise<ParentGroupMembershipPage> {
    return this.readChecked('/api/lesson-library/v1/me/parent-group-invitations?limit=50', readParentGroupMembershipPage);
  }

  listParentGroupLessons(parentGroupId: string) {
    return this.request<{ contract: string; items: LessonSummary[]; next_cursor: string | null }>(
      `/api/lesson-library/v1/me/parent-groups/${encodeURIComponent(parentGroupId)}/lessons?limit=50`,
      'GET',
    );
  }

  /** FEAT-117: which of the parent's own children a group is for. */
  setParentGroupChildren(membershipId: string, profileIds: string[]): Promise<ParentGroupMembership> {
    return this.readChecked(
      `/api/lesson-library/v1/me/parent-group-memberships/${encodeURIComponent(membershipId)}/children`,
      readParentGroupMembership,
      'PUT',
      { contract: 'SetParentGroupChildrenRequestV1', profile_ids: profileIds },
    );
  }

  /** FEAT-115: the Parent's own leave, through the membership route the server already offers. */
  leaveParentGroup(membership: ParentGroupMembership): Promise<ParentGroupMembership> {
    const path = [
      '/api/lesson-library/v1/organizations', encodeURIComponent(membership.organization_id),
      'parent-groups', encodeURIComponent(membership.parent_group_id),
      'members', encodeURIComponent(membership.membership_id),
    ].join('/');
    return this.readChecked(
      path,
      readParentGroupMembership,
      'DELETE',
      undefined,
      { 'Idempotency-Key': createIdempotencyKey(), 'If-Match': `"${membership.revision}"` },
    );
  }

  getLessonFeedbackState(lessonId: string): Promise<{ feedback: LessonFeedback | null }> {
    return this.readChecked(`/api/lesson-library/v1/me/lessons/${encodeURIComponent(lessonId)}/feedback`, readLessonFeedbackState);
  }

  sendLessonFeedback(lessonId: string, feedbackText: string): Promise<LessonFeedback> {
    return this.readChecked(
      `/api/lesson-library/v1/me/lessons/${encodeURIComponent(lessonId)}/feedback`,
      readLessonFeedback,
      'POST',
      { feedback_text: feedbackText },
      { 'Idempotency-Key': createIdempotencyKey() },
    );
  }

  listLessonFeedbackReplies(lessonId: string): Promise<LessonFeedbackReplyPage> {
    return this.readChecked(
      `/api/lesson-library/v1/me/lessons/${encodeURIComponent(lessonId)}/feedback/replies?limit=50`,
      readLessonFeedbackReplyPage,
    );
  }

  listShareGrants(profileId: string, cursor?: string | null): Promise<ShareGrantPage> {
    const query = new URLSearchParams({ profile_id: profileId, limit: '25' });
    if (cursor) query.set('cursor', cursor);
    return this.readChecked(`/v1/parent/share-grants?${query.toString()}`, readShareGrantPage);
  }

  createShareGrant(profileId: string, fields: ShareField[]): Promise<ShareGrant> {
    return this.readChecked(
      '/v1/parent/share-grants',
      readShareGrant,
      'POST',
      { profile_id: profileId, granted_fields: fields },
      { 'Idempotency-Key': createIdempotencyKey() },
    );
  }

  revokeShareGrant(grantId: string, revision: number): Promise<ShareGrant> {
    return this.readChecked(
      `/v1/parent/share-grants/${encodeURIComponent(grantId)}/revoke`,
      readShareGrant,
      'POST',
      undefined,
      { 'Idempotency-Key': createIdempotencyKey(), 'If-Match': `"${revision}"` },
    );
  }

  listShareDeliveries(grantId: string, cursor?: string | null): Promise<ShareDeliveryPage> {
    const query = new URLSearchParams({ limit: '25' });
    if (cursor) query.set('cursor', cursor);
    return this.readChecked(
      `/v1/parent/share-grants/${encodeURIComponent(grantId)}/deliveries?${query.toString()}`,
      readShareDeliveryPage,
    );
  }

  listContextEntries(profileId: string): Promise<ContextEntryPage> {
    return this.readChecked(`/v1/parent/profiles/${encodeURIComponent(profileId)}/context-entries?limit=50`, readContextEntryPage);
  }

  createContextEntry(
    profileId: string,
    input: { kind: ContextEntryKind; text: string; approximateDate?: string | null },
  ): Promise<ContextEntry> {
    return this.readChecked(
      `/v1/parent/profiles/${encodeURIComponent(profileId)}/context-entries`,
      readContextEntryEnvelope,
      'POST',
      {
        entry_kind: input.kind,
        short_text: input.text,
        source_kind: CONTEXT_SOURCE_KIND,
        ...(input.approximateDate ? { approximate_date: input.approximateDate } : {}),
      },
      { 'Idempotency-Key': createIdempotencyKey() },
    );
  }

  getLearningPath() {
    return this.readChecked('/api/parent/v1/learning-path', readLearningPath);
  }

  getLesson(lessonId: string) {
    return this.request<LessonDetail>(`/api/lesson-library/v1/me/lessons/${encodeURIComponent(lessonId)}`, 'GET');
  }

  /** FEAT-118: the lesson as view-only slides made of blocks. */
  getLessonSlides(lessonId: string) {
    return this.request<unknown>(`/api/lesson-library/v1/me/lessons/${encodeURIComponent(lessonId)}/slides`, 'GET');
  }

  listTopicSuggestions(draftId: string, excludedSetIds: string[], requestId: string) {
    const query = new URLSearchParams({ draft_id: draftId, request_id: requestId });
    excludedSetIds.forEach((setId) => query.append('exclude_set_ids', setId));
    return this.request<ParentTopicSuggestionSetV1>(`/api/parent/v1/topics/suggestions?${query.toString()}`, 'GET');
  }

  /** Where the photograph of a subject is fetched from (FEAT-113). */
  async guidePhotoSource(photoId: string): Promise<{ uri: string; headers: Record<string, string> }> {
    const baseUrl = this.apiBaseUrl.replace(/\/+$/, '');
    if (!baseUrl) throw new Error('Thiếu SKETCH2LIFE_MOBILE_API_BASE_URL trong .env gốc.');
    return {
      uri: `${baseUrl}/api/parent/v1/guide-photo/${encodeURIComponent(photoId)}.jpg`,
      headers: { Authorization: `Bearer ${await this.auth.getIdToken()}` },
    };
  }

  /** Where a short clip shown with a drawing guide is fetched from (FEAT-113). */
  async guideVideoSource(videoId: string): Promise<{ uri: string; headers: Record<string, string> }> {
    const baseUrl = this.apiBaseUrl.replace(/\/+$/, '');
    if (!baseUrl) throw new Error('Thiếu SKETCH2LIFE_MOBILE_API_BASE_URL trong .env gốc.');
    return {
      uri: `${baseUrl}/api/parent/v1/guide-video/${encodeURIComponent(videoId)}.webm`,
      headers: { Authorization: `Bearer ${await this.auth.getIdToken()}` },
    };
  }

  /** Where one recorded clip of a drawing guide is fetched from (FEAT-113); the bearer travels in headers. */
  async guideAudioSource(clipId: string): Promise<{ uri: string; headers: Record<string, string> }> {
    const baseUrl = this.apiBaseUrl.replace(/\/+$/, '');
    if (!baseUrl) throw new Error('Thiếu SKETCH2LIFE_MOBILE_API_BASE_URL trong .env gốc.');
    return {
      uri: `${baseUrl}/api/parent/v1/guide-audio/${encodeURIComponent(clipId)}.wav`,
      headers: { Authorization: `Bearer ${await this.auth.getIdToken()}` },
    };
  }

  listDrawingSubjectSuggestions(input: {
    draftId: string;
    topicId: string;
    topic: string;
    excludedSetIds: string[];
    excludedSubjects?: string[];
    requestId: string;
  }) {
    const query = new URLSearchParams({ draft_id: input.draftId, request_id: input.requestId, topic: input.topic });
    input.excludedSetIds.forEach((setId) => query.append('exclude_set_ids', setId));
    (input.excludedSubjects ?? []).forEach((subject) => query.append('exclude_subjects', subject));
    return this.request<ParentDrawingSubjectSuggestionSetV1>(
      `/api/parent/v1/topics/${encodeURIComponent(input.topicId)}/drawing-subject-suggestions?${query.toString()}`,
      'GET',
    );
  }

  validateCustomSubject(input: { topicId: string; topic: string; subject: string }) {
    return this.request<ParentCustomSubjectValidationV1>(
      '/api/parent/v1/topics/custom-subject-validation',
      'POST',
      { topic_id: input.topicId, topic: input.topic, subject: input.subject },
    );
  }

  getPathGuide(packKey: string) {
    return this.request<SvgTopicStrokeGuideDraftV1>(
      `/api/parent/v1/learning-path/${encodeURIComponent(packKey)}/guide`, 'GET',
    );
  }

  async sharedGuides(): Promise<SharedGuideItemV1[]> {
    const response = await this.request<{ items: SharedGuideItemV1[] }>('/api/parent/v1/guide-library', 'GET');
    return Array.isArray(response?.items) ? response.items : [];
  }

  openSharedGuide(item: SharedGuideItemV1) {
    return this.request<SvgTopicStrokeGuideDraftV1>(`/api/parent/v1/guide-library/${item.kind}/${encodeURIComponent(item.id)}`, 'GET', undefined, 60_000);
  }

  generateSketchGuide(topic: string, intendedSubject?: string) {
    return this.request<SvgTopicStrokeGuideDraftV1>('/api/parent/v1/ai/sketch-guides', 'POST', {
      contract: 'SvgTopicStrokeGuideRequestV1',
      topic,
      intended_subject: intendedSubject,
    }, 60_000);
  }

  createStoryRun(input: {
    parent_profile_id: string;
    expected_profile_revision_id: string;
    consent_policy_version: string;
    topic: string;
    adult_confirmed_idea: string;
    context_confirmed: true;
    lesson_id?: string;
    lesson_version_id?: string;
  }) {
    void input;
    return this.unavailable<{ request_id: string; story_run: StoryRun }>('story-creation');
  }

  analyzeDrawing(storyRunId: string, imageBase64: string, mediaType: ParentDrawingMediaType) {
    return this.request<{
      request_id: string;
      modal_call_id?: string;
      candidate?: ParentCandidate;
      run_input_revision?: number;
      understanding_revision?: number;
    }>('/api/parent/v1/ai/drawing-understandings', 'POST', {
      story_run_id: storyRunId,
      image_base64: imageBase64,
      media_type: mediaType,
    }, 1_850_000);
  }

  confirmSubject(storyRunId: string, revision: number, subject: string) {
    void storyRunId;
    void revision;
    void subject;
    return this.unavailable<{ request_id: string; story_run_id: string; understanding_revision: number; decision: string }>('story-creation');
  }

  generateStory(storyRunId: string, revision: number, rewriteInstruction?: string) {
    return this.request<{
      request_id: string;
      modal_call_id?: string;
      story?: unknown;
      story_sha256?: string;
      story_run?: StoryRun;
    }>(`/api/parent/v1/ai/story-runs/${encodeURIComponent(storyRunId)}/story-revisions`, 'POST', {
      expected_understanding_revision: revision,
      ...(rewriteInstruction?.trim() ? { rewrite_instruction: rewriteInstruction.trim() } : {}),
    }, 1_850_000);
  }

  confirmStory(storyRunId: string, revision: number, sha256: string) {
    void storyRunId;
    void revision;
    void sha256;
    return this.unavailable<{ request_id: string; story_run: StoryRun }>('story-creation');
  }

  listProfileShares(profileId: string) {
    void profileId;
    return this.unavailable<ParentProfileSharePage>('profile-sharing');
  }

  createProfileShare(profileId: string, teacherSubject: string) {
    void profileId;
    void teacherSubject;
    return this.unavailable<{ request_id: string; grant: ParentProfileShareGrant }>('profile-sharing');
  }

  revokeProfileShare(profileId: string, grantId: string) {
    void profileId;
    void grantId;
    return this.unavailable<{ request_id: string; grant: ParentProfileShareGrant }>('profile-sharing');
  }

  listLessonDeliveries(profileId: string, cursor?: string | null) {
    void profileId;
    void cursor;
    return this.unavailable<ParentLessonDeliveryPage>('lesson-history');
  }

  submitLessonFeedback(occurrenceId: string, profileId: string, feedbackText: string) {
    void occurrenceId;
    void profileId;
    void feedbackText;
    return this.unavailable<{
      contract: 'LessonDeliveryFeedbackV1';
      feedback_id: string;
      feedback_text: string;
      created_at: string;
      updated_at: string;
    }>('lesson-history');
  }

  listNotifications(cursor?: string | null, limit = 25): Promise<ParentNotificationPage> {
    if (!Number.isInteger(limit) || limit < 1 || limit > 100) {
      return Promise.reject(new ParentApiError('INVALID_LIMIT', 'local-request', 400));
    }
    const query = new URLSearchParams({ limit: String(limit) });
    if (cursor !== undefined && cursor !== null) query.set('cursor', cursor);
    return this.request<unknown>('/v1/notifications?' + query.toString(), 'GET', undefined, 30_000)
      .then((payload) => {
        const page = readNotificationPageV1(payload);
        if (!page) throw new ParentApiError('INVALID_API_RESPONSE', 'local-response', 200);
        return page;
      });
  }

  markNotificationRead(notificationId: string, actionIdentity: ParentActionIdentity): Promise<ParentNotification> {
    assertVisibleAsciiKey(actionIdentity);
    if (!/^[A-Za-z0-9._:-]{1,64}$/.test(notificationId)) {
      return Promise.reject(new ParentApiError('INVALID_REQUEST', 'local-request', 400));
    }
    return this.request<unknown>(
      '/v1/notifications/' + encodeURIComponent(notificationId) + '/read',
      'POST',
      undefined,
      30_000,
      { 'Idempotency-Key': actionIdentity },
    ).then((payload) => {
      const item = readNotificationV1(payload);
      if (!item || item.inbox_item_id !== notificationId || item.read_at === null) {
        throw new ParentApiError('INVALID_API_RESPONSE', 'local-response', 200);
      }
      return item;
    });
  }

  markAllNotificationsRead(actionIdentity: ParentActionIdentity): Promise<ParentNotificationReadAllV1> {
    assertVisibleAsciiKey(actionIdentity);
    return this.request<unknown>(
      '/v1/notifications/read-all',
      'POST',
      undefined,
      30_000,
      { 'Idempotency-Key': actionIdentity },
    ).then((payload) => {
      const receipt = readNotificationReadAllV1(payload);
      if (!receipt) throw new ParentApiError('INVALID_API_RESPONSE', 'local-response', 200);
      return receipt;
    });
  }

  getVideoQuota() {
    return this.readQuota<ParentVideoQuota>(
      '/api/be1/v1/billing/video-quota',
      readParentVideoQuota,
    );
  }

  getQuotaProducts() {
    return this.readQuota<ParentQuotaProduct[]>(
      '/api/be1/v1/billing/video-quota/products',
      readParentQuotaProducts,
    );
  }

  getQuotaInvoices(limit = 50) {
    if (!Number.isInteger(limit) || limit < 1 || limit > 100) {
      return Promise.reject(new ParentApiError('INVALID_LIMIT', 'local-request'));
    }
    const query = new URLSearchParams({ limit: String(limit) });
    return this.readQuota<ParentQuotaInvoicePage>(
      `/api/be1/v1/billing/video-quota/invoices?${query.toString()}`,
      readParentQuotaInvoices,
    );
  }

  getQuotaPaymentSettings() {
    return this.readQuota<ParentQuotaPaymentSettings>(
      '/api/be1/v1/billing/video-quota/payment-settings',
      readParentQuotaPaymentSettings,
    );
  }

  checkoutQuotaProduct(productId: string, provider: ParentPaymentProvider, actionIdentity: ParentActionIdentity) {
    if (!productId.trim()) throw new ParentApiError('INVALID_REQUEST', 'local-request', 400);
    assertVisibleAsciiKey(actionIdentity);
    return this.readQuota<ParentQuotaCheckoutResult>(
      '/api/be1/v1/billing/video-quota/checkout',
      readParentQuotaCheckoutResult,
      'POST',
      { product_id: productId, provider, payment_mode: 'MANUAL', return_target: 'mobile' },
      { 'Idempotency-Key': actionIdentity },
      70_000,
    );
  }

  reconcileQuotaInvoice(invoiceId: string) {
    if (!invoiceId.trim()) throw new ParentApiError('INVALID_REQUEST', 'local-request', 400);
    return this.readQuota<ParentQuotaReconcileResult>(
      `/api/be1/v1/billing/video-quota/invoices/${encodeURIComponent(invoiceId)}/reconcile`,
      readParentQuotaReconcileResult,
      'POST',
      undefined,
      {},
      70_000,
    );
  }

  cancelQuotaInvoice(invoiceId: string) {
    if (!invoiceId.trim()) throw new ParentApiError('INVALID_REQUEST', 'local-request', 400);
    return this.readQuota<ParentQuotaCancelResult>(
      `/api/be1/v1/billing/video-quota/invoices/${encodeURIComponent(invoiceId)}/cancel`,
      readParentQuotaCancelResult,
      'POST',
    );
  }

  private async readQuota<T>(
    path: string,
    reader: (value: unknown) => T | null,
    method: 'GET' | 'POST' = 'GET',
    body?: unknown,
    headers: Record<string, string> = {},
    timeoutMs = 30_000,
  ): Promise<T> {
    const payload = await this.request<unknown>(path, method, body, timeoutMs, headers);
    const result = reader(payload);
    if (result === null) throw new ParentApiError('INVALID_API_RESPONSE', 'local-response', 200);
    return result;
  }

  private async readChecked<T>(
    path: string,
    reader: (value: unknown) => T | null,
    method: 'GET' | 'POST' | 'PUT' | 'DELETE' = 'GET',
    body?: unknown,
    headers: Record<string, string> = {},
  ): Promise<T> {
    const result = reader(await this.request<unknown>(path, method, body, 30_000, headers));
    if (result === null) throw new ParentApiError('INVALID_API_RESPONSE', 'local-response', 200);
    return result;
  }

  private async request<T>(
    path: string,
    method: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE',
    body?: unknown,
    timeoutMs = 30_000,
    additionalHeaders: Record<string, string> = {},
  ): Promise<T> {
    const baseUrl = this.apiBaseUrl.replace(/\/+$/, '');
    if (!baseUrl) throw new Error('Chưa thể kết nối dịch vụ. Hãy liên hệ bộ phận hỗ trợ.');
    const requestId = createRequestId();
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), timeoutMs);
    try {
      // No session is not a network failure: the user has to sign in again.
      const idToken = await this.auth.getIdToken().catch((error: unknown) => { throw tokenFailure(error, requestId); });
      const response = await this.fetcher(`${baseUrl}${path}`, {
        method,
        headers: {
          Authorization: `Bearer ${idToken}`,
          Accept: 'application/json',
          'X-Request-ID': requestId,
          ...additionalHeaders,
          ...(body === undefined ? {} : { 'Content-Type': 'application/json' }),
        },
        ...(body === undefined ? {} : { body: JSON.stringify(body) }),
        signal: controller.signal,
      });
      const payload = await response.json().catch(() => null) as Record<string, unknown> | null;
      if (!response.ok) {
        const activityErrorCodes = path.startsWith('/v1/activities') || path.endsWith('/activity-selection')
          ? PHASE_A_ACTIVITY_ERROR_CODES
          : undefined;
        throw apiErrorFromResponse(payload, response.status, requestId, response.headers, activityErrorCodes);
      }
      if (!payload || typeof payload !== 'object') throw new ParentApiError('INVALID_API_RESPONSE', requestId, response.status);
      return payload as T;
    } catch (error) {
      if (error instanceof ParentApiError) throw error;
      if (error instanceof Error && error.name === 'AbortError') {
        throw new ParentApiError('REQUEST_TIMEOUT', requestId, 408);
      }
      throw new ParentApiError('NETWORK_ERROR', requestId);
    } finally {
      clearTimeout(timeout);
    }
  }

  private unavailable<T>(capability: ParentCapabilityId): Promise<T> {
    return Promise.reject(new ParentApiUnavailableError(capability));
  }
}

function apiErrorMessage(code: string): string {
  const messages: Record<string, string> = {
    REQUEST_TIMEOUT: 'Yêu cầu quá thời gian chờ. Trạng thái AI có thể chưa rõ; không tự gửi lại.',
    NETWORK_ERROR: 'Không kết nối được máy chủ.',
    REQUEST_CONFLICT: 'Dữ liệu đã thay đổi. Hãy tải lại trạng thái trước khi tiếp tục.',
    ACTION_NOT_ALLOWED: 'Tài khoản này chưa thể thực hiện thao tác vừa chọn.',
    PARENT_STORE_UNAVAILABLE: 'Hồ sơ đang tạm thời không khả dụng. Vui lòng thử lại sau.',
    PARENT_STORY_RUN_STORE_UNAVAILABLE: 'Buổi học đang tạm thời không khả dụng. Hãy thử tải lại sau.',
    DEPENDENCY_UNAVAILABLE: 'Danh sách hoạt động đang tạm thời không khả dụng. Hãy thử tải lại sau.',
    PARENT_ACTIVITY_SELECTION_REQUIRED: 'Hãy chọn và lưu một hoạt động trước khi tiếp tục câu chuyện.',
    SUBJECT_NOT_CONFIRMED: 'Hãy xem lại và xác nhận chủ thể trước khi chọn hoạt động.',
    RESOURCE_NOT_FOUND: 'Không tìm thấy nội dung hoặc bạn không thể truy cập nội dung này.',
    INVALID_IDEMPOTENCY_KEY: 'Thao tác chưa khớp với lần gửi trước. Hãy tải lại trạng thái rồi thử lại.',
    ACTIVE_RUN_EXISTS: 'Hồ sơ đang có một buổi học chưa hoàn tất.',
    STALE_REVISION: 'Dữ liệu đã thay đổi. Hãy tải lại và kiểm tra trước khi tiếp tục.',
    INVALID_STATE_TRANSITION: 'Trạng thái hồ sơ đã thay đổi. Hãy tải lại hồ sơ.',
    INVALID_REQUEST: 'Yêu cầu chưa hợp lệ. Hãy kiểm tra lại thông tin rồi thử lại.',
    VIDEO_REGENERATION_LIMIT_REACHED: 'Đã dùng hết lượt tạo video của buổi học này. Bạn có thể dừng buổi học trong lịch sử.',
    VIDEO_SAFETY_BLOCKED: 'Video chưa qua kiểm tra an toàn. Hãy xác nhận lại câu chuyện hoặc viết lại.',
    STORAGE_UNAVAILABLE: 'Video đang tạm thời không khả dụng. Hãy thử lại sau.',
    PROVIDER_UNAVAILABLE: 'Dịch vụ tạo nội dung hiện chưa khả dụng. Hãy thử lại sau.',
    INVALID_LIMIT: 'Không thể tải danh sách hồ sơ lúc này.',
    ROUTE_NOT_MOUNTED: 'Tính năng này chưa sẵn sàng.',
    CAPABILITY_UNAVAILABLE: 'Tính năng này chưa sẵn sàng.',
    IDEMPOTENCY_KEY_INVALID: 'Thao tác chưa thể gửi. Vui lòng bắt đầu lại thao tác.',
    PARENT_PROFILE_NOT_AUTHORIZED: 'Hồ sơ chưa có quyền xử lý dữ liệu còn hiệu lực.',
    PARENT_STORY_ACTIVE_RUN_EXISTS: 'Hồ sơ đang có một buổi học chưa hoàn tất.',
    MODAL_OUTCOME_UNKNOWN: 'Chưa rõ kết quả. Hãy kiểm tra lại trạng thái trước khi gửi lại.',
    MODAL_MODEL_OUTPUT_INVALID: 'Chưa nhận được nội dung phù hợp. Hãy kiểm tra lại sau.',
    MODAL_MODEL_REVISION_MISMATCH: 'Dịch vụ tạo nội dung tạm thời gián đoạn. Hãy thử lại sau.',
    MODAL_FUNCTION_UNAVAILABLE: 'Dịch vụ AI hiện chưa sẵn sàng.',
  };
  return messages[code] ?? 'Yêu cầu chưa hoàn tất. Vui lòng kiểm tra lại rồi thử lại sau.';
}

export function apiErrorFromResponse(
  payload: Record<string, unknown> | null,
  status: number,
  fallbackRequestId: string,
  headers?: Headers,
  allowedCodes?: ReadonlySet<string>,
): ParentApiError {
  const detail = isRecord(payload?.detail) ? payload.detail : null;
  const candidateCode = safeErrorCode(payload?.code) ?? safeErrorCode(detail?.code);
  const code = candidateCode && (!allowedCodes || allowedCodes.has(candidateCode)) ? candidateCode : `HTTP_${status}`;
  const requestId = safeIdentifier(payload?.request_id)
    ?? safeIdentifier(detail?.request_id)
    ?? safeIdentifier(headers?.get('X-Request-ID'))
    ?? fallbackRequestId;
  const correlationId = safeIdentifier(payload?.correlation_id) ?? safeIdentifier(detail?.correlation_id) ?? undefined;
  const retryableValue = typeof payload?.retryable === 'boolean'
    ? payload.retryable
    : typeof detail?.retryable === 'boolean' ? detail.retryable : undefined;
  const retryAfterValue = finiteNumber(payload?.retry_after_seconds)
    ?? finiteNumber(detail?.retry_after_seconds);
  const currentVersion = primitiveVersion(payload?.current_version) ?? primitiveVersion(detail?.current_version);
  const fieldErrors = safeFieldErrors(payload?.field_errors) ?? safeFieldErrors(detail?.field_errors);
  const metadata: ParentApplicationErrorMetadata = {
    ...(correlationId ? { correlationId } : {}),
    ...(retryableValue === undefined ? {} : { retryable: retryableValue }),
    ...(retryAfterValue === undefined ? {} : { retryAfterSeconds: retryAfterValue }),
    ...(currentVersion === undefined ? {} : { currentVersion }),
    ...(fieldErrors ? { fieldErrors } : {}),
  };
  return new ParentApiError(code, requestId, status, metadata);
}

function safeFieldErrors(value: unknown): ParentSafeFieldError[] | undefined {
  if (!Array.isArray(value)) return undefined;
  const fields: Record<string, string> = {
    display_name: 'display_name',
    age_months: 'age_months',
    interests_summary: 'interests_summary',
    expected_revision: 'expected_revision',
    cursor: 'cursor',
    limit: 'limit',
    profile_id: 'profile_id',
    'idempotency-key': 'idempotency_key',
    idempotency_key: 'idempotency_key',
    lesson_version: 'lesson_version',
    topic: 'topic',
    adult_confirmed_idea: 'adult_confirmed_idea',
    // Generic upload sessions (T-2a): request fields and the two headers the server names.
    purpose: 'purpose',
    target_ref: 'target_ref',
    media_type: 'media_type',
    expected_size_bytes: 'expected_size_bytes',
    expected_sha256: 'expected_sha256',
    part_no: 'part_no',
    body: 'body',
    'if-match': 'if_match',
    'x-part-sha256': 'part_sha256',
    // Phase B story-run commands (T-2b to T-1b).
    asset_ref: 'asset_ref',
    audio_ref: 'audio_ref',
    text: 'text',
    transcript: 'transcript',
    hint: 'hint',
    quality_reason_code: 'quality_reason_code',
    reason_code: 'reason_code',
    expected_story_revision: 'expected_story_revision',
  };
  const codes = new Set([
    'REQUIRED', 'EMPTY', 'TOO_LONG', 'OUT_OF_RANGE', 'INVALID_TYPE', 'INVALID_FORMAT',
    'UNKNOWN_FIELD', 'INVALID_CURSOR', 'INVALID_LIMIT', 'STALE_REVISION', 'NOT_ALLOWED', 'INVALID_VALUE',
  ]);
  const result: ParentSafeFieldError[] = [];
  for (const item of value) {
    if (!isRecord(item) || typeof item.field !== 'string' || typeof item.code !== 'string') continue;
    const field = fields[item.field.toLowerCase()];
    const code = item.code.toUpperCase();
    if (field && codes.has(code)) result.push({ field, code });
  }
  return result;
}

function safeErrorCode(value: unknown): string | null {
  if (typeof value !== 'string' || value.length > 80 || !/^[A-Za-z0-9_]+$/.test(value)) return null;
  return value;
}

function safeIdentifier(value: unknown): string | null {
  return typeof value === 'string' && value.length > 0 && value.length <= 200 ? value : null;
}

function finiteNumber(value: unknown): number | undefined {
  return typeof value === 'number' && Number.isFinite(value) && value >= 0 ? value : undefined;
}

function primitiveVersion(value: unknown): string | number | undefined {
  return typeof value === 'string' || (typeof value === 'number' && Number.isFinite(value)) ? value : undefined;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

function stringValue(value: unknown): string | null {
  return typeof value === 'string' ? value : null;
}

/** The server accepts 1 to 128 visible ASCII characters (0x21 to 0x7E); a space is refused. */
export function assertVisibleAsciiKey(key: ParentActionIdentity): void {
  if (!/^[\x21-\x7E]{1,128}$/.test(key)) {
    throw new ParentApiError('IDEMPOTENCY_KEY_INVALID', 'local-request', 400);
  }
}

/** A lifecycle answer where a live run is expected (the run was cancelled or deleted meanwhile). */
function liveRunOrLifecycleError<T extends object>(payload: T): T {
  const lifecycle = (payload as { lifecycle?: unknown }).lifecycle;
  if (typeof lifecycle === 'object' && lifecycle !== null) {
    const state = (lifecycle as { run_state?: unknown }).run_state;
    const requestId = (payload as { request_id?: unknown }).request_id;
    throw new ParentApiError(
      state === 'DELETED' ? 'DELETED' : 'DELETE_PENDING',
      typeof requestId === 'string' ? requestId : 'local-request',
      200,
    );
  }
  return payload;
}

function assertIdempotencyKey(key: ParentActionIdentity, maxLength: number, printableAscii = false): void {
  const validLength = key.length >= 1 && key.length <= maxLength;
  const validCharacters = !printableAscii || /^[\x20-\x7E]+$/.test(key);
  if (!validLength || !validCharacters) {
    throw new ParentApiError('IDEMPOTENCY_KEY_INVALID', 'local-request', 400);
  }
}

export function createRequestId(): string {
  const randomSuffix = Array.from({ length: 12 }, () => Math.floor(Math.random() * 36).toString(36)).join('');
  return `parent-${Date.now().toString(36)}-${randomSuffix}`;
}

function createIdempotencyKey(): string {
  return `parent-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 14)}`;
}
