import { TeacherEmptyState as EmptyState } from "../components/TeacherEmptyState";
import { ArrowLeft, ChevronRight } from "lucide-react";
import React, { useEffect, useId, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import {
  BackendApiError,
  BackendModeNotice,
  BackendNotice,
  backendApi,
  backendMessage,
  configuredOrganizationId,
  createIdempotencyKey,
  hasFirebaseAuthBridge,
  type LessonActivity,
  type LessonContent,
  type LessonSummary,
  type TeacherLessonDetail,
} from "../../../shared/api/backendApi";
import { usePortalSession } from "../../../shared/auth/PortalSessionContext";
import { Icon } from "../components/Icon";
import { FormActionBar } from "../components/FormActionBar";
import { PageHeading } from "../../../shared/components/FeatureAvailability";
import { Alert, Button, DataTable, ConfirmDialog, FormField, Select, StatusBadge, Tabs, type TabItem } from "../../../shared/ui";
import { useTouchedFields } from "../../../shared/ui/useTouchedFields";
import { useUnsavedDraftGuard } from "../../../shared/hooks/useUnsavedDraftGuard";
import { commandSignature, isStaleRevision, keyForCommand } from "../services/commandKeys";
import { teacherStatusMeta } from "../services/teacherStatus";
import { preschoolNotesWarning } from "../services/preschoolContent";
import { isTeacherAgeBand, TEACHER_AGE_BANDS, teacherAgeBandLabel } from "../services/ageBands";
import { AutoGrowTextarea } from "../components/AutoGrowTextarea";
import { LessonAiAssist } from "../components/LessonAiAssist";
import { clearAiWorkflowDraft, useAiWorkflowState } from "../services/aiWorkflowSession";
import { BLANK_LESSON, blankActivityDraft, type LessonAiReview } from "../services/lessonAiDraft";
import { LessonVersionsPanel } from "../components/LessonVersionsPanel";
import { LessonIllustrationPanel } from "../components/LessonIllustrationPanel";
import { LessonReadView } from "../components/LessonReadView";
import { LESSON_RETURN_REASON_LABEL, LessonReturnReasonText, lessonReturnReason } from "../components/LessonReturnReason";
import { lessonContentSignature, withIllustration } from "../services/lessonIllustration";
import { TeacherApiImportPage } from "./TeacherApiImportPage";
import { TeacherPrivateSharePanel } from "../components/TeacherPrivateSharePanel";
import { PublicLessonSearchPanel } from "../components/PublicLessonSearchPanel";
import { TeacherDeckPresentation } from "../components/TeacherDeckPresentation";
import { useTeacherLessonPreview } from "../services/useTeacherLessonPreview";
import { lessonPreviewValues } from "../services/lessonPreviewValues";
import { useLessonPicture } from "../services/useLessonPicture";
import type { PublicLessonHit, RemixLessonResult } from "../../../shared/api/teacherLessonLibraryApi";

type LessonTab = "content" | "share" | "versions";

const LESSON_TABS: readonly TabItem[] = [
  { value: "content", label: "Nội dung" },
  { value: "share", label: "Chia sẻ" },
  { value: "versions", label: "Phiên bản" },
];

function activityHasDetails(activity: LessonActivity): boolean {
  return Boolean(
    activity.materials_text.trim() ||
    activity.preparation_text.trim() ||
    activity.observation_notes.trim(),
  );
}

/** Required fields that are still empty, in the order they appear in the form. */
function keepsOlderBand(content: LessonContent, stored?: LessonContent | null) {
  return content.target_age_band_version === 1 && stored?.target_age_band_version === 1
    && content.target_age_band_ref === stored.target_age_band_ref
    && ["age-72-107-months-v1", "age-108-120-months-v1"].includes(content.target_age_band_ref);
}

export function missingRequiredFields(content: LessonContent, stored?: LessonContent | null): Array<{ key: string; controlId: string }> {
  const missing: Array<{ key: string; controlId: string }> = [];
  const check = (empty: boolean, key: string, controlId: string) => { if (empty) missing.push({ key, controlId }); };
  check(!content.title.trim(), "title", "lesson-title");
  check(!content.topic.trim(), "topic", "lesson-topic");
  check(!keepsOlderBand(content, stored) && !isTeacherAgeBand(content.target_age_band_ref, content.target_age_band_version), "ageBand", "lesson-age-band");
  check(!content.drawing_subject.trim(), "subject", "lesson-drawing-subject");
  check(!content.objectives.join("").trim(), "objectives", "lesson-objectives");
  check(!content.drawing_steps_text.trim(), "steps", "lesson-drawing-steps");
  check(!content.subject_learning_notes.trim(), "notes", "lesson-learning-notes");
  content.activities.forEach((activity, index) => {
    check(!activity.title.trim(), `activity-title-${index}`, `lesson-activity-title-${index}`);
    check(!activity.objective.trim(), `activity-objective-${index}`, `lesson-activity-objective-${index}`);
    check(!activity.instructions_text.trim(), `activity-instructions-${index}`, `lesson-activity-instructions-${index}`);
  });
  return missing;
}

/** The list with the item at `index` moved one place up (-1) or down (1); unchanged at an end. */
export function moveListItem<T>(items: readonly T[], index: number, direction: -1 | 1): T[] {
  const target = index + direction;
  const next = [...items];
  if (index < 0 || index >= next.length || target < 0 || target >= next.length) return next;
  [next[index], next[target]] = [next[target], next[index]];
  return next;
}

const blankContent = (): LessonContent => ({ ...BLANK_LESSON, objectives: [""], activities: [blankActivityDraft()] });

type LessonSummaryWithState = LessonSummary & { state?: string };

function withoutArchivedLessons(items: LessonSummary[], hiddenIds: ReadonlySet<string>): LessonSummary[] {
  return items.filter((item) => {
    const state = (item as LessonSummaryWithState).state?.toUpperCase();
    return state !== "ARCHIVED" && !hiddenIds.has(item.lesson_id);
  });
}

import { TeacherFilter, TeacherPanelHeading, TeacherSearch } from "../components/TeacherDirectory";
import { matchesTeacherSearch } from "../services/teacherDirectorySearch";

/** The lesson id of a `?lesson=` link, or `null` when it is absent or not an opaque reference. */
function linkedLessonIdFrom(search: string): string | null {
  const value = new URLSearchParams(search).get("lesson");
  return value && /^[A-Za-z0-9_.:-]{1,64}$/.test(value) ? value : null;
}

export function TeacherApiLessonPage() {
  const touchedFields = useTouchedFields();
  const navigate = useNavigate();
  const location = useLocation();
  const { showToast } = usePortalSession();
  const [query, setQuery] = useState("");
  const [reviewFilter, setReviewFilter] = useState("");
  // `?lesson=<id>` opens one saved lesson (an inbox notice links here); `?new=1` opens the blank form.
  const [linkedLessonId] = useState(() => linkedLessonIdFrom(location.search));
  const [showEditor, setShowEditor] = useState<boolean | null>(() => linkedLessonId || new URLSearchParams(location.search).get("new") === "1" ? true : null);
  const [items, setItems] = useState<LessonSummary[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(linkedLessonId);
  const [detail, setDetail] = useState<TeacherLessonDetail | null>(null);
  // A saved lesson is edited locally; a new one lives in the session draft, so an AI request and
  // what the Teacher typed survive moving to another screen.
  const [editContent, setContent] = useState<LessonContent>(blankContent);
  const [draft, setDraft] = useAiWorkflowState<LessonContent>("lessonDraft", BLANK_LESSON);
  const [aiReview, setAiReview] = useAiWorkflowState<LessonAiReview>("aiReview", "none");
  const [aiBusy] = useAiWorkflowState("busy", "");
  const [createCommand, setCreateCommand] = useAiWorkflowState<{ signature: string; key: string } | null>("createCommand", null);
  const [confirmReset, setConfirmReset] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [pageError, setPageError] = useState<string | null>(null);
  const [moreError, setMoreError] = useState<string | null>(null);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [loadingMore, setLoadingMore] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  // FEAT-066 C4: set after a 409 STALE_REVISION; the Teacher chooses when to load the current version.
  const [staleRevision, setStaleRevision] = useState(false);
  const [pendingArchive, setPendingArchive] = useState<{ organizationId: string; detail: TeacherLessonDetail } | null>(null);
  const [remixProvenance, setRemixProvenance] = useState<{ title: string; lessonId: string; versionId: string } | null>(null);
  const [activeTab, setActiveTab] = useState<LessonTab>("content");
  // FEAT-114 revision 6: a saved lesson opens as a read-only page; "Chỉnh sửa" shows the form.
  const [editing, setEditing] = useState(false);
  const [confirmDiscard, setConfirmDiscard] = useState(false);
  const [searchDisclosureOpen, setSearchDisclosureOpen] = useState(false);
  const [activityDetailsOverrides, setActivityDetailsOverrides] = useState<Record<number, boolean>>({});
  const [reload, setReload] = useState(0);
  const tabIdBase = useId();
  const detailErrorRef = useRef<HTMLDivElement | null>(null);
  const mutationKeys = useRef(new Map<string, string>());
  const skipNextDetailLoad = useRef<string | null>(null);
  const pendingRemixSummary = useRef<LessonSummary | null>(null);
  const hiddenArchivedLessonIds = useRef(new Set<string>());
  // The lesson the page shows now; an answer that arrives for another lesson is not applied.
  const shownLessonId = useRef<string | null>(linkedLessonId);
  const organizationId = configuredOrganizationId();
  const hasAuthBridge = hasFirebaseAuthBridge();
  const content = selectedId ? editContent : draft;
  const storedContent = selectedId ? detail?.current_version.content : null;
  const keepingOlderBand = keepsOlderBand(content, storedContent);
  const hasUnsavedContent = Boolean(selectedId) && lessonContentSignature(editContent) !== lessonContentSignature(detail?.current_version.content ?? blankContent());
  const viewing = Boolean(selectedId) && !editing;
  const hasNewDraft = JSON.stringify(draft) !== JSON.stringify(BLANK_LESSON);
  const editorOpen = showEditor ?? (hasNewDraft || Boolean(aiBusy));
  const suggesting = !selectedId && aiBusy === "suggestion";
  const needsReview = !selectedId && aiReview === "pending";
  const preview = useTeacherLessonPreview(lessonPreviewValues(content));
  // The lesson picture on the opening slide of the preview: the saved one when viewing, the form's one when editing.
  const [localPictures, setLocalPictures] = useState<ReadonlyMap<string, File>>(() => new Map());
  const previewImageRef = (viewing ? detail?.current_version.content?.illustration : content.illustration)?.image_asset_ref ?? null;
  const previewPicture = useLessonPicture({
    organizationId,
    lessonId: detail?.lesson_id ?? null,
    imageRef: previewImageRef,
    localFile: previewImageRef ? localPictures.get(previewImageRef) : undefined,
    enabled: preview.open,
  });

  const leave = useUnsavedDraftGuard(hasUnsavedContent);

  useEffect(() => {
    let active = true;
    if (!hasFirebaseAuthBridge()) {
      setPageError("Chưa có phiên đăng nhập để tải giáo án.");
      setLoading(false);
      return () => { active = false; };
    }
    if (!organizationId) {
      setPageError("Chưa cấu hình tổ chức cho thư viện giáo án.");
      setLoading(false);
      return () => { active = false; };
    }
    setLoading(true);
    setPageError(null);
    setMoreError(null);
    setNextCursor(null);
    backendApi.assignments(organizationId)
      .then((identity) => {
        if (!identity.assignments.some((assignment) => assignment.role === "teacher")) {
          throw new BackendApiError("Tài khoản chưa được phân công vai trò giáo viên trong tổ chức này.", "ROLE_MISMATCH", 403);
        }
        return backendApi.lessons(organizationId, { state: "ACTIVE" });
      })
      .then((page) => {
        if (!active) return;
        const visibleItems = withoutArchivedLessons(page.items, hiddenArchivedLessonIds.current);
        const pinned = pendingRemixSummary.current;
        const includesPinned = pinned && visibleItems.some((item) => item.lesson_id === pinned.lesson_id);
        if (includesPinned) pendingRemixSummary.current = null;
        const visiblePinned = pinned && !hiddenArchivedLessonIds.current.has(pinned.lesson_id) ? pinned : null;
        setItems(visiblePinned && !includesPinned ? [visiblePinned, ...visibleItems] : visibleItems);
        setNextCursor(page.next_cursor);
      })
      .catch((cause: unknown) => { if (active) setPageError(backendMessage(cause)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [organizationId, reload]);

  useEffect(() => {
    let active = true;
    if (!selectedId) {
      setDetail(null);
      setDetailError(null);
      return () => { active = false; };
    }
    if (skipNextDetailLoad.current === selectedId) {
      skipNextDetailLoad.current = null;
      return;
    }
    setDetail(null);
    setContent(blankContent());
    touchedFields.reset();
    setActivityDetailsOverrides({});
    setDetailError(null);
    setStaleRevision(false);
    backendApi.teacherLesson(organizationId, selectedId)
      .then((result) => {
        if (!active) return;
        setDetail(result);
        setActivityDetailsOverrides({});
        if (result.current_version.content) setContent(result.current_version.content);
        else setDetailError("Phiên bản hiện tại chưa có nội dung giáo án để chỉnh sửa.");
      })
      .catch((cause: unknown) => { if (active) setDetailError(backendMessage(cause)); })
      .finally(() => { if (active) setSaving(false); });
    return () => { active = false; };
  }, [organizationId, selectedId]);

  useEffect(() => {
    if (detailError) {
      detailErrorRef.current?.scrollIntoView?.({ block: "nearest" });
    }
  }, [detailError]);

  const loadMoreLessons = async () => {
    const cursor = nextCursor;
    if (!cursor || !organizationId || loadingMore) return;
    setLoadingMore(true);
    setMoreError(null);
    try {
      const page = await backendApi.lessons(organizationId, { state: "ACTIVE", cursor });
      const visibleItems = withoutArchivedLessons(page.items, hiddenArchivedLessonIds.current);
      setItems((current) => {
        const byId = new Map<string, LessonSummary>(current.map((item) => [item.lesson_id, item] as const));
        visibleItems.forEach((item) => byId.set(item.lesson_id, item));
        return Array.from(byId.values());
      });
      setNextCursor(page.next_cursor);
    } catch (cause) {
      setMoreError(backendMessage(cause));
    } finally {
      setLoadingMore(false);
    }
  };

  const resetTouched = touchedFields.reset;
  useEffect(() => { resetTouched(); }, [selectedId, resetTouched]);
  useEffect(() => { shownLessonId.current = selectedId; }, [selectedId]);

  // `?lesson=` opens one lesson once. When the page stops showing it (archived, back to the list,
  // another lesson, a new lesson) the address drops the parameter, so a reload does not open it again.
  useEffect(() => {
    if (!linkedLessonId || selectedId === linkedLessonId) return;
    const params = new URLSearchParams(location.search);
    if (params.get("lesson") !== linkedLessonId) return;
    params.delete("lesson");
    const search = params.toString();
    navigate({ pathname: location.pathname, search: search ? `?${search}` : "", hash: location.hash }, { replace: true });
  }, [linkedLessonId, selectedId, location.pathname, location.search, location.hash, navigate]);

  const updateContent = (change: Partial<LessonContent>) => {
    if (selectedId) {
      setContent((current) => ({ ...current, ...change }));
      return;
    }
    setDraft((current) => ({ ...current, ...change }));
    // An edit after the confirmation asks for it again.
    setAiReview((current) => (current === "confirmed" ? "pending" : current));
  };
  const updateActivity = (index: number, change: Partial<LessonActivity>) => updateContent({
    activities: content.activities.map((activity, i) => i === index ? { ...activity, ...change } : activity),
  });

  const moveActivity = (index: number, direction: -1 | 1) => {
    const target = index + direction;
    if (target < 0 || target >= content.activities.length) return;
    // The open or closed "Thêm chi tiết" block travels with its activity.
    setActivityDetailsOverrides((current) => {
      const next = { ...current };
      const fromOpen = current[index];
      const toOpen = current[target];
      if (toOpen === undefined) delete next[index]; else next[index] = toOpen;
      if (fromOpen === undefined) delete next[target]; else next[target] = fromOpen;
      return next;
    });
    updateContent({ activities: moveListItem(content.activities, index, direction) });
  };

  const newLesson = () => {
    setSelectedId(null);
    setDetail(null);
    setContent(blankContent());
    touchedFields.reset();
    setActivityDetailsOverrides({});
    setDetailError(null);
    setStaleRevision(false);
    setRemixProvenance(null);
    setActiveTab("content");
    setSearchDisclosureOpen(false);
    setEditing(false);
  };

  const startNewDraft = () => {
    clearAiWorkflowDraft();
    newLesson();
    setShowEditor(true);
  };

  const requestNewLesson = () => {
    if (hasUnsavedContent || (!selectedId && hasNewDraft)) setConfirmReset(true);
    else { newLesson(); setShowEditor(true); }
  };

  const openLesson = (id: string) => {
    const open = () => {
      setRemixProvenance(null);
      setActiveTab("content");
      setSelectedId(id);
      setShowEditor(true);
      setEditing(false);
    };
    if (id === selectedId) open();
    else leave.ask(open);
  };

  const openRemixedLesson = (result: RemixLessonResult, hit: PublicLessonHit) => {
    const remixed = result.lesson;
    setShowEditor(true);
    // A fresh copy is there to be adapted, so it opens in the form.
    setEditing(true);
    skipNextDetailLoad.current = remixed.lesson_id;
    setSelectedId(remixed.lesson_id);
    setDetail(remixed);
    setActivityDetailsOverrides({});
    if (remixed.current_version.content) setContent(remixed.current_version.content);
    setDetailError(null);
    setStaleRevision(false);
    setActiveTab("content");
    setRemixProvenance({ title: hit.title, lessonId: result.source.lesson_id, versionId: result.source.version_id });
    const summary: LessonSummary = {
      contract: "LessonSummaryV1",
      lesson_id: remixed.lesson_id,
      title: remixed.current_version.content?.title ?? hit.title,
      topic: remixed.current_version.content?.topic ?? hit.topic,
      target_age_band_ref: remixed.current_version.content?.target_age_band_ref ?? null,
      target_age_band_version: remixed.current_version.content?.target_age_band_version ?? null,
      current_version_no: remixed.current_version.version_no,
      review_state: remixed.current_version.review_state,
      visibility: remixed.visibility,
      activity_count: remixed.current_version.content?.activities.length ?? hit.activity_count,
      updated_at: remixed.updated_at,
    };
    pendingRemixSummary.current = summary;
    setItems((current) => [summary, ...current.filter((item) => item.lesson_id !== remixed.lesson_id)]);
    setReload((value) => value + 1);
  };

  const normalizedContent = (): LessonContent => withIllustration({
    ...content,
    title: content.title.trim(),
    topic: content.topic.trim(),
    target_age_band_ref: content.target_age_band_ref,
    objectives: content.objectives.map((objective) => objective.trim()).filter(Boolean),
    drawing_subject: content.drawing_subject.trim(),
    drawing_steps_text: content.drawing_steps_text.trim(),
    subject_learning_notes: content.subject_learning_notes.trim(),
    script_direction: content.script_direction?.trim() || null,
    activities: content.activities.map((activity) => ({
      ...activity,
      title: activity.title.trim(),
      objective: activity.objective.trim(),
      materials_text: activity.materials_text.trim(),
      preparation_text: activity.preparation_text.trim(),
      instructions_text: activity.instructions_text.trim(),
      observation_notes: activity.observation_notes.trim(),
      safety_notes: activity.safety_notes.trim(),
    })),
  }, content.illustration);

  const save = async (event: React.FormEvent) => {
    event.preventDefault();
    if (needsReview || suggesting) return;
    const payload = normalizedContent();
    // The form has `noValidate`: the browser shows no bubble of its own, so every missing field
    // gets its Vietnamese message under the field and the first one takes the focus.
    const missing = missingRequiredFields(payload, storedContent);
    if (missing.length > 0) {
      missing.forEach((field) => touchedFields.touch(field.key));
      setDetailError(null);
      setStaleRevision(false);
      document.getElementById(missing[0].controlId)?.focus();
      return;
    }
    if (payload.activities.length === 0) {
      setDetailError("Giáo án cần ít nhất một hoạt động.");
      return;
    }
    if (payload.objectives.length > 12 || payload.objectives.some((objective) => objective.length > 1000)) {
      setDetailError("Số mục tiêu tối đa 12 và mỗi mục tiêu tối đa 1.000 ký tự.");
      return;
    }
    if (payload.drawing_steps_text.length > 4000 || payload.subject_learning_notes.length > 5000) {
      setDetailError("Các bước vẽ tối đa 4.000 ký tự và ghi chú kiến thức tối đa 5.000 ký tự.");
      return;
    }
    setSaving(true);
    setDetailError(null);
    // The create key is kept with the draft: a retry after leaving the screen reuses it.
    const createSignature = JSON.stringify(["create-lesson", organizationId, payload]);
    const createKey = createCommand?.signature === createSignature ? createCommand.key : createIdempotencyKey();
    if (!detail) setCreateCommand({ signature: createSignature, key: createKey });
    // FEAT-066 C4: the update key belongs to this lesson, revision and payload (retry reuses it).
    const updateSignature = detail
      ? commandSignature("update-lesson", organizationId, detail.lesson_id, detail.revision, payload)
      : null;
    try {
      const result = detail && updateSignature
        ? await backendApi.updateLesson(organizationId, detail, payload, keyForCommand(mutationKeys.current, updateSignature))
        : await backendApi.createLesson(organizationId, payload, createKey);
      setSelectedId(result.lesson_id);
      setDetail(result);
      if (result.current_version.content) setContent(result.current_version.content);
      setItems((current) => [
        { contract: "LessonSummaryV1", lesson_id: result.lesson_id, title: payload.title, topic: payload.topic, target_age_band_ref: payload.target_age_band_ref, target_age_band_version: payload.target_age_band_version, current_version_no: result.current_version.version_no, review_state: result.current_version.review_state, visibility: result.visibility, activity_count: payload.activities.length, updated_at: result.updated_at },
        ...current.filter((item) => item.lesson_id !== result.lesson_id),
      ]);
      if (!detail) clearAiWorkflowDraft();
      if (updateSignature) mutationKeys.current.delete(updateSignature);
      setEditing(false);
      showToast(detail ? "Đã cập nhật giáo án." : "Đã tạo giáo án riêng tư.", "ok");
    } catch (cause) {
      setDetailError(backendMessage(cause));
      setStaleRevision(isStaleRevision(cause));
    } finally {
      setSaving(false);
    }
  };

  const requestPublic = async () => {
    if (!detail) return;
    setSaving(true);
    setDetailError(null);
    const requestSignature = JSON.stringify(["request-public-review", organizationId, detail.lesson_id, detail.current_version.version_id]);
    let requestKey = mutationKeys.current.get(requestSignature);
    if (!requestKey) {
      requestKey = createIdempotencyKey();
      mutationKeys.current.set(requestSignature, requestKey);
    }
    try {
      const lessonId = detail.lesson_id;
      const versionId = detail.current_version.version_id;
      const grant = await backendApi.requestPublicReview(organizationId, detail, requestKey);
      mutationKeys.current.delete(requestSignature);
      // The request is recorded. Every status of this lesson on the page shows the new state at
      // once (header chip, list row, version history); none of them waits for the read below.
      if (grant.state === "PENDING_REVIEW") {
        setDetail((current) => current && current.lesson_id === lessonId && current.current_version.version_id === versionId
          ? { ...current, current_version: { ...current.current_version, review_state: "PENDING_REVIEW" as const } }
          : current);
        setItems((current) => current.map((item) => item.lesson_id === lessonId ? { ...item, review_state: "PENDING_REVIEW" as const } : item));
      }
      showToast("Đã gửi yêu cầu duyệt công khai tới quản lý nhà trường.", "ok");
      setReload((value) => value + 1);
      try {
        const updated = await backendApi.teacherLesson(organizationId, lessonId);
        if (shownLessonId.current === lessonId) {
          setDetail(updated);
          if (updated.current_version.content) setContent(updated.current_version.content);
        }
      } catch {
        // The request went through; a failed read keeps the state shown above and is no error.
      }
    } catch (cause) {
      setDetailError(backendMessage(cause));
      setStaleRevision(isStaleRevision(cause));
    } finally {
      setSaving(false);
    }
  };

  const activePendingArchive = pendingArchive &&
    detail &&
    selectedId === pendingArchive.detail.lesson_id &&
    detail.lesson_id === pendingArchive.detail.lesson_id &&
    detail.revision === pendingArchive.detail.revision &&
    organizationId === pendingArchive.organizationId
    ? pendingArchive
    : null;

  if (pendingArchive && !activePendingArchive) {
    setPendingArchive(null);
  }

  const requestArchive = () => {
    if (!detail || saving || activePendingArchive) return;
    setPendingArchive({ organizationId, detail });
  };

  const confirmArchive = async () => {
    const target = activePendingArchive;
    if (!target || saving) return;
    setPendingArchive(null);
    setSaving(true);
    setDetailError(null);
    const archiveSignature = commandSignature("archive-lesson", target.organizationId, target.detail.lesson_id, target.detail.revision);
    try {
      await backendApi.archiveLesson(target.organizationId, target.detail, keyForCommand(mutationKeys.current, archiveSignature));
      mutationKeys.current.delete(archiveSignature);
      showToast("Đã lưu trữ giáo án.", "ok");
      hiddenArchivedLessonIds.current.add(target.detail.lesson_id);
      setItems((current) => current.filter((item) => item.lesson_id !== target.detail.lesson_id));
      newLesson();
      setShowEditor(false);
      setReload((value) => value + 1);
    } catch (cause) {
      setDetailError(backendMessage(cause));
      setStaleRevision(isStaleRevision(cause));
    } finally {
      setSaving(false);
    }
  };

  // FEAT-066 C4 (review C4-IMPL-R1-01): load the current version on request only. The form text is
  // replaced only by this click, so a stale save never overwrites another change (SRS 21.4).
  const reloadCurrentVersion = async () => {
    if (!detail) return;
    setSaving(true);
    try {
      const current = await backendApi.teacherLesson(organizationId, detail.lesson_id);
      setDetail(current);
      setActivityDetailsOverrides({});
      if (current.current_version.content) setContent(current.current_version.content);
      setDetailError(null);
      setStaleRevision(false);
    } catch (cause) {
      setDetailError(backendMessage(cause));
    } finally {
      setSaving(false);
    }
  };

  const startEditing = () => {
    touchedFields.reset();
    setActiveTab("content");
    setEditing(true);
  };

  const discardEdits = () => {
    setConfirmDiscard(false);
    setContent(detail?.current_version.content ?? blankContent());
    setActivityDetailsOverrides({});
    setDetailError(null);
    setStaleRevision(false);
    touchedFields.reset();
    setEditing(false);
  };

  const cancelEditing = () => {
    if (!selectedId) { showList(); return; }
    if (hasUnsavedContent) setConfirmDiscard(true);
    else discardEdits();
  };

  const detailReviewMeta = detail ? teacherStatusMeta(detail.current_version.review_state, "lesson") : null;
  const detailVisibilityMeta = detail ? teacherStatusMeta(detail.visibility, "visibility") : null;
  const returnReason = lessonReturnReason(detail?.current_version);
  const canRequestPublic = Boolean(detail && detail.current_version.review_state !== "PENDING_REVIEW" && detail.visibility !== "PUBLIC");
  const actionHint = !saving && selectedId && !detail
    ? "Đang tải dữ liệu giáo án để bật nút lưu."
    : canRequestPublic
      ? "Giáo án mặc định ở chế độ riêng tư. Gửi duyệt công khai để quản lý nhà trường xem xét."
      : detail?.current_version.review_state === "PENDING_REVIEW"
        ? "Giáo án đang chờ quản lý nhà trường duyệt công khai."
        : undefined;

  const filteredLessons = items.filter((item) => (!reviewFilter || item.review_state === reviewFilter) &&
    matchesTeacherSearch(query, item.title, item.topic));
  const reviewStates = [...new Set(items.map((item) => item.review_state))];
  const showList = () => leave.ask(() => {
    if (selectedId) newLesson();
    setShowEditor(false);
  });

  return (
    <div className="s2l-page teacher-workspace">
      <PageHeading
        eyebrow="Giáo viên · Học liệu"
        title="Giáo án"
        description="Soạn thảo giáo án, mục tiêu học tập và các hoạt động thực hành cho lớp học."
        action={
          <div className="teacher-page-actions">
            <Button type="button" variant="ghost" className="is-ghost" onClick={() => leave.ask(() => navigate("/teacher/t03-document-import-review"))}>
              <Icon name="upload" size={16} /> Nhập tài liệu
            </Button>
            <Button type="button" variant="ghost" className="is-ghost" onClick={() => leave.ask(() => navigate("/teacher/t12-activities"))}>
              <Icon name="palette" size={16} /> Hoạt động
            </Button>
            <Button type="button" variant="primary" onClick={requestNewLesson}>
              <Icon name="plus" size={16} /> Giáo án mới
            </Button>
          </div>
        }
      />
      {!hasAuthBridge && <BackendModeNotice roleLabel="Giáo viên" />}
      {pageError && <BackendNotice title="Không tải được danh sách giáo án" tone="error">{pageError}</BackendNotice>}
      {!editorOpen && <section className="teacher-directory" aria-labelledby="teacher-lesson-list-title">
        <TeacherPanelHeading id="teacher-lesson-list-title" title="Giáo án của tôi">
          <Button type="button" variant="secondary" size="sm" disabled={loading} onClick={() => setReload((value) => value + 1)}>Tải lại</Button>
        </TeacherPanelHeading>
        <div className="teacher-toolbar">
          <TeacherSearch label="Tìm giáo án theo tên hoặc chủ đề" value={query} onChange={setQuery} />
          <TeacherFilter label="Trạng thái duyệt" value={reviewFilter} onChange={setReviewFilter}>
            <option value="">Tất cả trạng thái duyệt</option>
            {reviewStates.map((state) => <option key={state} value={state}>{teacherStatusMeta(state, "lesson").label}</option>)}
          </TeacherFilter>
          {hasNewDraft && <Button type="button" onClick={() => setShowEditor(true)}>Tiếp tục bản nháp</Button>}
        </div>
        {loading && <div className="teacher-directory-status"><Alert>Đang tải danh sách…</Alert></div>}
        <DataTable className="teacher-table teacher-clickable-rows" caption="Giáo án của tôi" density="dense" rows={filteredLessons} getRowKey={(item) => item.lesson_id} loading={loading && items.length === 0}
          columns={[
            { key: "title", header: "Giáo án", render: (item) => <strong className="teacher-row-title">{item.title}</strong> },
            { key: "topic", header: "Chủ đề", render: (item) => item.topic },
            { key: "age", header: "Nhóm tuổi", render: (item) => item.target_age_band_ref ? teacherAgeBandLabel(item.target_age_band_ref) : "—" },
            { key: "version", header: "Phiên bản", render: (item) => item.current_version_no },
            { key: "review", header: "Trạng thái duyệt", render: (item) => {
              const review = teacherStatusMeta(item.review_state, "lesson");
              return <StatusBadge tone={review.tone} size="sm" dot>{review.label}</StatusBadge>;
            } },
            { key: "visibility", header: "Phạm vi", render: (item) => {
              const visibility = teacherStatusMeta(item.visibility, "visibility");
              return <StatusBadge tone={visibility.tone} size="sm">{visibility.label}</StatusBadge>;
            } },
            { key: "open", header: <span className="sr-only">Thao tác</span>, className: "teacher-row-chevron-cell", render: (item) => <button type="button" className="teacher-row-action teacher-row-chevron" aria-label={"Mở " + item.title}
              aria-pressed={item.lesson_id === selectedId} onClick={() => openLesson(item.lesson_id)}><ChevronRight size={18} aria-hidden="true" /></button> },
          ]}
          emptyState={<EmptyState title={items.length ? "Không có giáo án phù hợp." : "Chưa có giáo án trong tài khoản."} />}
        />
        {moreError && <div className="teacher-directory-status"><BackendNotice title="Không tải được giáo án tiếp theo" tone="error">{moreError}</BackendNotice></div>}
        {nextCursor && <div className="teacher-directory-footer">
          <Button type="button" variant="secondary" size="sm" disabled={loadingMore} onClick={() => void loadMoreLessons()}>{loadingMore ? "Đang tải…" : "Tải thêm giáo án"}</Button>
        </div>}
      </section>}

      <section className="teacher-lesson-editor" hidden={!editorOpen} aria-label="Soạn giáo án">
        <div className="teacher-lesson-editor-nav">
          <Button type="button" variant="secondary" onClick={showList} iconLeft={<ArrowLeft size={16} aria-hidden="true" />}>Quay lại danh sách</Button>
          {items.length > 0 && <details className="teacher-lesson-switcher">
            <summary>Giáo án của tôi</summary>
            <div className="teacher-lesson-switcher-items">
              {items.map((item) => <button key={item.lesson_id} type="button" className="teacher-row-action" aria-pressed={item.lesson_id === selectedId} onClick={(event) => {
                event.currentTarget.closest("details")?.removeAttribute("open");
                openLesson(item.lesson_id);
              }}>{item.title}</button>)}
            </div>
          </details>}
        </div>
          <div className="teacher-panel teacher-lesson-editor-body">
            <div className="teacher-panel-heading teacher-lesson-editor-title">
              <h2>{viewing ? (detail?.current_version.content?.title || "Giáo án") : selectedId ? "Cập nhật giáo án" : "Tạo giáo án"}</h2>
              {detail && detailReviewMeta && detailVisibilityMeta && (
                <div className="tp-chip-row">
                  <span className="tp-value-chip">Phiên bản {detail.revision}</span>
                  <StatusBadge tone={detailReviewMeta.tone} dot>{detailReviewMeta.label}</StatusBadge>
                  <StatusBadge tone={detailVisibilityMeta.tone}>{detailVisibilityMeta.label}</StatusBadge>
                </div>
              )}
            </div>
            {remixProvenance && detail?.lesson_id === selectedId && (
              <p className="tw-item" role="status">Tạo từ bài công khai “{remixProvenance.title}”.</p>
            )}
            {returnReason && (
              <BackendNotice title={LESSON_RETURN_REASON_LABEL} tone="warn">
                <LessonReturnReasonText reason={returnReason} />
              </BackendNotice>
            )}
            {preview.open && preview.deck.slides.length > 0 && <TeacherDeckPresentation deck={preview.deck} picture={previewPicture} activitiesApproved={!(editing && hasUnsavedContent) && detail?.current_version.review_state === "APPROVED"} onClose={preview.closePreview} status={editing && hasUnsavedContent ? { label: "Bản xem trước", note: "nội dung chưa lưu" } : { label: detailReviewMeta?.label ?? "Bản nháp", note: detail?.current_version.review_state === "APPROVED" ? null : "cần giáo viên rà soát trước khi sử dụng" }} />}
            {selectedId && !detail && !detailError && <p className="tw-sub">Đang tải nội dung phiên bản hiện tại…</p>}

            {detail && (
              <Tabs
                items={LESSON_TABS}
                value={activeTab}
                onValueChange={(value) => setActiveTab(value as LessonTab)}
                label="Mục quản lý giáo án"
                idPrefix={tabIdBase}
              />
            )}

            {detailError && (
              <div ref={detailErrorRef}>
                <BackendNotice title="Không thể lưu hoặc tải phiên bản" tone="error">
                  {detailError}
                  {staleRevision && detail && (
                    <>
                      {" "}
                      <Button type="button" variant="secondary" size="sm" disabled={saving} onClick={() => void reloadCurrentVersion()}>
                        Tải lại bản hiện tại (bỏ chỉnh sửa chưa lưu)
                      </Button>
                    </>
                  )}
                </BackendNotice>
              </div>
            )}

            {!selectedId && (
              <details className="tp-collapsible teacher-lesson-search-disclosure" open={searchDisclosureOpen}>
                <summary
                  className="tp-collapsible-summary"
                  onClick={(event) => {
                    event.preventDefault();
                    setSearchDisclosureOpen((open) => !open);
                  }}
                >
                  <span className="tp-collapsible-title">
                    <Icon name="search" size={16} />
                    <span>Sao chép từ bài học công khai</span>
                  </span>
                  <Icon name="chevron-down" size={16} />
                </summary>
                <div className="tp-collapsible-body">
                  <PublicLessonSearchPanel organizationId={organizationId} onRemixed={openRemixedLesson} />
                </div>
              </details>
            )}

            <div
              role={detail ? "tabpanel" : undefined}
              id={detail ? `${tabIdBase}-panel-content` : undefined}
              aria-labelledby={detail ? `${tabIdBase}-tab-content` : undefined}
              hidden={Boolean(detail) && activeTab !== "content"}
              className="teacher-lesson-tabpanel"
            >
              {viewing && detail?.current_version.content && (
                <div className="teacher-lesson-view">
                  <LessonIllustrationPanel
                    key={detail.lesson_id}
                    organizationId={organizationId}
                    lessonId={detail.lesson_id}
                    subject={detail.current_version.content.drawing_subject}
                    topic={detail.current_version.content.topic}
                    illustration={detail.current_version.content.illustration}
                    editing={false}
                  />
                  <LessonReadView content={detail.current_version.content} />
                </div>
              )}
              {!viewing && <form id={`${tabIdBase}-form`} className="teacher-lesson-form" noValidate onSubmit={(event) => void save(event)}>
                <fieldset className="tp-form-column lesson-ai-lock" disabled={suggesting}>
                  <section className="cozy-form-section" aria-labelledby="lesson-sec-general">
                    <div className="tp-form-section-intro">
                      <h3 id="lesson-sec-general">Thông tin chung</h3>
                      <p>Tên giáo án, chủ đề, nhóm tuổi, đối tượng trẻ sẽ vẽ và mục tiêu học tập.</p>
                    </div>
                    <div className="cozy-form-grid">
                      <FormField error={touchedFields.errorFor("title", !content.title.trim(), "Nhập tiêu đề.")} className="cozy-span-3" label="Tiêu đề" htmlFor="lesson-title" required>
                        <input onBlur={() => touchedFields.touch("title")} id="lesson-title" className="cozy-input" maxLength={160} required value={content.title} onChange={(event) => updateContent({ title: event.target.value })} />
                      </FormField>
                      <FormField error={touchedFields.errorFor("topic", !content.topic.trim(), "Nhập chủ đề.")} className="cozy-span-3" label="Chủ đề" htmlFor="lesson-topic" required>
                        <input onBlur={() => touchedFields.touch("topic")} id="lesson-topic" className="cozy-input" maxLength={120} required value={content.topic} onChange={(event) => updateContent({ topic: event.target.value })} />
                      </FormField>
                      <FormField error={touchedFields.errorFor("ageBand", !keepingOlderBand && !isTeacherAgeBand(content.target_age_band_ref, content.target_age_band_version), "Hãy chọn nhóm tuổi.")} className="cozy-span-3" label="Nhóm tuổi" htmlFor="lesson-age-band" required>
                        <Select
                          id="lesson-age-band"
                          value={keepingOlderBand || isTeacherAgeBand(content.target_age_band_ref, content.target_age_band_version) ? content.target_age_band_ref : ""}
                          required
                          aria-describedby={detail && !keepingOlderBand && !isTeacherAgeBand(content.target_age_band_ref, content.target_age_band_version) ? "lesson-age-band-hint" : undefined}
                          onChange={(event) => {
                            const band = TEACHER_AGE_BANDS.find((item) => item.ref === event.target.value);
                            if (band) updateContent({ target_age_band_ref: band.ref, target_age_band_version: band.version });
                          }}
                        >
                          {keepingOlderBand && <option value={content.target_age_band_ref} disabled>Nhóm tuổi khác</option>}
                          <option value="" disabled>Chọn nhóm tuổi</option>
                          {TEACHER_AGE_BANDS.map((band) => <option key={band.ref} value={band.ref}>{band.label}</option>)}
                        </Select>
                      </FormField>
                      {detail && !keepingOlderBand && !isTeacherAgeBand(content.target_age_band_ref, content.target_age_band_version) && (
                        <p id="lesson-age-band-hint" className="cozy-form-hint cozy-span-6">Nhóm tuổi cũ không còn được dùng, hãy chọn lại.</p>
                      )}
                      <FormField error={touchedFields.errorFor("subject", !content.drawing_subject.trim(), "Nhập đối tượng cần vẽ.")} className="cozy-span-3" label="Đối tượng cần vẽ" htmlFor="lesson-drawing-subject" required>
                        <input onBlur={() => touchedFields.touch("subject")} id="lesson-drawing-subject" className="cozy-input" maxLength={160} required value={content.drawing_subject} onChange={(event) => updateContent({ drawing_subject: event.target.value })} />
                      </FormField>
                      <FormField error={touchedFields.errorFor("objectives", !content.objectives.join("").trim(), "Nhập ít nhất một mục tiêu.")} className="cozy-span-6" label="Mục tiêu học tập" htmlFor="lesson-objectives" required help="Mỗi dòng một mục tiêu. Tối đa 12 mục, mỗi mục tối đa 1.000 ký tự.">
                        <AutoGrowTextarea onBlur={() => touchedFields.touch("objectives")} id="lesson-objectives"className="cozy-textarea" rows={3} style={{ minHeight: 96 }} maxLength={12000} value={content.objectives.join("\n")} onValueChange={(next) => updateContent({ objectives: next.split("\n") })} />
                      </FormField>
                    </div>
                  </section>

                  {!selectedId && <LessonAiAssist content={draft} />}

                  <LessonIllustrationPanel
                    key={selectedId ?? "new"}
                    organizationId={organizationId}
                    lessonId={detail?.lesson_id ?? null}
                    subject={content.drawing_subject}
                    topic={content.topic}
                    illustration={content.illustration}
                    editing
                    disabled={saving}
                    onChange={(illustration) => updateContent({ illustration })}
                    onLocalPicture={(assetRef, file) => setLocalPictures((current) => new Map(current).set(assetRef, file))}
                  />

                  <section className="cozy-form-section" aria-labelledby="lesson-sec-script">
                    <div className="tp-form-section-intro">
                      <h3 id="lesson-sec-script">Vẽ và kịch bản</h3>
                      <p>Các bước trẻ thực hiện nét vẽ, ghi chú kiến thức và định hướng lời kể.</p>
                    </div>
                    <div className="cozy-form-grid">
                      <FormField error={touchedFields.errorFor("steps", !content.drawing_steps_text.trim(), "Nhập các bước hướng dẫn vẽ.")} className="cozy-span-6" label="Các bước hướng dẫn vẽ" htmlFor="lesson-drawing-steps" required>
                        <AutoGrowTextarea onBlur={() => touchedFields.touch("steps")} id="lesson-drawing-steps" className="cozy-textarea" rows={3} style={{ minHeight: 96 }} maxLength={4000} required value={content.drawing_steps_text} onValueChange={(next) => updateContent({ drawing_steps_text: next })} />
                      </FormField>
                      <FormField error={touchedFields.errorFor("notes", !content.subject_learning_notes.trim(), "Nhập ghi chú kiến thức.")} className="cozy-span-3" label="Ghi chú kiến thức" htmlFor="lesson-learning-notes" required>
                        <AutoGrowTextarea onBlur={() => touchedFields.touch("notes")} id="lesson-learning-notes" className="cozy-textarea" rows={3} style={{ minHeight: 96 }} maxLength={5000} required value={content.subject_learning_notes} onValueChange={(next) => updateContent({ subject_learning_notes: next })} />
                        {content.target_age_band_ref === "age-36-71-months-v1" && content.subject_learning_notes.trim()
                          && preschoolNotesWarning(content.subject_learning_notes) && (
                            <p className="s2l-note" role="status">
                              Nên viết 4 câu, mỗi câu tối đa 10 từ, lần lượt nêu tên, đặc điểm, âm thanh hoặc công dụng và nơi sống hoặc làm việc.
                              Tránh chữ số, số đếm trên năm, đơn vị đo và thuật ngữ khoa học.
                            </p>
                          )}
                      </FormField>
                      <FormField className="cozy-span-3" label="Định hướng kịch bản" htmlFor="lesson-script-direction" labelAction={<span className="cozy-form-optional">(không bắt buộc)</span>}>
                        <AutoGrowTextarea id="lesson-script-direction" className="cozy-textarea" rows={3} style={{ minHeight: 96 }} maxLength={2000} value={content.script_direction ?? ""} onValueChange={(next) => updateContent({ script_direction: next || null })} />
                      </FormField>
                      <label className="cozy-form-checkbox-card cozy-span-6">
                        <input type="checkbox" checked={content.script_following_allowed} onChange={(event) => updateContent({ script_following_allowed: event.target.checked })} />
                        <span>Cho phép bám theo định hướng kịch bản</span>
                      </label>
                    </div>
                  </section>

                  <section className="cozy-form-section" aria-labelledby="lesson-sec-activities">
                    <div className="cozy-form-section-head">
                      <div className="tp-form-section-intro" style={{ borderBottom: 0, paddingBottom: 0 }}>
                        <h3 id="lesson-sec-activities">Hoạt động thực hành</h3>
                        <p>Các hoạt động gợi mở, chuẩn bị vật liệu và lưu ý an toàn cho trẻ.</p>
                      </div>
                      <Button type="button" variant="secondary" size="sm" disabled={content.activities.length >= 24} iconLeft={<Icon name="plus" size={15} />} onClick={() => updateContent({ activities: [...content.activities, blankActivityDraft()] })}>
                        Thêm hoạt động
                      </Button>
                    </div>
                    <div className="teacher-lesson-activities">
                      {content.activities.map((activity, index) => {
                        const isDetailsOpen = activityDetailsOverrides[index] ?? activityHasDetails(activity);
                        return (
                          <section key={index} className="cozy-form-section cozy-form-grid teacher-lesson-activity-item">
                            <div className="cozy-form-section-head cozy-span-6">
                              <h4>Hoạt động {index + 1}</h4>
                              {content.activities.length > 1 && (
                                <div className="teacher-lesson-activity-tools">
                                <Button type="button" variant="secondary" size="sm" disabled={index === 0} aria-label={`Chuyển hoạt động ${index + 1} lên trên`} onClick={() => moveActivity(index, -1)}>
                                  ↑ Lên
                                </Button>
                                <Button type="button" variant="secondary" size="sm" disabled={index === content.activities.length - 1} aria-label={`Chuyển hoạt động ${index + 1} xuống dưới`} onClick={() => moveActivity(index, 1)}>
                                  ↓ Xuống
                                </Button>
                                <Button
                                  type="button"
                                  variant="danger"
                                  size="sm"
                                  className="tp-quiet-danger"
                                  onClick={() => {
                                    setActivityDetailsOverrides((current) => {
                                      const next: Record<number, boolean> = {};
                                      Object.entries(current).forEach(([key, value]) => {
                                        const idx = Number(key);
                                        if (idx < index) next[idx] = value;
                                        else if (idx > index) next[idx - 1] = value;
                                      });
                                      return next;
                                    });
                                    updateContent({ activities: content.activities.filter((_, i) => i !== index) });
                                  }}
                                >
                                  Xóa hoạt động này
                                </Button>
                                </div>
                              )}
                            </div>
                            <FormField error={touchedFields.errorFor(`activity-title-${index}`, !activity.title.trim(), "Nhập tên hoạt động.")} className="cozy-span-4" label="Tên hoạt động" htmlFor={`lesson-activity-title-${index}`} required>
                              <input onBlur={() => touchedFields.touch(`activity-title-${index}`)} id={`lesson-activity-title-${index}`} className="cozy-input" maxLength={160} required value={activity.title} onChange={(event) => updateActivity(index, { title: event.target.value })} />
                            </FormField>
                            <FormField className="cozy-span-2" label="Loại hoạt động" htmlFor={`lesson-activity-kind-${index}`} required>
                              <Select id={`lesson-activity-kind-${index}`} aria-label="Loại hoạt động" value={activity.activity_kind} onChange={(event) => updateActivity(index, { activity_kind: event.target.value as LessonActivity["activity_kind"] })}>
                                <option value="outdoor">Ngoài trời</option><option value="indoor">Trong lớp</option><option value="mixed">Kết hợp</option>
                              </Select>
                            </FormField>
                            <FormField error={touchedFields.errorFor(`activity-objective-${index}`, !activity.objective.trim(), "Nhập mục tiêu.")} className="cozy-span-3" label="Mục tiêu" htmlFor={`lesson-activity-objective-${index}`} required>
                              <AutoGrowTextarea onBlur={() => touchedFields.touch(`activity-objective-${index}`)} id={`lesson-activity-objective-${index}`} className="cozy-textarea" rows={3} style={{ minHeight: 96 }} maxLength={1000} required value={activity.objective} onValueChange={(next) => updateActivity(index, { objective: next })} />
                            </FormField>
                            <FormField error={touchedFields.errorFor(`activity-instructions-${index}`, !activity.instructions_text.trim(), "Nhập hướng dẫn.")} className="cozy-span-3" label="Hướng dẫn" htmlFor={`lesson-activity-instructions-${index}`} required>
                              <AutoGrowTextarea onBlur={() => touchedFields.touch(`activity-instructions-${index}`)} id={`lesson-activity-instructions-${index}`} className="cozy-textarea" rows={3} style={{ minHeight: 96 }} maxLength={5000} required value={activity.instructions_text} onValueChange={(next) => updateActivity(index, { instructions_text: next })} />
                            </FormField>
                            <FormField className="cozy-span-6" label="An toàn" htmlFor={`lesson-activity-safety-${index}`} labelAction={<span className="cozy-form-optional">(không bắt buộc)</span>}>
                              <AutoGrowTextarea id={`lesson-activity-safety-${index}`} className="cozy-textarea" rows={3} style={{ minHeight: 96 }} maxLength={3000} value={activity.safety_notes} onValueChange={(next) => updateActivity(index, { safety_notes: next })} />
                            </FormField>
                            <details className="teacher-activity-details cozy-span-6" open={isDetailsOpen}>
                              <summary
                                className="teacher-activity-details-summary"
                                onClick={(event) => {
                                  event.preventDefault();
                                  setActivityDetailsOverrides((current) => ({ ...current, [index]: !isDetailsOpen }));
                                }}
                              >
                                <span>Thêm chi tiết</span>
                                <Icon name="chevron-down" size={15} />
                              </summary>
                              <div className="cozy-form-grid teacher-activity-details-body">
                                <FormField className="cozy-span-3" label="Vật liệu" htmlFor={`lesson-activity-materials-${index}`} labelAction={<span className="cozy-form-optional">(không bắt buộc)</span>}>
                                  <AutoGrowTextarea id={`lesson-activity-materials-${index}`} className="cozy-textarea" rows={3} style={{ minHeight: 96 }} maxLength={2000} value={activity.materials_text} onValueChange={(next) => updateActivity(index, { materials_text: next })} />
                                </FormField>
                                <FormField className="cozy-span-3" label="Chuẩn bị" htmlFor={`lesson-activity-prep-${index}`} labelAction={<span className="cozy-form-optional">(không bắt buộc)</span>}>
                                  <AutoGrowTextarea id={`lesson-activity-prep-${index}`} className="cozy-textarea" rows={3} style={{ minHeight: 96 }} maxLength={2000} value={activity.preparation_text} onValueChange={(next) => updateActivity(index, { preparation_text: next })} />
                                </FormField>
                                <FormField className="cozy-span-6" label="Lưu ý quan sát" htmlFor={`lesson-activity-observation-${index}`} labelAction={<span className="cozy-form-optional">(không bắt buộc)</span>}>
                                  <AutoGrowTextarea id={`lesson-activity-observation-${index}`} className="cozy-textarea" rows={3} style={{ minHeight: 96 }} maxLength={3000} value={activity.observation_notes} onValueChange={(next) => updateActivity(index, { observation_notes: next })} />
                                </FormField>
                              </div>
                            </details>
                          </section>
                        );
                      })}
                    </div>
                  </section>

                  {!selectedId && aiReview !== "none" && (
                    <label className="cozy-form-checkbox-card">
                      <input type="checkbox" checked={aiReview === "confirmed"} onChange={(event) => setAiReview(event.target.checked ? "confirmed" : "pending")} />
                      <span>Tôi đã đọc và rà soát các trường giáo án, hoạt động và lưu ý an toàn ở trên.</span>
                    </label>
                  )}
                </fieldset>
              </form>}
              {detail && !viewing && <section className="teacher-lesson-source-documents" aria-labelledby="lesson-source-documents">
                <h3 id="lesson-source-documents">Tài liệu nguồn</h3>
                <TeacherApiImportPage key={detail.lesson_id} embedded lessonId={detail.lesson_id} />
              </section>}
            </div>

            {detail && (
              <div
                role="tabpanel"
                id={`${tabIdBase}-panel-share`}
                aria-labelledby={`${tabIdBase}-tab-share`}
                hidden={activeTab !== "share"}
                className="teacher-lesson-tabpanel"
              >
                <TeacherPrivateSharePanel key={detail.lesson_id} organizationId={organizationId} lesson={detail} />
              </div>
            )}

            {detail && (
              <div
                role="tabpanel"
                id={`${tabIdBase}-panel-versions`}
                aria-labelledby={`${tabIdBase}-tab-versions`}
                hidden={activeTab !== "versions"}
                className="teacher-lesson-tabpanel"
              >
                <LessonVersionsPanel key={detail.lesson_id} organizationId={organizationId} lessonId={detail.lesson_id} refreshToken={`${detail.revision}:${detail.current_version.version_id}:${detail.current_version.review_state}`} />
              </div>
            )}
          </div>
              {(!detail || activeTab === "content") && (
                  <FormActionBar
                    className="teacher-lesson-sticky-bar"
                    hint={needsReview ? "Rà soát bản nháp AI rồi đánh dấu xác nhận ở cuối form để tạo giáo án." : actionHint}
                    danger={detail && viewing && (
                      <Button type="button" variant="danger" className="tp-quiet-danger" disabled={saving || Boolean(activePendingArchive)} onClick={requestArchive}>
                        Lưu trữ giáo án
                      </Button>
                    )}
                  >
                    {viewing && canRequestPublic && (
                      <Button type="button" variant="secondary" disabled={saving} iconLeft={<Icon name="share" size={16} />} onClick={() => void requestPublic()}>
                        Gửi duyệt công khai
                      </Button>
                    )}
                    {!viewing && (
                      <Button type="button" variant="secondary" disabled={saving} onClick={cancelEditing}>Hủy</Button>
                    )}
                    <Button ref={preview.buttonRef} type="button" variant="secondary" disabled={!preview.deck.slides.length} onClick={preview.openPreview}>Xem thử slide</Button>
                    {viewing ? (
                      <Button key="lesson-edit" type="button" variant="primary" disabled={saving || !detail} iconLeft={<Icon name="edit" size={16} />} onClick={startEditing}>
                        Chỉnh sửa
                      </Button>
                    ) : (
                      <Button key="lesson-save" type="submit" form={`${tabIdBase}-form`} variant="primary" loading={saving} disabled={saving || suggesting || needsReview || Boolean(selectedId && !detail)} iconLeft={<Icon name="check" size={16} />}>
                        {saving ? "Đang lưu…" : detail ? "Lưu" : "Tạo giáo án"}
                      </Button>
                    )}
                  </FormActionBar>
              )}
      </section>
      <ConfirmDialog
        open={Boolean(activePendingArchive)}
        onOpenChange={(open) => {
          if (!open) setPendingArchive(null);
        }}
        title={activePendingArchive ? `Lưu trữ giáo án “${activePendingArchive.detail.current_version.content?.title ?? "đang chọn"}”?` : ""}
        description="Giáo án sẽ được gỡ khỏi danh sách giáo án."
        confirmLabel="Lưu trữ giáo án"
        tone="danger"
        onConfirm={() => { void confirmArchive(); }}
      />
      <ConfirmDialog
        open={confirmReset}
        onOpenChange={setConfirmReset}
        title="Bỏ bản nháp chưa lưu?"
        description="Nội dung đang soạn chưa được lưu và sẽ mất nếu bạn tạo giáo án mới."
        confirmLabel="Bỏ bản nháp"
        cancelLabel="Ở lại soạn tiếp"
        tone="danger"
        onConfirm={() => { setConfirmReset(false); startNewDraft(); }}
      />
      <ConfirmDialog
        open={confirmDiscard}
        onOpenChange={setConfirmDiscard}
        title="Bỏ thay đổi chưa lưu?"
        description="Các chỉnh sửa chưa lưu của giáo án này sẽ mất."
        confirmLabel="Bỏ thay đổi"
        cancelLabel="Ở lại chỉnh sửa"
        tone="danger"
        onConfirm={discardEdits}
      />
      {leave.dialog}
    </div>
  );
}
