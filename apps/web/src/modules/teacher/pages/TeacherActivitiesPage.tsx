import { TeacherEmptyState as EmptyState } from "../components/TeacherEmptyState";
import { useEffect, useRef, useState } from "react";
import { ChevronRight, RefreshCw } from "lucide-react";
import { PageHeading } from "../../../shared/components/FeatureAvailability";
import { configuredOrganizationId } from "../../../shared/api/backendApi";
import { BackendApiError } from "../../../shared/api/backendApi";
import { teacherWorkspaceApi, type TeacherActivity } from "../../../shared/api/teacherWorkspaceApi";
import { Alert, Button, DataTable, StatusBadge } from "../../../shared/ui";

import { AccessibleDialog } from "../../../shared/components/ui";
import { TeacherFilter, TeacherPanelHeading, TeacherSearch } from "../components/TeacherDirectory";
import { TeacherBackLink } from "../components/TeacherBackLink";
import { matchesTeacherSearch } from "../services/teacherDirectorySearch";

function safeWorkspaceError(cause: unknown): string {
  if (cause instanceof BackendApiError) {
    if (cause.status === 404 || cause.status === 403) return "Không tìm thấy dữ liệu hoặc bạn không có quyền truy cập.";
    if (cause.status === 400) return "Yêu cầu chưa hợp lệ. Hãy kiểm tra bộ lọc rồi thử lại.";
    if (cause.status === 503 || cause.status === 0) return "Dịch vụ tạm thời chưa sẵn sàng. Hãy thử lại sau.";
  }
  return "Chưa thể tải hoạt động. Hãy thử lại sau.";
}
const activityKindLabel = { outdoor: "Ngoài trời", indoor: "Trong lớp", mixed: "Kết hợp" } as const;

export function TeacherActivitiesPage() {
  const [query, setQuery] = useState("");
  const [kind, setKind] = useState("");
  const [selected, setSelected] = useState<TeacherActivity | null>(null);
  const activeButton = useRef<HTMLButtonElement | null>(null);
  const [items, setItems] = useState<TeacherActivity[]>([]);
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
    teacherWorkspaceApi.activities(organizationId, { limit: 25, cursor: cursor ?? undefined })
      .then((page) => {
        if (!active) return;
        setItems((current) => cursor ? [...current, ...page.items] : page.items);
        setNextCursor(page.next_cursor);
      })
      .catch((cause: unknown) => { if (active) setError(safeWorkspaceError(cause)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [cursor, reload]);

  const result = items.filter((item) => (!kind || item.activity_kind === kind) &&
    matchesTeacherSearch(query, item.title, item.lesson_title, item.lesson_topic));

  return (
    <div className="s2l-page teacher-workspace">
      <PageHeading eyebrow="Giáo viên · Học liệu" title="Hoạt động" description="Hoạt động trong các giáo án đã duyệt." action={<div className="teacher-page-actions"><TeacherBackLink to="/teacher/t02-lesson-authoring" label="Giáo án" /><Button type="button" disabled={loading} onClick={() => { setCursor(null); setItems([]); setReload((value) => value + 1); }}><RefreshCw size={16} aria-hidden="true" />Tải lại</Button></div>} />
      {loading && <Alert>Đang tải hoạt động…</Alert>}
      {error && <Alert tone="danger">{error}</Alert>}
      {!error && <section className="teacher-directory" aria-label="Danh sách hoạt động">
        <TeacherPanelHeading title="Danh sách hoạt động" />
        <div className="teacher-toolbar">
          <TeacherSearch label="Tìm hoạt động" value={query} onChange={setQuery} />
          <TeacherFilter label="Loại hoạt động" value={kind} onChange={setKind}>
            <option value="">Tất cả loại hoạt động</option>
            {Object.entries(activityKindLabel).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </TeacherFilter>
        </div>
        <DataTable className="teacher-table teacher-clickable-rows" caption="Danh sách hoạt động" density="dense" rows={result} getRowKey={(item) => item.version_id + ":" + item.lesson_activity_id} loading={loading && items.length === 0}
          columns={[
            { key: "title", header: "Hoạt động", render: (item) => <strong className="teacher-row-title">{item.title}</strong> },
            { key: "lesson", header: "Giáo án", render: (item) => <span className="teacher-row-title">{item.lesson_title}<small>{item.lesson_topic ? `${item.lesson_topic} · ` : ""}Phiên bản {item.version_no}</small></span> },
            { key: "kind", header: "Loại", render: (item) => <StatusBadge tone="neutral">{activityKindLabel[item.activity_kind]}</StatusBadge> },
            { key: "open", header: <span className="sr-only">Thao tác</span>, className: "teacher-row-chevron-cell", render: (item) => <button type="button" className="teacher-row-action teacher-row-chevron" aria-label={`Xem chi tiết ${item.title}`} onClick={(event) => { activeButton.current = event.currentTarget; setSelected(item); }}><ChevronRight size={18} aria-hidden="true" /></button> },
          ]}
          emptyState={<EmptyState title={items.length ? "Không có hoạt động phù hợp." : "Chưa có hoạt động được duyệt trong phạm vi này."} />}
        />
        {nextCursor && <div className="teacher-directory-footer"><Button type="button" disabled={loading} onClick={() => setCursor(nextCursor)}>Tải thêm</Button></div>}
      </section>}
      {selected && <AccessibleDialog open onOpenChange={(open) => { if (!open) setSelected(null); }} title={selected.title} showTitle
        className="teacher-activity-dialog" onCloseAutoFocus={(event) => { event.preventDefault(); activeButton.current?.focus(); }}>
        <p className="teacher-panel-copy">{selected.lesson_title}{selected.lesson_topic ? ` · ${selected.lesson_topic}` : ""} · Phiên bản {selected.version_no}</p>
        <StatusBadge tone="neutral">{activityKindLabel[selected.activity_kind]}</StatusBadge>
        <dl className="teacher-activity-fields">
          {([
            ["Mục tiêu", selected.objective], ["Vật liệu", selected.materials_text], ["Chuẩn bị", selected.preparation_text],
            ["Cách làm", selected.instructions_text], ["Quan sát", selected.observation_notes], ["An toàn", selected.safety_notes],
          ] as const).map(([label, value]) => value && <div key={label}><dt>{label}:</dt><dd>{value}</dd></div>)}
        </dl>
      </AccessibleDialog>}
    </div>
  );
}
