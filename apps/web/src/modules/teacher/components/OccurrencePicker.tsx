import { useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { backendApi, configuredOrganizationId, type Be1Class } from "../../../shared/api/backendApi";
import { teacherOccurrenceApi, type Occurrence } from "../../../shared/api/teacherOccurrenceApi";
import { Alert, Button, FormField, Select, formatDateDdMmYyyy } from "../../../shared/ui";
import { TeacherPanelHeading } from "./TeacherDirectory";

/** Picks the session closest to today (later one on a tie); undated sessions come last. */
export function nearestOccurrence(items: readonly Occurrence[], now: number = Date.now()): Occurrence | undefined {
  const distance = (item: Occurrence) => {
    const time = item.scheduled_date ? Date.parse(item.scheduled_date) : Number.NaN;
    return Number.isFinite(time) ? Math.abs(time - now) : Number.POSITIVE_INFINITY;
  };
  return [...items].sort((a, b) => distance(a) - distance(b) || (b.scheduled_date ?? "").localeCompare(a.scheduled_date ?? ""))[0];
}

function optionLabel(item: Occurrence): string {
  return `${item.scheduled_date ? formatDateDdMmYyyy(item.scheduled_date) : "Chưa đặt ngày"} — ${item.title}`;
}

/** Inline Lớp + Buổi dạy selects shown by the session pages when no `?occurrence=` is given. */
export function OccurrencePicker({ description = "Chọn lớp và buổi dạy để tiếp tục." }: { description?: string }) {
  const navigate = useNavigate();
  const location = useLocation();
  const [classes, setClasses] = useState<Be1Class[]>([]);
  const [classId, setClassId] = useState("");
  const [occurrences, setOccurrences] = useState<Occurrence[]>([]);
  const [occurrenceId, setOccurrenceId] = useState("");
  const [loadingClasses, setLoadingClasses] = useState(true);
  const [loadingOccurrences, setLoadingOccurrences] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    void (async () => {
      const organizationId = configuredOrganizationId();
      if (!organizationId) throw new Error("organization");
      const identity = await backendApi.assignments(organizationId);
      const allowed = new Set(identity.assignments
        .filter((assignment) => assignment.role === "teacher" && assignment.active !== false)
        .flatMap((assignment) => assignment.class_id ? [assignment.class_id] : []));
      if (!allowed.size) return [];
      const page = await backendApi.classes(organizationId, "active");
      return page.items.filter((item) => allowed.has(item.class_id));
    })().then((items) => {
      if (!active) return;
      setClasses(items);
      setClassId(items[0]?.class_id ?? "");
    }).catch(() => { if (active) setError("Không tải được danh sách lớp."); })
      .finally(() => { if (active) setLoadingClasses(false); });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (!classId) return;
    let active = true;
    void Promise.resolve().then(async () => {
      setLoadingOccurrences(true);
      setOccurrences([]);
      setOccurrenceId("");
      setError("");
      const page = await teacherOccurrenceApi.list(classId, {});
      if (!active) return;
      setOccurrences(page.items);
      setOccurrenceId(nearestOccurrence(page.items)?.occurrence_id ?? "");
    }).catch(() => { if (active) setError("Không tải được danh sách buổi dạy."); })
      .finally(() => { if (active) setLoadingOccurrences(false); });
    return () => { active = false; };
  }, [classId]);

  const proceed = () => {
    if (!occurrenceId) return;
    navigate({ pathname: location.pathname, search: `?occurrence=${encodeURIComponent(occurrenceId)}` });
  };
  const noClass = !loadingClasses && classes.length === 0 && !error;
  const noOccurrence = !!classId && !loadingOccurrences && occurrences.length === 0 && !error;

  return <section className="teacher-panel teacher-entry-panel teacher-occurrence-picker" aria-label="Chọn buổi dạy">
    <TeacherPanelHeading title="Chọn buổi dạy" />
    <p className="teacher-picker-note">{description}</p>
    {error && <Alert role="alert" tone="danger">{error}</Alert>}
    {noClass && <Alert>Tài khoản chưa có lớp được phân công.</Alert>}
    <div className="teacher-occurrence-picker-fields">
      <FormField label="Lớp" htmlFor="picker-class">
        <Select id="picker-class" value={classId} disabled={loadingClasses || classes.length === 0} onChange={(event) => setClassId(event.target.value)}>
          {classes.length === 0 && <option value="">{loadingClasses ? "Đang tải lớp…" : "Chưa có lớp"}</option>}
          {classes.map((item) => <option key={item.class_id} value={item.class_id}>{item.display_name}</option>)}
        </Select>
      </FormField>
      <FormField label="Buổi dạy" htmlFor="picker-occurrence" help={occurrences.length > 1 ? "Buổi dạy gần nhất được chọn tự động." : undefined}>
        <Select id="picker-occurrence" value={occurrenceId} disabled={loadingOccurrences || occurrences.length === 0} onChange={(event) => setOccurrenceId(event.target.value)}>
          {occurrences.length === 0 && <option value="">{loadingOccurrences ? "Đang tải buổi dạy…" : "Chưa có buổi dạy"}</option>}
          {occurrences.map((item) => <option key={item.occurrence_id} value={item.occurrence_id}>{optionLabel(item)}</option>)}
        </Select>
      </FormField>
    </div>
    {noOccurrence && <Alert>Chưa có buổi dạy trong lớp này.</Alert>}
    <div><Button type="button" variant="primary" disabled={!occurrenceId} onClick={proceed}>Tiếp tục</Button></div>
  </section>;
}
