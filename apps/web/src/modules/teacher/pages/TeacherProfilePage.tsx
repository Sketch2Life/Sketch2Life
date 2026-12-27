import { Alert, Button } from "../../../shared/ui";
import { useEffect, useState } from "react";
import { GraduationCap, RefreshCw } from "lucide-react";
import { PageHeading } from "../../../shared/components/FeatureAvailability";
import { BackendApiError } from "../../../shared/api/backendApi";
import { teacherWorkspaceApi, type TeacherAccountProfile } from "../../../shared/api/teacherWorkspaceApi";

import { TeacherNameForm } from "../components/TeacherNameForm";
import { TeacherBackLink } from "../components/TeacherBackLink";
import { maskEmail } from "../../../shared/ui/maskEmail";

function safeProfileError(cause: unknown): string {
  if (cause instanceof BackendApiError) {
    if (cause.status === 404 || cause.status === 403) return "Không tìm thấy dữ liệu hoặc bạn không có quyền truy cập.";
    if (cause.status === 503 || cause.status === 0) return "Hồ sơ hiện chưa thể tải. Hãy thử lại sau.";
  }
  return "Hồ sơ hiện chưa thể tải. Hãy thử lại sau.";
}

export function TeacherProfilePage() {
  const [profile, setProfile] = useState<TeacherAccountProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);
  const [reload, setReload] = useState(0);
  useEffect(() => {
    let active = true;
    let updated = false;
    const changed = (event: Event) => { updated = true; setProfile((event as CustomEvent<TeacherAccountProfile>).detail); };
    window.addEventListener("teacher-profile-updated", changed);
    setLoading(true);
    setError(null);
    teacherWorkspaceApi.profile()
      .then((value) => { if (active && !updated) setProfile(value); })
      .catch((cause: unknown) => { if (active && !updated) setError(safeProfileError(cause)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; window.removeEventListener("teacher-profile-updated", changed); };
  }, [reload]);

  return (
    <div className="s2l-page teacher-workspace">
      <PageHeading eyebrow="Tài khoản" title="Hồ sơ cá nhân" description="Thông tin tài khoản của bạn." action={<div className="teacher-page-actions"><TeacherBackLink to="/teacher/t01-lesson-workspace" label="Tổng quan" /><Button type="button" disabled={loading} onClick={() => setReload((value) => value + 1)}><RefreshCw size={16} aria-hidden="true" />Tải lại</Button></div>} />
      {loading && <Alert>Đang tải hồ sơ…</Alert>}
      {error && <Alert tone="danger">{error}</Alert>}
      {profile && !error && <div className="teacher-profile-workspace">
        <section className="teacher-panel" aria-label="Thông tin tài khoản">
          <div className="tp-profile-head">
            <span className="tp-profile-avatar" aria-hidden="true">{(profile.display_name ?? profile.email ?? "?").trim().slice(0, 1).toUpperCase()}</span>
            <div className="tp-profile-name">
              <h2 className="tp-profile-heading"><GraduationCap size={18} aria-hidden="true" /> <span>{profile.display_name ?? "Chưa có tên hiển thị"}</span></h2>
            </div>
          </div>
          <dl className="teacher-properties">
            <div><dt>Thư điện tử</dt><dd>{profile.email ? maskEmail(profile.email) : "Chưa có thông tin"}</dd></div>
            <div><dt>Vai trò</dt><dd>Giáo viên</dd></div>
          </dl>
        </section>
        <section className="teacher-panel" aria-label="Tên hiển thị">
          <h2>Tên hiển thị</h2>
          {editing ? <TeacherNameForm initialName={profile.display_name ?? ""} onCancel={() => setEditing(false)} onSaved={(value) => { setProfile(value); setEditing(false); }} /> :
            <div><Button type="button" variant="secondary" onClick={() => setEditing(true)}>{profile.display_name?.trim() ? "Đổi tên" : "Đặt tên"}</Button></div>}
        </section>
      </div>}
    </div>
  );
}
