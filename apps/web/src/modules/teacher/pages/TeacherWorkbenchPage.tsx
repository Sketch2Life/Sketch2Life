import { TeacherEmptyState as EmptyState } from "../components/TeacherEmptyState";
import { useEffect, useState } from "react";
import { ArrowRight, BookOpen, CalendarDays, RefreshCw, School, Users } from "lucide-react";
import { Link } from "react-router-dom";
import { KoiHero } from "../../../shared/koi/KoiHero";
import { TeacherQuotaCard } from "../components/TeacherQuotaCard";
import { Alert, DataTable, StatCard, StatusBadge } from "../../../shared/ui";
import { TeacherPanelHeading } from "../components/TeacherDirectory";
import { teacherStatusMeta } from "../services/teacherStatus";
import {
  BackendApiError,
  backendApi,
  backendMessage,
  configuredOrganizationId,
  hasFirebaseAuthBridge,
  type Be1Class,
  type LessonSummary,
} from "../../../shared/api/backendApi";

type WorkbenchSnapshot = { classes: Be1Class[]; lessons: LessonSummary[] };

export function TeacherWorkbenchPage() {
  const [snapshot, setSnapshot] = useState<WorkbenchSnapshot | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [reload, setReload] = useState(0);
  const [hour] = useState(() => new Date().getHours());
  useEffect(() => {
    let active = true;
    if (!hasFirebaseAuthBridge()) {
      setError("Chưa có phiên đăng nhập để tải dữ liệu giáo viên.");
      setLoading(false);
      return () => { active = false; };
    }
    const organizationId = configuredOrganizationId();
    if (!organizationId) {
      setError("Chưa cấu hình tổ chức cho không gian làm việc.");
      setLoading(false);
      return () => { active = false; };
    }

    setLoading(true);
    setError(null);
    backendApi.assignments(organizationId)
      .then(async (identity) => {
        const teacherAssignments = identity.assignments.filter(
          (assignment) => assignment.role === "teacher" && assignment.active !== false,
        );
        if (teacherAssignments.length === 0) {
          throw new BackendApiError("Tài khoản chưa được phân công vai trò giáo viên trong tổ chức này.", "ROLE_MISMATCH", 403);
        }
        const assignedClassIds = new Set(teacherAssignments.flatMap((assignment) => assignment.class_id ? [assignment.class_id] : []));
        const [classPage, lessonPage] = await Promise.all([
          backendApi.classes(organizationId, "all"),
          backendApi.lessons(organizationId),
        ]);
        if (!active) return;
        setSnapshot({
          classes: classPage.items.filter((item) => assignedClassIds.has(item.class_id)),
          lessons: lessonPage.items,
        });
      })
      .catch((cause: unknown) => { if (active) setError(backendMessage(cause)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [reload]);

  const greeting = hour < 12 ? "Chào buổi sáng" : hour < 18 ? "Chào buổi chiều" : "Chào buổi tối";
  const activeClasses = snapshot?.classes.filter((item) => item.state === "active").length;

  return (
    <div className="s2l-page teacher-workspace">
      <section className="teacher-overview-hero">
        <div className="teacher-overview-copy">
          <span className="teacher-overview-eyebrow">Giáo viên · Không gian làm việc</span>
          <h1 className="s2l-sr-only">Tổng quan</h1>
          <p className="teacher-overview-greeting">{greeting}</p>
          <p className="teacher-overview-summary">{snapshot && !loading ? `Bạn có ${activeClasses} lớp đang hoạt động và ${snapshot.lessons.length} giáo án.` : "Lớp được phân công và giáo án trong tổ chức."}</p>
          <section className="teacher-dashboard-metrics" aria-label="Tóm tắt công việc">
            <StatCard label="Giáo án đã tải" value={snapshot?.lessons.length ?? "—"} loading={loading} icon={<BookOpen size={19} />} />
            <StatCard label="Lớp được phân công" value={snapshot?.classes.length ?? "—"} loading={loading} icon={<Users size={19} />} accent="sky" />
            <StatCard label="Lớp đang hoạt động" value={activeClasses ?? "—"} loading={loading} icon={<School size={19} />} accent="mint" />
          </section>
          <div className="teacher-page-actions">
            <Link className="s2l-button is-primary" to="/teacher/t04-session-sketch-deck">Mở buổi dạy <ArrowRight size={16} aria-hidden="true" /></Link>
            <button type="button" className="s2l-button" onClick={() => setReload((value) => value + 1)} disabled={loading}><RefreshCw size={16} aria-hidden="true" />Tải lại</button>
          </div>
        </div>
        <div className="teacher-overview-pond" aria-hidden="true"><KoiHero /></div>
      </section>

      {error && <Alert tone="danger">{error}</Alert>}
      {loading && <Alert>Đang tải dữ liệu lớp và giáo án…</Alert>}

      <div className="teacher-dashboard-panels">
        <div className="teacher-panel-stack">
          <section className="teacher-directory" aria-labelledby="teacher-overview-lessons">
            <TeacherPanelHeading id="teacher-overview-lessons" title="Giáo án">
              <Link className="teacher-row-action" to="/teacher/t02-lesson-authoring">Mở giáo án <ArrowRight size={15} aria-hidden="true" /></Link>
            </TeacherPanelHeading>
            <DataTable className="teacher-table" caption="Giáo án trong tổ chức" density="dense" rows={snapshot?.lessons.slice(0, 4) ?? []} loading={loading} getRowKey={(item) => item.lesson_id}
              columns={[
                { key: "lesson", header: "Giáo án", render: (item) => <strong className="teacher-row-title">{item.title}</strong> },
                { key: "version", header: "Phiên bản", render: (item) => item.current_version_no },
                { key: "review", header: "Trạng thái", render: (item) => {
                  const status = teacherStatusMeta(item.review_state);
                  return <StatusBadge tone={status.tone}>{status.label}</StatusBadge>;
                } },
              ]}
              emptyState={snapshot ? <EmptyState title="Chưa có giáo án trong phạm vi tài khoản." /> : <EmptyState title={error ? "Giáo án chưa thể hiển thị khi dữ liệu chưa tải được." : "Đang chờ xác minh tài khoản."} />}
            />
          </section>

          <section className="teacher-directory" aria-labelledby="teacher-overview-classes">
            <TeacherPanelHeading id="teacher-overview-classes" title="Lớp được phân công">
              <Link className="teacher-row-action" to="/teacher/t05-classes-and-children">Mở danh sách lớp <ArrowRight size={15} aria-hidden="true" /></Link>
            </TeacherPanelHeading>
            <DataTable className="teacher-table" caption="Danh sách lớp bạn đang phụ trách" density="dense" rows={snapshot?.classes.slice(0, 4) ?? []} loading={loading} getRowKey={(item) => item.class_id}
              columns={[
                { key: "class", header: "Lớp", render: (item) => <Link className="teacher-row-action" to={"/teacher/t05-classes-and-children/" + encodeURIComponent(item.class_id)}>{item.display_name}</Link> },
                { key: "state", header: "Trạng thái", render: (item) => <StatusBadge tone={teacherStatusMeta(item.state).tone}>{item.state === "suspended" ? "Tạm ngưng · chỉ đọc" : item.state === "active" ? "Đang hoạt động" : item.state}</StatusBadge> },
              ]}
              emptyState={snapshot ? <EmptyState title="Hiện chưa có lớp được phân công." /> : <EmptyState title={error ? "Lớp chưa thể hiển thị khi dữ liệu chưa tải được." : "Đang chờ xác minh tài khoản."} />}
            />
          </section>
        </div>

        <div className="teacher-panel-stack">
          <section className="teacher-panel" aria-labelledby="teacher-overview-session">
            <TeacherPanelHeading id="teacher-overview-session" title="Buổi dạy"><CalendarDays size={19} aria-hidden="true" /></TeacherPanelHeading>
            <p className="teacher-panel-copy">Lên lịch và theo dõi buổi dạy theo lớp</p>
            <ol className="teacher-steps" aria-label="Trình tự một buổi dạy">
              <li>Chọn lớp và tạo buổi dạy</li>
              <li>Đính kèm tài liệu, xác nhận kế hoạch</li>
              <li>Trình chiếu cho lớp</li>
            </ol>
          </section>
          <TeacherQuotaCard reloadKey={reload} />
        </div>
      </div>
    </div>
  );
}
