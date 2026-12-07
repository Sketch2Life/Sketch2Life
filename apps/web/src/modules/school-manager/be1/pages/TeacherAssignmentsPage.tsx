import { useEffect, useState } from "react";
import { PageHeading } from "../../../../shared/components/FeatureAvailability";
import { classService, classStateLabel, type Be1Class } from "../services/classService";
import { TeacherAssignmentCard } from "./TeacherAssignmentCard";
import { Link } from "react-router-dom";
import { StoryRunForceClosePanel } from "./StoryRunForceClosePanel";
import { Alert, Button, EmptyState, FormField, Select, StatusBadge, type StatusTone } from "../../../../shared/ui";
import { ArrowRight, ChevronDown, GraduationCap, ShieldAlert, School } from "lucide-react";
import "../styles/teacher-assignments.css";

function classStateTone(state: Be1Class["state"]): StatusTone {
  if (state === "active") return "success";
  if (state === "suspended") return "warn";
  if (state === "archived") return "neutral";
  return "info";
}

export function TeacherAssignmentsPage() {
  const [classes, setClasses] = useState<Be1Class[]>([]);
  const [selected, setSelected] = useState("");
  const [state, setState] = useState<"loading" | "loaded" | "error">("loading");
  const [reload, setReload] = useState(0);
  useEffect(() => {
    let active = true;
    classService.listClasses("all").then((items) => {
      if (!active) return;
      setClasses(items);
      setSelected((previous) => items.some((item) => item.class_id === previous) ? previous : items[0]?.class_id ?? "");
      setState("loaded");
    }).catch(() => { if (active) setState("error"); });
    return () => { active = false; };
  }, [reload]);
  const selectedClass = classes.find((item) => item.class_id === selected);
  const assignedCount = classes.filter((item) => item.has_active_teacher === true).length;
  const unassignedCount = classes.filter((item) => item.has_active_teacher === false).length;
  return <div className="s2l-page manager-business-page manager-assignment-workspace">
    <div className="assignment-page-header">
      <PageHeading eyebrow="Quản lý trường" title="Phân công giáo viên" description="Chọn lớp và giáo viên phụ trách. Mỗi lớp có một người phụ trách hiện tại." />
      <Link className="assignment-directory-link" to="/school/teacher-directory"><GraduationCap size={18} strokeWidth={1.6} aria-hidden="true" /> Quản lý giáo viên <ArrowRight size={16} aria-hidden="true" /></Link>
    </div>
    {state === "loaded" && <section className="assignment-summary" aria-label="Thống kê phân công">
      <div><span>Tổng số lớp</span><strong>{classes.length}</strong></div>
      <div><span>Có giáo viên phụ trách</span><strong>{assignedCount}</strong></div>
      <div className={unassignedCount ? "assignment-summary-needs-attention" : undefined}><span>Chưa có giáo viên phụ trách</span><strong>{unassignedCount}</strong></div>
    </section>}
    <div className="assignment-work-grid">
    <section className="assignment-class-panel" aria-label="Chọn lớp phân công">
      <div className="assignment-panel-heading"><h2>Lớp học</h2><span>{state === "loaded" ? `${classes.length} lớp` : "Đang tải"}</span></div>
      {state === "loading" && <Alert role="status">Đang tải danh sách lớp…</Alert>}
      {state === "error" && (
        <Alert role="alert" tone="danger">
          <span>Không tải được danh sách lớp.</span>
          <div className="cozy-form-actions" style={{ justifyContent: "flex-start", marginTop: 8 }}>
            <Button type="button" variant="secondary" size="sm" onClick={() => { setState("loading"); setReload((n) => n + 1); }}>Tải lại</Button>
          </div>
        </Alert>
      )}
      {state === "loaded" && classes.length === 0 && <EmptyState illustration={<School size={24} strokeWidth={1.6} />} title="Chưa có lớp nào trong trường." />}
      {state === "loaded" && classes.length > 0 && (
        <div className="assignment-class-content">
          <FormField className="assignment-class-select" label="Chọn lớp" htmlFor="assignment-class">
            <Select id="assignment-class" value={selected} onChange={(event) => setSelected(event.target.value)}>{classes.map((item) => <option key={item.class_id} value={item.class_id}>{item.display_name}</option>)}</Select>
          </FormField>
          <ul className="assignment-class-list" aria-label="Danh sách lớp và trạng thái phân công">{classes.map((item) => <li key={item.class_id}>
            <button type="button" className={`assignment-class-choice${item.class_id === selected ? " is-selected" : ""}`} aria-pressed={item.class_id === selected} onClick={() => setSelected(item.class_id)}>
            <span className="assignment-class-name">{item.display_name}<ArrowRight size={16} aria-hidden="true" /></span>
            <span className="assignment-class-state">{classStateLabel(item.state)}</span>
            <StatusBadge tone={item.has_active_teacher === true ? "success" : item.has_active_teacher === false ? "warn" : "neutral"}>
                {item.has_active_teacher === undefined ? "Chưa rõ giáo viên phụ trách" : item.has_active_teacher ? "Đã có giáo viên phụ trách" : "Chưa có giáo viên phụ trách"}
            </StatusBadge>
            </button>
          </li>)}</ul>
        </div>
      )}
    </section>
    <div className="assignment-editor">
      {state === "loaded" && selectedClass ? <>
        <div className="assignment-selected-heading"><span>Lớp đang chọn</span><h2>{selectedClass.display_name}</h2><StatusBadge tone={classStateTone(selectedClass.state)}>{classStateLabel(selectedClass.state)}</StatusBadge></div>
        <TeacherAssignmentCard key={selectedClass.class_id} selectedClass={selectedClass} onAssigned={() => setReload((n) => n + 1)} />
      </> : <div className="assignment-editor-placeholder"><GraduationCap size={32} strokeWidth={1.5} aria-hidden="true" /><p>{state === "loading" ? "Đang tải thông tin phân công…" : "Chọn lớp để quản lý giáo viên phụ trách."}</p></div>}
    </div>
    </div>
    <details className="assignment-emergency">
      <summary><span className="assignment-emergency-icon"><ShieldAlert size={20} strokeWidth={1.6} aria-hidden="true" /></span><span><strong>Xử lý phân công bị chặn</strong><span>Kiểm tra và đóng lượt video đang chạy khi cần đổi giáo viên.</span></span><ChevronDown size={18} aria-hidden="true" /></summary>
      <StoryRunForceClosePanel />
    </details>
  </div>;
}
