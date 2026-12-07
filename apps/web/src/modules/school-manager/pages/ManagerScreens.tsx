import React, { useEffect, useRef, useState } from "react";
import { MgIcon } from "../components/MgIcon";
import { Alert, Button, FormField } from "../../../shared/ui";
import {
  BackendApiError,
  backendApi,
  backendMessage,
  configuredOrganizationId,
  createIdempotencyKey,
  hasFirebaseAuthBridge,
  type AccessGrant,
  type TeacherLessonDetail,
} from "../../../shared/api/backendApi";

type Toast = (text: string, kind?: "ok" | "info" | "warn" | "err") => void;

function lessonTitle(detail: TeacherLessonDetail): string | null {
  const title = detail.current_version.content?.title;
  return typeof title === "string" && title.trim() ? title.trim() : null;
}

function grantStateLabel(state: string): string {
  const labels: Record<string, string> = {
    PENDING_REVIEW: "Chờ duyệt",
    ACTIVE: "Đang hoạt động",
    REVOKED: "Đã thu hồi",
    EXPIRED: "Đã hết hạn",
  };
  return labels[state] ?? "Trạng thái chưa rõ";
}

function PageHeading({ eyebrow, title, description, actions }: {
  eyebrow: string;
  title: string;
  description: string;
  actions?: React.ReactNode;
}) {
  return (
    <div className="manager-page-heading">
      <div className="manager-page-heading-copy">
        <p className="manager-eyebrow"><span aria-hidden="true" />{eyebrow}</p>
        <div className="manager-page-heading-row">
          <div><h1>{title}</h1><p>{description}</p></div>
          {actions && <div className="manager-page-actions">{actions}</div>}
        </div>
      </div>
    </div>
  );
}

function StatusPanel({ kind = "info", title, children, action }: {
  kind?: "info" | "warning" | "error" | "loading" | "empty";
  title: string;
  children: React.ReactNode;
  action?: React.ReactNode;
}) {
  const icon = kind === "error" ? "alert" : kind === "warning" ? "shield" : kind === "loading" ? "refresh" : kind === "empty" ? "list" : "info";
  return (
    <section className={`manager-status-panel is-${kind}`} role={kind === "error" ? "alert" : "status"}>
      <span className="manager-status-icon" aria-hidden="true"><MgIcon name={icon} size={20} variant="standard" /></span>
      <div className="manager-status-copy"><h2>{title}</h2><div>{children}</div></div>
      {action && <div className="manager-status-action">{action}</div>}
    </section>
  );
}

type ReviewLoadState = "loading" | "ready" | "error";

function ManagerApiReviewPage({ showToast }: { showToast: Toast }) {
  const [grants, setGrants] = useState<AccessGrant[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [lesson, setLesson] = useState<TeacherLessonDetail | null>(null);
  const [lessonTitles, setLessonTitles] = useState<Record<string, string | null>>({});
  const [reviewConfirmed, setReviewConfirmed] = useState(false);
  const [reason, setReason] = useState("");
  const [loadState, setLoadState] = useState<ReviewLoadState>("loading");
  const [loadingMore, setLoadingMore] = useState(false);
  const [lessonLoading, setLessonLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [decisionError, setDecisionError] = useState<string | null>(null);
  const [lessonError, setLessonError] = useState<string | null>(null);
  const [pageError, setPageError] = useState<string | null>(null);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [reload, setReload] = useState(0);
  const decisionKeys = useRef(new Map<string, string>());
  const selected = grants.find((grant) => grant.access_grant_id === selectedId) ?? grants[0];
  const versionMatches = Boolean(selected && lesson && lesson.current_version.version_id === selected.version_id);
  const content = versionMatches ? lesson?.current_version.content ?? null : null;
  const canReview = Boolean(versionMatches && content);

  useEffect(() => {
    let active = true;
    setGrants([]);
    setSelectedId("");
    setLessonTitles({});
    setNextCursor(null);
    setError(null);
    const organizationId = configuredOrganizationId();
    if (!hasFirebaseAuthBridge()) {
      setError("Cần phiên Firebase đã xác thực để xác minh quyền Quản lý trường.");
      setLoadState("error");
      return () => { active = false; };
    }
    if (!organizationId) {
      setError("Chưa cấu hình tổ chức để xem yêu cầu duyệt công khai.");
      setLoadState("error");
      return () => { active = false; };
    }

    setLoadState("loading");
    backendApi.assignments(organizationId)
      .then((identity) => {
        if (!identity.assignments.some((assignment) => assignment.role === "school_admin" && assignment.active !== false)) {
          throw new BackendApiError("Tài khoản không có phân công Quản lý trường đang hoạt động trong trường này.", "ROLE_MISMATCH", 403);
        }
        return backendApi.accessGrants(organizationId, { state: "PENDING_REVIEW", audience_kind: "PUBLIC" });
      })
      .then((page) => {
        if (!active) return;
        const pending = page.items.filter((grant) => grant.audience_kind === "PUBLIC" && grant.state === "PENDING_REVIEW");
        setGrants(pending);
        setNextCursor(page.next_cursor);
        setSelectedId(pending[0]?.access_grant_id ?? "");
        setLoadState("ready");
      })
      .catch((cause: unknown) => {
        if (!active) return;
        setError(backendMessage(cause));
        setLoadState("error");
      });
    return () => { active = false; };
  }, [reload]);

  useEffect(() => {
    let active = true;
    setLesson(null);
    setLessonError(null);
    setDecisionError(null);
    setReviewConfirmed(false);
    setReason("");
    if (!selected || loadState !== "ready") {
      setLessonLoading(false);
      return () => { active = false; };
    }
    const organizationId = configuredOrganizationId();
    if (!organizationId) {
      setLessonError("Chưa cấu hình trường để tải nội dung giáo án.");
      setLessonLoading(false);
      return () => { active = false; };
    }
    setLessonLoading(true);
    backendApi.teacherLesson(organizationId, selected.lesson_id)
      .then((result) => {
        if (!active) return;
        setLesson(result);
        setLessonTitles((current) => ({ ...current, [result.lesson_id]: lessonTitle(result) }));
      })
      .catch((cause: unknown) => {
        if (!active) return;
        setLessonError(backendMessage(cause));
        setLessonTitles((current) => ({ ...current, [selected.lesson_id]: null }));
      })
      .finally(() => { if (active) setLessonLoading(false); });
    return () => { active = false; };
  }, [selected, loadState]);

  useEffect(() => {
    if (loadState !== "ready" || grants.length === 0) return;
    const organizationId = configuredOrganizationId();
    if (!organizationId) return;
    const missingLessonIds = Array.from(new Set(grants.map((grant) => grant.lesson_id)))
      .filter((lessonId) => lessonId !== selected?.lesson_id && !Object.prototype.hasOwnProperty.call(lessonTitles, lessonId));
    if (missingLessonIds.length === 0) return;

    let active = true;
    void Promise.all(missingLessonIds.map(async (lessonId) => {
      try {
        const detail = await backendApi.teacherLesson(organizationId, lessonId);
        return [lessonId, lessonTitle(detail)] as const;
      } catch {
        return [lessonId, null] as const;
      }
    })).then((results) => {
      if (!active) return;
      setLessonTitles((current) => {
        const next = { ...current };
        results.forEach(([lessonId, title]) => { next[lessonId] = title; });
        return next;
      });
    });
    return () => { active = false; };
  }, [grants, lessonTitles, loadState, selected?.lesson_id]);

  const loadMore = async () => {
    const cursor = nextCursor;
    const organizationId = configuredOrganizationId();
    if (!cursor || !organizationId || loadingMore) return;
    setLoadingMore(true);
    setPageError(null);
    try {
      const page = await backendApi.accessGrants(organizationId, { state: "PENDING_REVIEW", audience_kind: "PUBLIC", cursor });
      const pending = page.items.filter((grant) => grant.audience_kind === "PUBLIC" && grant.state === "PENDING_REVIEW");
      setGrants((current) => {
        const byId = new Map(current.map((grant) => [grant.access_grant_id, grant] as const));
        pending.forEach((grant) => byId.set(grant.access_grant_id, grant));
        return Array.from(byId.values());
      });
      setNextCursor(page.next_cursor);
    } catch (cause) {
      setPageError(backendMessage(cause));
    } finally {
      setLoadingMore(false);
    }
  };

  const queueTitle = (grant: AccessGrant, index: number) =>
    grant.lesson_title?.trim() || lessonTitles[grant.lesson_id] || `Giáo án chờ duyệt ${index + 1}`;
  const selectedIndex = selected ? grants.findIndex((grant) => grant.access_grant_id === selected.access_grant_id) : -1;
  const selectedTitle = selected?.lesson_title?.trim()
    || (selected && lesson?.lesson_id === selected.lesson_id ? lessonTitle(lesson) : null);

  const decide = async (decision: "APPROVE" | "REQUEST_CHANGES") => {
    if (!selected || !canReview || (decision === "APPROVE" && !reviewConfirmed)) return;
    const normalizedReason = reason.trim();
    if (decision === "REQUEST_CHANGES" && !normalizedReason) return;
    const organizationId = configuredOrganizationId();
    const signature = JSON.stringify([selected.access_grant_id, selected.revision, selected.version_id, decision, normalizedReason]);
    let idempotencyKey = decisionKeys.current.get(signature);
    if (!idempotencyKey) {
      idempotencyKey = createIdempotencyKey();
      decisionKeys.current.set(signature, idempotencyKey);
    }
    setBusy(true);
    setDecisionError(null);
    try {
      await backendApi.decideAccessGrant(organizationId, selected, decision, normalizedReason || undefined, idempotencyKey);
      decisionKeys.current.delete(signature);
      showToast(decision === "APPROVE" ? "Đã ghi nhận quyết định duyệt học liệu công khai." : "Đã gửi yêu cầu chỉnh sửa học liệu công khai.", "ok");
      setReload((value) => value + 1);
    } catch (cause) {
      setDecisionError(backendMessage(cause));
      showToast("Chưa xác nhận được quyết định. Hãy kiểm tra trạng thái trước khi gửi lại.", "err");
    } finally {
      setBusy(false);
    }
  };

  const pageHeading = (
    <PageHeading
      eyebrow="Quản lý trường"
      title="Duyệt học liệu công khai"
      description="Xem xét và phê duyệt yêu cầu công khai học liệu."
      actions={<button type="button" className="manager-button is-outline" disabled={loadState === "loading" || busy} onClick={() => setReload((value) => value + 1)}><MgIcon name="refresh" size={16} variant="navigation" /> Tải lại</button>}
    />
  );

  return (
    <div className="manager-page manager-review-page">
      {pageHeading}
      {error && <StatusPanel title="Không tải hoặc cập nhật được hàng đợi" kind="error">{error}</StatusPanel>}
      {loadState === "loading" && <StatusPanel title="Đang xác minh quyền và hàng đợi" kind="loading">Đang tải danh sách yêu cầu công khai đang chờ duyệt.</StatusPanel>}
      {pageError && <StatusPanel title="Không tải được trang tiếp theo" kind="error">{pageError}</StatusPanel>}

      {loadState === "ready" && grants.length > 0 && <p className="manager-review-summary">{grants.length} yêu cầu đang hiển thị</p>}

      {loadState === "ready" && grants.length === 0 && <StatusPanel kind="empty" title="Không có yêu cầu chờ duyệt">Yêu cầu mới sẽ xuất hiện tại đây.</StatusPanel>}
      {loadState === "ready" && grants.length > 0 && (
        <div className="manager-review-grid">
          <section className="manager-section-card manager-review-queue" aria-labelledby="manager-review-queue-title">
            <div className="manager-section-heading"><div><p className="manager-eyebrow"><span aria-hidden="true" />HÀNG ĐỢI</p><h2 id="manager-review-queue-title">Đang chờ quyết định</h2></div><span className="manager-count-tag">{grants.length}</span></div>
            <div className="manager-review-list">
              {grants.map((grant, index) => (
                <button
                  type="button"
                  key={grant.access_grant_id}
                  className={`manager-review-item${grant.access_grant_id === selected?.access_grant_id ? " is-active" : ""}`}
                  aria-pressed={grant.access_grant_id === selected?.access_grant_id}
                  disabled={busy}
                  onClick={() => { setSelectedId(grant.access_grant_id); setReviewConfirmed(false); setReason(""); }}
                >
                  <span className="manager-review-item-icon" aria-hidden="true"><MgIcon name="book" size={19} variant="navigation" /></span>
                  <span className="manager-review-item-copy"><strong>{queueTitle(grant, index)}</strong><span>Phiên bản {grant.version_no ?? "—"}</span></span>
                  <span className="manager-status-tag is-pending">Chờ duyệt</span>
                </button>
              ))}
            </div>
            {nextCursor && <button type="button" className="manager-button is-outline is-full" disabled={loadingMore || busy} onClick={() => void loadMore()}>{loadingMore ? "Đang tải…" : "Tải thêm yêu cầu"}</button>}
          </section>

          {selected && <section className="manager-section-card cozy-form-card manager-review-detail" aria-labelledby="manager-review-detail-title">
            <div className="manager-section-heading manager-review-detail-heading">
              <div><p className="manager-eyebrow"><span aria-hidden="true" />CHI TIẾT YÊU CẦU DUYỆT</p><h2 id="manager-review-detail-title">{selectedTitle ?? queueTitle(selected, Math.max(0, selectedIndex))}</h2></div>
              <span className="manager-status-tag is-pending">Công khai · {grantStateLabel(selected.state)}</span>
            </div>
            <div className="manager-review-meta">
              <div><span>Phiên bản được yêu cầu</span><strong>{selected.version_no ?? "—"}</strong></div>
              <div><span>Phiên bản hiện tại</span><strong>{lesson ? lesson.current_version.version_no : lessonLoading ? "Đang tải…" : "Chưa tải được"}</strong></div>
            </div>
            <div className="manager-privacy-note"><MgIcon name="lock" size={17} variant="navigation" /> Chỉ hiển thị nội dung giáo án; không tải ảnh, video hay câu chuyện của trẻ.</div>
            {lessonLoading && <StatusPanel kind="loading" title="Đang tải chi tiết giáo án">Đang so sánh phiên bản hiện tại với phiên bản được yêu cầu.</StatusPanel>}
            {lessonError && <StatusPanel kind="error" title="Không tải được nội dung">{lessonError}</StatusPanel>}
            {!lessonLoading && lesson && lesson.current_version.version_id !== selected.version_id && <StatusPanel kind="warning" title="Yêu cầu duyệt dùng phiên bản cũ">Hiện chỉ xem được phiên bản mới nhất (phiên bản {lesson.current_version.version_no}); yêu cầu này gắn với phiên bản {selected.version_no ?? "không xác định"}. Không thể mở hoặc quyết định dựa trên phiên bản cũ.</StatusPanel>}
            {!lessonLoading && versionMatches && !content && <StatusPanel kind="warning" title="Chưa có nội dung giáo án">Không có nội dung để rà; thao tác quyết định vẫn bị khóa.</StatusPanel>}
            {content && <div className="manager-lesson-content">
              <div className="manager-content-block"><span>Chủ đề</span><p>{content.topic}</p></div>
              <div className="manager-content-block"><span>Mục tiêu</span><ul>{content.objectives.map((objective, index) => <li key={`${index}-${objective}`}>{objective}</li>)}</ul></div>
              <div className="manager-content-block"><span>{content.drawing_subject}</span><h4>Các bước vẽ</h4><p className="manager-preserve-lines">{content.drawing_steps_text}</p><h4>Ghi chú kiến thức</h4><p className="manager-preserve-lines">{content.subject_learning_notes}</p></div>
              {content.activities.map((activity, index) => <article className="manager-activity-block" key={`${index}-${activity.title}`}><h3>Hoạt động {index + 1}: {activity.title}</h3><p><strong>Mục tiêu:</strong> {activity.objective}</p><p className="manager-preserve-lines"><strong>Hướng dẫn:</strong> {activity.instructions_text}</p>{activity.materials_text && <p><strong>Chuẩn bị:</strong> {activity.materials_text}</p>}{activity.safety_notes && <p className="manager-preserve-lines"><strong>An toàn:</strong> {activity.safety_notes}</p>}</article>)}
            </div>}

            <form className="manager-review-decision cozy-form-stack" onSubmit={(event) => event.preventDefault()}>
              <div className="cozy-form-field">
                <label className={`manager-confirm-row${!canReview ? " is-disabled" : ""}`}>
                  <input type="checkbox" checked={reviewConfirmed} disabled={!canReview || busy} onChange={(event) => setReviewConfirmed(event.target.checked)} />
                  <span>Tôi đã rà đúng nội dung giáo án của phiên bản được yêu cầu.</span>
                </label>
                {canReview && !reviewConfirmed && (
                  <p className="cozy-form-hint" style={{ marginTop: 0 }}>
                    Đánh dấu xác nhận để bật nút Duyệt công khai.
                  </p>
                )}
              </div>
              <FormField
                label={<>Lý do yêu cầu chỉnh sửa <span>(bắt buộc khi trả về)</span></>}
                htmlFor="manager-change-reason"
                help={canReview && !reason.trim() ? "Nhập lý do để bật nút Yêu cầu chỉnh sửa." : undefined}
              >
                <textarea id="manager-change-reason" className="cozy-textarea" rows={2} maxLength={1000} disabled={!canReview || busy} value={reason} onChange={(event) => setReason(event.target.value)} placeholder="Nêu rõ phần cần chỉnh sửa" />
              </FormField>
              {decisionError && <Alert role="alert" tone="danger">{decisionError}</Alert>}
              <div className="cozy-form-actions manager-decision-actions" style={{ marginTop: 0 }}>
                <Button type="button" variant="secondary" loading={busy} disabled={busy || !canReview || !reason.trim()} iconLeft={<MgIcon name="pencil" size={17} variant="navigation" />} onClick={() => void decide("REQUEST_CHANGES")}>
                  Yêu cầu chỉnh sửa
                </Button>
                <Button type="button" variant="primary" loading={busy} disabled={busy || !canReview || !reviewConfirmed} iconLeft={<MgIcon name="check" size={17} variant="navigation" />} onClick={() => void decide("APPROVE")}>
                  Duyệt công khai
                </Button>
              </div>
              <p className="manager-counter-boundary">Danh sách này chỉ gồm yêu cầu đang chờ duyệt.</p>
            </form>
          </section>}
        </div>
      )}
    </div>
  );
}

export function M01PublicationReviewPage({ showToast }: { showToast: Toast }) {
  return <ManagerApiReviewPage showToast={showToast} />;
}
