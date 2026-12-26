import { webSessionHeaders } from "../auth/webSessionStore";
import React from "react";
import { resolveBackendRuntimeConfig } from "./backendRuntimeConfig";
import { parseApiError } from "./errorEnvelope";
import { CURSOR_PAGE_LIMIT, collectCursorPages } from "./cursorPages";

export type PortalRole = "parent" | "teacher" | "school_manager" | "platform_admin";
export type PlatformAccountRole = PortalRole;
export type PlatformAccountState = "active" | "disabled" | "pending_verification";

export interface PlatformManagedAccount {
  account_id: string;
  email: string | null;
  display_name: string | null;
  role: PlatformAccountRole | null;
  state: PlatformAccountState;
  revision: number;
}

interface PlatformAccountPage {
  items: PlatformManagedAccount[];
  total: number;
  limit: number;
  /** FEAT-066 C5 (SRS 21.1): opaque cursor of the next page; null at the end. */
  next_cursor: string | null;
}

export interface RuntimeConfig {
  apiBaseUrl?: string;
  organizationId?: string;
}

/** Organization scope returned by /api/auth/v1/me for the signed-in adult. */
export interface PortalOrganization {
  organization_id: string;
  display_name: string;
  roles: string[];
}

export interface PortalAccountContext {
  role: PortalRole;
  state?: PlatformAccountState | "active";
  scope?: {
    organizations?: PortalOrganization[];
  };
}

export interface FirebaseAuthBridge {
  getIdToken: () => Promise<string | null>;
  signIn?: (email: string, password: string, options?: { remember?: boolean }) => Promise<void>;
  signOut?: () => Promise<void>;
}

declare global {
  interface Window {
    sketch2lifeConfig?: RuntimeConfig;
    sketch2lifeAuth?: FirebaseAuthBridge;
  }
}

export interface ApiErrorBody {
  code: string;
  message: string;
  request_id?: string;
}

export interface ApiFieldError {
  field: string;
  code: string;
}

export class BackendApiError extends Error {
  readonly code: string;
  readonly status: number;
  readonly requestId?: string;
  readonly fieldErrors: ApiFieldError[];

  constructor(message: string, code: string, status: number, requestId?: string, fieldErrors: ApiFieldError[] = []) {
    super(message);
    this.name = "BackendApiError";
    this.code = code;
    this.status = status;
    this.requestId = requestId;
    this.fieldErrors = fieldErrors.filter((item) =>
      /^[A-Za-z0-9_.[\]-]{1,80}$/.test(item.field) && /^[A-Z][A-Z0-9_]{0,63}$/.test(item.code),
    ).slice(0, 20);
  }
}

export type Be1ClassState = "active" | "suspended" | "archived";
/** T-7b: the A07 state filter; `all` is every state the caller may see (no archived for a Teacher). */
export type Be1ClassListFilter = Be1ClassState | "all";

export interface Be1Class {
  class_id: string;
  display_name: string;
  state: Be1ClassState;
  /** T-7b: class revision for the strong If-Match of class commands (separate from assignment_revision). */
  class_revision?: number;
  assignment_revision?: number;
  has_active_teacher?: boolean;
}

interface Be1ClassPage { contract: string; items: Be1Class[]; next_cursor: string | null }

export interface Be1CreatedClass {
  contract: "Be1ClassV1";
  class_id: string;
  display_name: string;
  state: "active" | "inactive";
  assignment_revision: number;
}

export interface Be1Assignment {
  assignment_id?: string;
  subject?: string;
  role: "school_admin" | "teacher" | "guide" | "observer";
  class_id: string | null;
  active?: boolean;
}

export interface Be1Assignments {
  contract: "Be1AdultAssignmentsV1";
  subject: string;
  organization_id: string;
  assignments: Be1Assignment[];
}

export interface LessonSummary {
  contract: "LessonSummaryV1";
  lesson_id: string;
  title: string;
  topic: string;
  target_age_band_ref?: string | null;
  target_age_band_version?: number | null;
  current_version_no: number;
  review_state: string;
  visibility: string;
  activity_count: number;
  updated_at: string;
}

export interface LessonPage {
  contract: "LessonPageV1";
  items: LessonSummary[];
  next_cursor: string | null;
}

export interface ParentLessonSummary {
  contract: "ParentLessonSummaryV1";
  lesson_id: string;
  version_id: string;
  title: string;
  topic: string;
  target_age_band_ref: string;
  target_age_band_version: number;
  activity_count: number;
  access_source: "PUBLIC" | "SHARED";
}

export interface ParentLessonPage {
  contract: "ParentLessonPageV1";
  items: ParentLessonSummary[];
  next_cursor: string | null;
}

export interface AccessGrant {
  contract: "LessonAccessGrantV1";
  access_grant_id: string;
  lesson_id: string;
  lesson_title?: string | null;
  version_id: string;
  version_no?: number | null;
  audience_kind: string;
  audience_ref: string | null;
  capability: string;
  state: string;
  granted_by: string;
  approved_by: string | null;
  approved_at: string | null;
  /** The School Manager's reason on a decided Public request; null on every other grant. */
  decision_reason?: string | null;
  expires_at: string | null;
  revoked_at: string | null;
  revision: number;
}

export interface AccessGrantPage {
  contract: "LessonAccessGrantPageV1";
  items: AccessGrant[];
  next_cursor: string | null;
}

export interface LessonActivity {
  title: string;
  objective: string;
  materials_text: string;
  preparation_text: string;
  instructions_text: string;
  observation_notes: string;
  safety_notes: string;
  activity_kind: "outdoor" | "indoor" | "mixed";
}

export interface LessonIllustration {
  /** Catalog drawing the Teacher picked; null means the drawing matched by topic. */
  svg_catalog_entry_id: string | null;
  /** The Teacher removed the catalog drawing from this lesson. */
  svg_hidden: boolean;
  /** Handle of the picture the Teacher uploaded to this lesson. */
  image_asset_ref: string | null;
}

export interface LessonContent {
  locale: "vi-VN";
  title: string;
  topic: string;
  target_age_band_ref: string;
  target_age_band_version: number;
  objectives: string[];
  drawing_subject: string;
  drawing_steps_text: string;
  subject_learning_notes: string;
  script_direction: string | null;
  script_following_allowed: boolean;
  activities: LessonActivity[];
  /** Pictures the Teacher put on the lesson (FEAT-114 revision 6); absent on older content. */
  illustration?: LessonIllustration | null;
}

export interface TeacherLessonDetail {
  contract: "LessonDetailV1";
  lesson_id: string;
  organization_id: string;
  owner_kind: "ORGANIZATION";
  created_by: string;
  state: "ACTIVE" | "ARCHIVED";
  visibility: "PRIVATE" | "SCHOOL" | "SELECTED_AUDIENCE" | "PUBLIC";
  moderation_state: "VISIBLE" | "HIDDEN";
  current_version: {
    contract: "LessonVersionV1";
    lesson_id: string;
    version_id: string;
    version_no: number;
    review_state: "DRAFT" | "PENDING_REVIEW" | "CHANGES_REQUESTED" | "APPROVED";
    structured_content_hash: string;
    source_document_revision_id: string | null;
    authored_principal_ref: string;
    created_at: string;
    content: LessonContent | null;
    /** Why the School Manager returned this version; sent to the lesson author and the Manager only. */
    review_decision_reason?: string | null;
  };
  revision: number;
  created_at: string;
  updated_at: string;
}

export interface LessonUploadSession {
  contract: "UploadSessionV1";
  upload_session_id: string;
  state: string;
  part_size_bytes: number;
  expected_parts: number;
  accepted_part_numbers: number[];
  expires_at: string;
  /** Derived session revision (FEAT-066 C4): sent back as If-Match on abort. */
  revision: number;
}

export interface UploadPartReceipt {
  contract: "UploadPartReceiptV1";
  part_number: number;
  byte_length: number;
  sha256: string;
  accepted: boolean;
}

export interface LessonVersion {
  contract: "LessonVersionV1";
  lesson_id: string;
  version_id: string;
  version_no: number;
  review_state: "DRAFT" | "PENDING_REVIEW" | "CHANGES_REQUESTED" | "APPROVED";
  structured_content_hash: string;
  source_document_revision_id: string | null;
  authored_principal_ref: string;
  created_at: string;
  content: LessonContent | null;
}

export interface LessonSourceDocumentStatus {
  contract: "LessonSourceDocumentStatusV1";
  source_document_id: string;
  state: string;
  safe_file_name: string;
  file_extension: string;
  page_or_slide_count: number | null;
  warnings: string[];
  parser_version: string | null;
  asset_sha256: string;
  revision_id: string | null;
}

export interface LessonDocumentRevisionPreview {
  contract: "LessonDocumentRevisionPreviewV1";
  revision_id: string;
  extracted_fields: Record<string, unknown>;
  warnings: string[];
  page_coverage: number[];
  review_state: string;
  parser_version: string;
}

export interface ParentLessonDetail {
  contract: "ParentLessonDetailV1";
  lesson_id: string;
  version_id: string;
  version_no: number;
  title: string;
  topic: string;
  locale: "vi-VN";
  target_age_band_ref: string;
  target_age_band_version: number;
  objectives: string[];
  drawing_subject: string;
  drawing_steps_text: string;
  subject_learning_notes: string;
  script_direction: string | null;
  script_following_allowed: boolean;
  activities: LessonActivity[];
  access_source: "PUBLIC" | "SHARED";
  access_expires_at: string | null;
}

function runtimeConfig(): RuntimeConfig {
  const env = (import.meta as ImportMeta & { env?: Record<string, string | undefined> }).env ?? {};
  const injected = typeof window === "undefined" ? {} : window.sketch2lifeConfig ?? {};
  return resolveBackendRuntimeConfig(env, injected);
}

export function apiBaseUrl(): string {
  return (runtimeConfig().apiBaseUrl || "http://localhost:8000").replace(/\/+$/, "");
}

const SELECTED_ORGANIZATION_STORAGE_KEY = "s2l-selected-organization-id";

export function selectedOrganizationId(): string {
  if (typeof window === "undefined") return "";
  return window.sessionStorage.getItem(SELECTED_ORGANIZATION_STORAGE_KEY)?.trim() ?? "";
}

export function setSelectedOrganizationId(organizationId: string | null): void {
  if (typeof window === "undefined") return;
  const normalized = organizationId?.trim() ?? "";
  if (normalized) window.sessionStorage.setItem(SELECTED_ORGANIZATION_STORAGE_KEY, normalized);
  else window.sessionStorage.removeItem(SELECTED_ORGANIZATION_STORAGE_KEY);
}

export function clearSelectedOrganizationId(): void {
  setSelectedOrganizationId(null);
}

export function configuredOrganizationId(): string {
  // A verified organization assignment wins over the single-school env fallback. This lets
  // each manager enter the school assigned by Platform Admin without adding one env variable
  // per school.
  return selectedOrganizationId() || runtimeConfig().organizationId?.trim() || "";
}

export function hasFirebaseAuthBridge(): boolean {
  return typeof window !== "undefined" && typeof window.sketch2lifeAuth?.getIdToken === "function";
}

function createRequestId(): string {
  return globalThis.crypto?.randomUUID?.() ?? `ui-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

export function createIdempotencyKey(): string {
  return createRequestId();
}

function errorFromResponse(body: unknown, status: number, headerRequestId: string | null): BackendApiError {
  const error = parseApiError(body, status, headerRequestId);
  return new BackendApiError(error.message, error.code, status, error.requestId, error.fieldErrors);
}

export async function backendRequest<T>(
  path: string,
  init: RequestInit = {},
  options: { auth?: boolean; timeoutMs?: number } = {},
): Promise<T> {
  const needsAuth = options.auth !== false;
  const headers = new Headers(init.headers);
  const requestId = headers.get("X-Request-ID") ?? createRequestId();
  headers.set("X-Request-ID", requestId);
  headers.set("Accept", "application/json");

  if (needsAuth) {
    const token = await window.sketch2lifeAuth?.getIdToken().catch(() => null);
    if (!token) {
      throw new BackendApiError("Chưa có phiên Firebase Authentication để gọi dịch vụ.", "AUTHENTICATION_REQUIRED", 401);
    }
    headers.set("Authorization", `Bearer ${token}`);
  Object.entries(webSessionHeaders()).forEach(([key, value]) => headers.set(key, value));
  }

  if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), options.timeoutMs ?? 15000);
  try {
    const response = await fetch(`${apiBaseUrl()}${path}`, { ...init, headers, signal: controller.signal });
    const text = await response.text();
    let body: unknown = null;
    if (text) {
      try { body = JSON.parse(text) as unknown; }
      catch { throw new BackendApiError("Backend trả về dữ liệu không đúng định dạng JSON.", "INVALID_RESPONSE", response.status, response.headers.get("X-Request-ID") ?? undefined); }
    }
    if (!response.ok) throw errorFromResponse(body, response.status, response.headers.get("X-Request-ID"));
    return body as T;
  } catch (error) {
    if (error instanceof BackendApiError) throw error;
    if (error instanceof Error && error.name === "AbortError") {
      throw new BackendApiError("Yêu cầu quá thời gian chờ. Hãy tải lại dữ liệu trước khi gửi lại thao tác.", "REQUEST_TIMEOUT", 408, requestId);
    }
    throw new BackendApiError("Không kết nối được backend. Kiểm tra địa chỉ dịch vụ và trạng thái máy chủ.", "NETWORK_ERROR", 0, requestId);
  } finally {
    window.clearTimeout(timeout);
  }
}

const q = (params: Record<string, string | number | undefined>) => {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== "") search.set(key, String(value));
  });
  const value = search.toString();
  return value ? `?${value}` : "";
};

const orgPath = (organizationId: string) => `/api/be1/v1/organizations/${encodeURIComponent(organizationId)}`;
const lessonPath = (organizationId: string) => `/api/lesson-library/v1/organizations/${encodeURIComponent(organizationId)}`;

export const backendApi = {
  health: () => backendRequest<{ status: "ok"; service: string }>("/health", {}, { auth: false }),
  accountRole: () => backendRequest<PortalAccountContext>("/api/auth/v1/me"),
  assignments: (organizationId: string) => backendRequest<Be1Assignments>(`${orgPath(organizationId)}/me`),
  // T-7a/T-7b (SRS l.1640): A07 is cursor paged (default 25) and filtered by class state; read every page.
  classes: async (organizationId: string, state: Be1ClassListFilter = "active") => {
    const { first, items } = await collectCursorPages<Be1Class, Be1ClassPage>((cursor) =>
      backendRequest<Be1ClassPage>(`${orgPath(organizationId)}/classes${q({ state, limit: CURSOR_PAGE_LIMIT, cursor })}`));
    return { contract: first.contract, items };
  },
  profiles: (organizationId: string, classId: string) => backendRequest<{ contract: string; items: Array<{ child_id: string; class_id: string; display_name: string; age_months: number }> }>(`${orgPath(organizationId)}/classes/${encodeURIComponent(classId)}/profiles`),
  consents: (organizationId: string, classId: string) => backendRequest<{ contract: string; items: Array<{ consent_id: string; child_id: string; purpose_ref: string; state: string; effective: boolean }> }>(`${orgPath(organizationId)}/classes/${encodeURIComponent(classId)}/consents`),
  recordConsent: (organizationId: string, classId: string, childId: string, purposeRef: string, idempotencyKey = createRequestId()) => backendRequest<Record<string, unknown>>(`${orgPath(organizationId)}/classes/${encodeURIComponent(classId)}/consents`, {
    method: "POST",
    headers: { "Idempotency-Key": idempotencyKey },
    body: JSON.stringify({ class_id: classId, child_id: childId, purpose_ref: purposeRef }),
  }),
  createClass: (organizationId: string, displayName: string, idempotencyKey = createRequestId()) => backendRequest<Be1CreatedClass>(`${orgPath(organizationId)}/classes`, {
    method: "POST",
    headers: { "Idempotency-Key": idempotencyKey },
    body: JSON.stringify({ display_name: displayName }),
  }),
  lessons: (organizationId: string, options: { state?: string; visibility?: string; cursor?: string } = {}) =>
    backendRequest<LessonPage>(`${lessonPath(organizationId)}/lessons${q(options)}`),
  teacherLesson: (organizationId: string, lessonId: string) =>
    backendRequest<TeacherLessonDetail>(`${lessonPath(organizationId)}/lessons/${encodeURIComponent(lessonId)}`),
  createLesson: (organizationId: string, content: LessonContent, idempotencyKey = createRequestId()) =>
    backendRequest<TeacherLessonDetail>(`${lessonPath(organizationId)}/lessons`, {
      method: "POST",
      headers: { "Idempotency-Key": idempotencyKey },
      body: JSON.stringify({ contract: "CreateLessonRequestV1", content, visibility: "PRIVATE" }),
    }),
  // FEAT-066 C4 (SRS 21.4): lesson save, archive, version create and upload abort send an
  // Idempotency-Key with If-Match; reuse the key only for a retry of the same command.
  updateLesson: (organizationId: string, lesson: TeacherLessonDetail, content: LessonContent, idempotencyKey = createRequestId()) =>
    backendRequest<TeacherLessonDetail>(`${lessonPath(organizationId)}/lessons/${encodeURIComponent(lesson.lesson_id)}`, {
      method: "PATCH",
      headers: { "If-Match": `"${lesson.revision}"`, "Idempotency-Key": idempotencyKey },
      body: JSON.stringify({ contract: "UpdateLessonRequestV1", content }),
    }),
  archiveLesson: (organizationId: string, lesson: TeacherLessonDetail, idempotencyKey = createRequestId()) =>
    backendRequest<TeacherLessonDetail>(`${lessonPath(organizationId)}/lessons/${encodeURIComponent(lesson.lesson_id)}`, {
      method: "DELETE",
      headers: { "If-Match": `"${lesson.revision}"`, "Idempotency-Key": idempotencyKey },
    }),
  createLessonVersion: (organizationId: string, lesson: TeacherLessonDetail, sourceDocumentRevisionId: string, content: LessonContent, idempotencyKey = createRequestId()) =>
    backendRequest<LessonVersion>(`${lessonPath(organizationId)}/lessons/${encodeURIComponent(lesson.lesson_id)}/versions`, {
      method: "POST",
      headers: { "If-Match": `"${lesson.revision}"`, "Idempotency-Key": idempotencyKey },
      body: JSON.stringify({ contract: "CreateLessonVersionRequestV1", source_document_revision_id: sourceDocumentRevisionId, content }),
    }),
  requestPublicReview: (organizationId: string, lesson: TeacherLessonDetail, idempotencyKey = createRequestId()) =>
    backendRequest<AccessGrant>(`${lessonPath(organizationId)}/lessons/${encodeURIComponent(lesson.lesson_id)}/access-grants`, {
      method: "POST",
      headers: { "Idempotency-Key": idempotencyKey },
      body: JSON.stringify({
        contract: "CreateLessonAccessGrantRequestV1",
        version_id: lesson.current_version.version_id,
        audience_kind: "PUBLIC",
        audience_ref: null,
        capability: "VIEW",
        expires_at: null,
      }),
    }),
  createUploadSession: (organizationId: string, lessonId: string, payload: { file_name: string; media_type: string; byte_length: number; sha256: string }, idempotencyKey = createRequestId()) =>
    backendRequest<LessonUploadSession>(`${lessonPath(organizationId)}/lessons/${encodeURIComponent(lessonId)}/upload-sessions`, {
      method: "POST",
      headers: { "Idempotency-Key": idempotencyKey },
      body: JSON.stringify({ contract: "CreateLessonUploadSessionRequestV1", ...payload }),
    }),
  uploadLessonPart: (uploadSessionId: string, partNumber: number, chunk: Blob, start: number, end: number, total: number, sha256: string) =>
    backendRequest<UploadPartReceipt>(`/api/lesson-library/v1/upload-sessions/${encodeURIComponent(uploadSessionId)}/parts/${partNumber}`, {
      method: "PUT",
      headers: {
        "Content-Type": "application/octet-stream",
        "X-Part-SHA256": sha256,
        "Content-Range": `bytes ${start}-${end}/${total}`,
      },
      body: chunk,
    }, { timeoutMs: 120_000 }),
  uploadSessionStatus: (uploadSessionId: string) =>
    backendRequest<LessonUploadSession>(`/api/lesson-library/v1/upload-sessions/${encodeURIComponent(uploadSessionId)}`),
  completeUpload: (uploadSessionId: string, idempotencyKey = createRequestId()) =>
    backendRequest<LessonSourceDocumentStatus>(`/api/lesson-library/v1/upload-sessions/${encodeURIComponent(uploadSessionId)}/complete`, {
      method: "POST",
      headers: { "Idempotency-Key": idempotencyKey },
    }, { timeoutMs: 120_000 }),
  abortUploadSession: (uploadSessionId: string, revision: number, idempotencyKey = createRequestId()) =>
    backendRequest<LessonUploadSession>(`/api/lesson-library/v1/upload-sessions/${encodeURIComponent(uploadSessionId)}`, {
      method: "DELETE",
      headers: { "If-Match": `"${revision}"`, "Idempotency-Key": idempotencyKey },
    }),
  sourceDocument: (organizationId: string, lessonId: string, documentId: string) =>
    backendRequest<LessonSourceDocumentStatus>(`${lessonPath(organizationId)}/lessons/${encodeURIComponent(lessonId)}/source-documents/${encodeURIComponent(documentId)}`),
  documentRevision: (organizationId: string, lessonId: string, documentId: string, revisionId: string) =>
    backendRequest<LessonDocumentRevisionPreview>(`${lessonPath(organizationId)}/lessons/${encodeURIComponent(lessonId)}/source-documents/${encodeURIComponent(documentId)}/revisions/${encodeURIComponent(revisionId)}`),
  parentLessons: (source: "ALL" | "PUBLIC" | "SHARED" = "ALL") =>
    backendRequest<ParentLessonPage>(`/api/lesson-library/v1/me/lessons${q({ source })}`),
  parentInvitations: () => backendRequest<{ contract: string; items: AccessGrant[] }>("/api/lesson-library/v1/me/lesson-invitations"),
  parentLesson: (lessonId: string) => backendRequest<ParentLessonDetail>(`/api/lesson-library/v1/me/lessons/${encodeURIComponent(lessonId)}`),
  answerParentInvitation: (grantId: string, accept: boolean) => backendRequest<Record<string, unknown>>(
    `/api/lesson-library/v1/me/lesson-invitations/${encodeURIComponent(grantId)}/${accept ? "accept" : "decline"}`,
    { method: "POST", headers: { "Idempotency-Key": createRequestId() } },
  ),
  accessGrants: (organizationId: string, options: { state?: string; audience_kind?: string; lesson_id?: string; cursor?: string } = {}) =>
    backendRequest<AccessGrantPage>(`${lessonPath(organizationId)}/access-grants${q(options)}`),
  decideAccessGrant: (organizationId: string, grant: AccessGrant, decision: "APPROVE" | "REQUEST_CHANGES", reason?: string, idempotencyKey = createRequestId()) =>
    backendRequest<Record<string, unknown>>(`${lessonPath(organizationId)}/access-grants/${encodeURIComponent(grant.access_grant_id)}/decision`, {
      method: "POST",
      headers: { "If-Match": `"${grant.revision}"`, "Idempotency-Key": idempotencyKey },
      body: JSON.stringify({ contract: "DecideLessonAccessGrantRequestV1", decision, ...(reason ? { reason } : {}) }),
    }),
  moderateLesson: (lessonId: string, revision: number, state: "HIDDEN" | "VISIBLE", reason: string, idempotencyKey = createRequestId()) =>
    backendRequest<Record<string, unknown>>(`/api/lesson-library/v1/platform/lessons/${encodeURIComponent(lessonId)}/moderation`, {
      method: "PATCH",
      headers: { "If-Match": `"${revision}"`, "Idempotency-Key": idempotencyKey },
      body: JSON.stringify({ contract: "ModerateLessonRequestV1", state, reason }),
    }),
  listPlatformAccounts: (filters: {
    role?: PlatformAccountRole;
    state?: PlatformAccountState;
    search?: string;
    limit?: number;
    cursor?: string;
  } = {}) => {
    const query = new URLSearchParams();
    for (const [key, value] of Object.entries(filters)) {
      if (value !== undefined && value !== "") query.set(key, String(value));
    }
    const suffix = query.toString();
    return backendRequest<PlatformAccountPage>(`/api/platform-admin/v1/accounts${suffix ? `?${suffix}` : ""}`);
  },
  listAllPlatformAccounts: async (filters: {
    role?: PlatformAccountRole;
    state?: PlatformAccountState;
    search?: string;
  } = {}) => {
    const items: PlatformManagedAccount[] = [];
    const seen = new Set<string>();
    let cursor: string | undefined;
    let total = 0;
    do {
      const params = new URLSearchParams();
      for (const [key, value] of Object.entries({ ...filters, limit: 100, cursor })) {
        if (value !== undefined && value !== "") params.set(key, String(value));
      }
      const page = await backendRequest<PlatformAccountPage>(
        `/api/platform-admin/v1/accounts?${params.toString()}`,
      );
      items.push(...page.items);
      total = page.total;
      cursor = page.next_cursor ?? undefined;
      if (cursor && seen.has(cursor)) throw new Error("Tài khoản trả về cursor phân trang bị lặp.");
      if (cursor) seen.add(cursor);
    } while (cursor);
    return { items, total };
  },
  // FEAT-066 C5 (SRS 21.4): account create and update send an Idempotency-Key; the caller keeps
  // the key for a retry of the same command.
  createPlatformAccount: (payload: {
    email: string;
    display_name: string;
    role: PlatformAccountRole;
    organization_id?: string;
  }, idempotencyKey = createRequestId()) => backendRequest<PlatformManagedAccount>("/api/platform-admin/v1/accounts", {
    method: "POST",
    headers: { "Idempotency-Key": idempotencyKey },
    body: JSON.stringify(payload),
  }),
  updatePlatformAccount: (
    accountId: string,
    payload: { role?: PlatformAccountRole; state?: PlatformAccountState; organization_id?: string },
    idempotencyKey: string,
    revision: number,
  ) => backendRequest<PlatformManagedAccount>(`/api/platform-admin/v1/accounts/${encodeURIComponent(accountId)}`, {
    method: "PATCH",
    headers: { "Idempotency-Key": idempotencyKey, "If-Match": `"${revision}"` },
    body: JSON.stringify(payload),
  }),
};

type AccountRoleResult = Awaited<ReturnType<typeof backendApi.accountRole>>;

// Shared by sign-in and by restoring a remembered session: account scope -> eligible
// organization -> assignment check. Nothing is cached, so a restored session never
// reuses a stale organization.
async function resolveVerifiedOrganization(
  expectedRole: PortalRole,
  account: AccountRoleResult,
): Promise<{ organizationId: string; organizations: PortalOrganization[] }> {
  const expectedAssignment = expectedRole === "school_manager" ? "school_admin" : "teacher";
  const scopedOrganizations = account.scope?.organizations;
  const eligibleOrganizations = Array.isArray(scopedOrganizations)
    ? scopedOrganizations.filter((organization) => organization.roles.includes(expectedAssignment))
    : [];
  // Current staging/production backends return the account scope. Keep the configured ID as
  // a compatibility fallback for older local/test backends that only return { role }.
  const organizationId = scopedOrganizations
    ? eligibleOrganizations.find((organization) => organization.organization_id === runtimeConfig().organizationId)?.organization_id
      ?? eligibleOrganizations[0]?.organization_id
    : configuredOrganizationId();
  if (scopedOrganizations && eligibleOrganizations.length === 0) {
    throw new BackendApiError("Tài khoản này chưa được phân công cho trường nào.", "ORGANIZATION_ASSIGNMENT_NOT_FOUND", 404);
  }
  if (!organizationId) {
    throw new BackendApiError("Chưa cấu hình organization_id để kiểm tra role qua /organizations/{id}/me.", "ORGANIZATION_NOT_CONFIGURED", 503);
  }
  let result: Be1Assignments;
  try {
    result = await backendApi.assignments(organizationId);
  } catch (error) {
    if (error instanceof BackendApiError && error.status === 404) {
      throw new BackendApiError("Tài khoản này chưa được phân công cho trường này.", "ORGANIZATION_ASSIGNMENT_NOT_FOUND", 404);
    }
    throw error;
  }
  if (!result.assignments.some((assignment) => assignment.role === expectedAssignment)) {
    throw new BackendApiError("Tài khoản đã đăng nhập nhưng role không khớp với cổng này.", "ROLE_MISMATCH", 403);
  }
  return { organizationId, organizations: eligibleOrganizations };
}

export async function restoreSelectedOrganization(expectedRole: PortalRole): Promise<void> {
  if (expectedRole === "parent" || expectedRole === "platform_admin") return;
  const account = await backendApi.accountRole();
  if (account.role !== expectedRole) {
    throw new BackendApiError("Tài khoản đã đăng nhập nhưng role không khớp với cổng này.", "ROLE_MISMATCH", 403);
  }
  const { organizationId } = await resolveVerifiedOrganization(expectedRole, account);
  setSelectedOrganizationId(organizationId);
}

export async function signInAndResolveRole(
  expectedRole: PortalRole,
  email: string,
  password: string,
  options?: { remember?: boolean },
): Promise<{ organizationId?: string; organizations: PortalOrganization[] }> {
  const auth = typeof window === "undefined" ? undefined : window.sketch2lifeAuth;
  if (!auth?.signIn || !auth.getIdToken) {
    throw new BackendApiError("Ứng dụng chưa được nối Firebase Authentication. Không thể đăng nhập bằng tài khoản giả lập.", "AUTH_PROVIDER_NOT_CONFIGURED", 503);
  }

  clearSelectedOrganizationId();
  await auth.signIn(email, password, options);
  try {
    const token = await auth.getIdToken();
    if (!token) throw new BackendApiError("Firebase chưa cấp ID token cho phiên đăng nhập.", "AUTHENTICATION_REQUIRED", 401);
    const account = await backendApi.accountRole();
    if (account.role !== expectedRole) {
      throw new BackendApiError("Tài khoản đã đăng nhập nhưng role không khớp với cổng này.", "ROLE_MISMATCH", 403);
    }
    if (expectedRole === "parent") {
      await backendApi.parentLessons();
      return { organizations: [] };
    }
    if (expectedRole === "platform_admin") {
      return { organizations: [] };
    }
    const { organizationId, organizations: eligibleOrganizations } = await resolveVerifiedOrganization(expectedRole, account);
    setSelectedOrganizationId(organizationId);
    return { organizationId, organizations: eligibleOrganizations };
  } catch (error) {
    clearSelectedOrganizationId();
    await auth.signOut?.().catch(() => undefined);
    throw error;
  }
}

export function BackendNotice({
  title,
  children,
  tone = "info",
}: {
  title: string;
  children: React.ReactNode;
  tone?: "info" | "warn" | "error" | "success";
}) {
  const palette = {
    info: { background: "var(--s2l-ui-primary-soft, #f1e7ff)", border: "var(--s2l-ui-primary-300, #e9d9ff)", color: "var(--s2l-ui-primary-hover, #54239a)" },
    warn: { background: "var(--s2l-ui-warn-soft, #fff3d1)", border: "var(--s2l-ui-butter-300, #ffe29a)", color: "var(--s2l-ui-warn-ink, #5a4100)" },
    error: { background: "var(--s2l-ui-danger-soft, #fce8e2)", border: "var(--s2l-ui-coral-300, #ffaa99)", color: "var(--s2l-ui-danger-ink, #5b211a)" },
    success: { background: "var(--s2l-ui-success-soft, #e6f4e1)", border: "var(--s2l-ui-mint-300, #b8e2a7)", color: "var(--s2l-ui-success-ink, #193b20)" },
  }[tone];
  return (
    <section role="status" style={{ margin: "14px 0", padding: "12px 16px", border: `1px solid ${palette.border}`, borderRadius: 14, background: palette.background, color: palette.color }}>
      <strong style={{ display: "block", marginBottom: 3 }}>{title}</strong>
      <div style={{ lineHeight: 1.5 }}>{children}</div>
    </section>
  );
}

export function BackendModeNotice({ roleLabel }: { roleLabel: string }) {
  if (!hasFirebaseAuthBridge()) {
    return (
      <BackendNotice title="Chưa có phiên Firebase Authentication" tone="error">
        Backend yêu cầu Firebase ID token. Giao diện sẽ không dùng dữ liệu mẫu để giả lập kết quả dịch vụ.
      </BackendNotice>
    );
  }
  return (
    <BackendNotice title={`Phiên đăng nhập ${roleLabel} đã sẵn sàng`} tone="success">
      Backend sẽ xác minh assignment và phạm vi quyền cho từng yêu cầu dữ liệu.
    </BackendNotice>
  );
}

export function ApiUnavailableView({
  title,
  endpoint,
  detail,
}: {
  title: string;
  endpoint: string;
  detail: string;
}) {
  return (
    <main style={{ maxWidth: 760, margin: "7vh auto", padding: 24 }}>
      <BackendModeNotice roleLabel="đã đăng nhập" />
      <section aria-labelledby="unavailable-title" style={{ padding: 24, border: "1px solid #dbe3ef", borderRadius: 14, background: "#fff", color: "#0B0C0E" }}>
        <h1 id="unavailable-title" style={{ margin: "0 0 8px", fontSize: 24 }}>Màn hình này chưa sẵn sàng</h1>
        <p style={{ margin: "0 0 16px", lineHeight: 1.55, color: "#46536a" }}>
          Chức năng này chưa được kết nối trong phiên hiện tại. Thử quay lại màn trước hoặc xem yêu cầu dịch vụ.
        </p>
        <button type="button" onClick={() => window.history.back()} style={{ minHeight: 44, padding: "0 16px", border: 0, borderRadius: 9, background: "#1F2DE6", color: "#fff", font: "inherit", fontWeight: 650, cursor: "pointer" }}>
          Quay lại
        </button>
        <details style={{ marginTop: 18, color: "#526078", fontSize: 13 }}>
          <summary style={{ minHeight: 40, display: "inline-flex", alignItems: "center", cursor: "pointer", fontWeight: 600 }}>Thông tin kỹ thuật</summary>
          <strong style={{ display: "block", marginTop: 4 }}>{title}</strong>
          <p style={{ lineHeight: 1.5 }}>{detail}</p>
          <code style={{ display: "inline-block", padding: "6px 8px", border: "1px solid #CBD0D8", borderRadius: 6, background: "#F6F7F9", color: "#343A46" }}>{endpoint}</code>
        </details>
      </section>
    </main>
  );
}

export function backendMessage(error: unknown): string {
  if (error instanceof BackendApiError) {
    const request = error.requestId ? ` Mã yêu cầu: ${error.requestId}.` : "";
    if (error.code === "CONSENT_NOT_EFFECTIVE") return `Consent chưa được xác minh nên dữ liệu trẻ đang bị khóa.${request}`;
    if (error.code === "STALE_SESSION_REVISION" || error.code === "RESOURCE_CONFLICT") return `Dữ liệu đã thay đổi. Tải lại trước khi thao tác tiếp.${request}`;
    if (error.code === "OCR_NOT_SUPPORTED") return `Tài liệu chỉ có ảnh quét, chưa trích xuất được chữ. Hãy dùng bản có chữ chọn được.${request}`;
    if (error.code === "ENCRYPTED_DOCUMENT_UNSUPPORTED") return `Tệp đang đặt mật khẩu hoặc bị bảo vệ. Hãy gỡ mật khẩu rồi tải lại.${request}`;
    if (error.code === "DOCUMENT_PAGE_LIMIT_EXCEEDED") return `Tài liệu vượt quá 100 trang/slide. Hãy tách nhỏ tệp rồi tải lại.${request}`;
    if (error.status === 401) return `Phiên đăng nhập không hợp lệ hoặc đã hết hạn. Đăng nhập lại.${request}`;
    if (error.status === 403) return `Tài khoản này không có quyền xem hoặc sửa dữ liệu.${request}`;
    if (error.status === 503) return `Backend hoặc PostgreSQL hiện chưa sẵn sàng.${request}`;
    return `${error.message}${request}`;
  }
  return "Không tải được dữ liệu từ backend. Hãy thử tải lại.";
}
