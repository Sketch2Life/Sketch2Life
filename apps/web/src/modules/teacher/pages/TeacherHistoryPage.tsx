import { TeacherEmptyState as EmptyState } from "../components/TeacherEmptyState";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ChevronRight, RefreshCw } from "lucide-react";
import { PageHeading } from "../../../shared/components/FeatureAvailability";
import { BackendApiError, configuredOrganizationId } from "../../../shared/api/backendApi";
import type { OccurrenceState } from "../../../shared/api/teacherOccurrenceApi";
import { teacherWorkspaceApi } from "../../../shared/api/teacherWorkspaceApi";
import { Alert, Button, DataTable, formatDateDdMmYyyy, StatusBadge } from "../../../shared/ui";
import { teacherStatusMeta } from "../services/teacherStatus";

import { TeacherFilter, TeacherPanelHeading, TeacherSearch } from "../components/TeacherDirectory";
import { TeacherBackLink } from "../components/TeacherBackLink";
import { matchesTeacherSearch } from "../services/teacherDirectorySearch";

const states: Array<{ value: OccurrenceState | ""; label: string }> = [
  { value: "", label: "Tất cả trạng thái" }, { value: "DRAFT", label: "Bản nháp" },
  { value: "DOCUMENT_REVIEW", label: "Rà soát tài liệu" }, { value: "PLAN_REVIEW", label: "Rà soát kế hoạch" },
  { value: "APPROVED", label: "Đã duyệt" }, { value: "SAMPLE_AVAILABLE", label: "Có thể tạo video mẫu" },
  { value: "SAMPLE_USED", label: "Đã dùng video mẫu" }, { value: "ARCHIVED", label: "Đã lưu trữ" },
];
const stateLabel: Record<OccurrenceState, string> = Object.fromEntries(states.filter((item) => item.value).map((item) => [item.value, item.label])) as Record<OccurrenceState, string>;

function safeHistoryError(cause: unknown): string {
  if (cause instanceof BackendApiError) {
    if (cause.status === 404 || cause.status === 403) return "Không tìm thấy dữ liệu hoặc bạn không có quyền truy cập.";
    if (cause.status === 400) return "Bộ lọc hoặc trang lịch sử không hợp lệ.";
    if (cause.status === 503 || cause.status === 0) return "Dịch vụ tạm thời chưa sẵn sàng. Hãy thử lại sau.";
  }
  return "Chưa thể tải lịch sử. Hãy thử lại sau.";
}

export function TeacherHistoryPage() {
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<OccurrenceState | "">("");
  const [items, setItems] = useState<Awaited<ReturnType<typeof teacherWorkspaceApi.history>>["items"]>([]);
  const [cursor, setCursor] = useState<string | null>(null);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let active = true;
    const organizationId = configuredOrganizationId();
    setLoading(true);
    setError(null);
    if (!organizationId) {
      setError("Chưa cấu hình tổ chức cho tài khoản giáo viên.");
      setLoading(false);
      return () => { active = false; };
    }
    teacherWorkspaceApi.history(organizationId, { state: filter || undefined, limit: 25, cursor: cursor ?? undefined })
      .then((page) => {
        if (!active) return;
        setItems((current) => cursor ? [...current, ...page.items] : page.items);
        setNextCursor(page.next_cursor);
      })
      .catch((cause: unknown) => { if (active) setError(safeHistoryError(cause)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [filter, cursor, reload]);

  const reset = (value: OccurrenceState | "") => { setFilter(value); setCursor(null); setItems([]); setReload((n) => n + 1); };

  return (
    <div className="s2l-page teacher-workspace">
      <PageHeading eyebrow="Lên lớp" title="Lịch sử buổi dạy" description="Các buổi dạy trong những lớp bạn hiện được phân công." action={<div className="teacher-page-actions"><TeacherBackLink to="/teacher/t04-session-sketch-deck" label="Buổi dạy" /><Button type="button" disabled={loading} onClick={() => { setCursor(null); setItems([]); setReload((value) => value + 1); }}><RefreshCw size={16} aria-hidden="true" />Tải lại</Button></div>} />
      <section className="teacher-directory" aria-label="Danh sách buổi dạy">
        <TeacherPanelHeading title="Danh sách buổi dạy" />
        <div className="teacher-toolbar">
          <TeacherSearch label="Tìm buổi dạy" value={query} onChange={setQuery} />
          <TeacherFilter label="Trạng thái" value={filter} disabled={loading} onChange={(value) => reset(value as OccurrenceState | "")}>
            {states.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
          </TeacherFilter>
        </div>
        {loading && <div className="teacher-directory-status"><Alert>Đang tải lịch sử…</Alert></div>}
        {error && <div className="teacher-directory-status"><Alert tone="danger">{error}</Alert></div>}
        {!error && <DataTable className="teacher-table teacher-clickable-rows" caption="Lịch sử buổi dạy" density="dense"
          rows={items.filter((item) => matchesTeacherSearch(query, item.title, formatDateDdMmYyyy(item.scheduled_date ?? item.created_at)))}
          getRowKey={(item) => item.occurrence_id} loading={loading && items.length === 0}
          columns={[
            { key: "title", header: "Buổi dạy", render: (item) => <strong className="teacher-row-title">{item.title}</strong> },
            { key: "date", header: "Ngày", render: (item) => formatDateDdMmYyyy(item.scheduled_date ?? item.created_at) },
            { key: "state", header: "Trạng thái", render: (item) => {
              const state = teacherStatusMeta(item.state, "session");
              return <StatusBadge tone={state.tone}>{stateLabel[item.state] ?? state.label}</StatusBadge>;
            } },
            { key: "open", header: <span className="sr-only">Thao tác</span>, className: "teacher-row-chevron-cell", render: (item) => <Link className="teacher-row-action teacher-row-chevron" aria-label={`Mở trình bày ${item.title}`} to={`/teacher/t02-presentation?occurrence=${encodeURIComponent(item.occurrence_id)}`}><ChevronRight size={18} aria-hidden="true" /></Link> },
          ]}
          emptyState={<EmptyState title={items.length ? "Không có buổi dạy phù hợp." : "Chưa có buổi dạy trong phạm vi này."} />}
        />}
        {!error && nextCursor && <div className="teacher-directory-footer"><Button type="button" disabled={loading} onClick={() => setCursor(nextCursor)}>Tải thêm</Button></div>}
      </section>
    </div>
  );
}
