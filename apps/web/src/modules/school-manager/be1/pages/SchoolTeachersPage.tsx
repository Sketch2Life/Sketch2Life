import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { PageHeading } from "../../../../shared/components/FeatureAvailability";
import { Alert, Button, StatusBadge } from "../../../../shared/ui";
import { AdminBe1Error, adminBe1Request, adminOrganizationId } from "../services/be1Client";
import { TeacherInvitationsPanel } from "./TeacherInvitationsPanel";
import { teacherInvitationOutcomeMessage, teacherInvitationService } from "../services/teacherInvitationService";
import { createIdempotencyKey } from "../../../../shared/api/backendApi";
import "../styles/teacher-directory.css";

interface SchoolTeacher {
  account_ref: string;
  display_name: string | null;
  email_masked: string | null;
  state: string;
  classes: { class_id: string; display_name: string }[];
}
interface TeacherPage { items: SchoolTeacher[]; next_cursor: string | null }

export function SchoolTeachersPage() {
  const [items, setItems] = useState<SchoolTeacher[]>([]);
  const [cursor, setCursor] = useState<string | null>(null);
  const [next, setNext] = useState<string | null>(null);
  const [reload, setReload] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [sending, setSending] = useState<string | null>(null);
  const [notice, setNotice] = useState("");
  const resendKeys = useRef(new Map<string, string>());
  const sendingRef = useRef(false);
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true); setError("");
    const params = new URLSearchParams({ limit: "25" });
    if (cursor) params.set("cursor", cursor);
    adminBe1Request<TeacherPage>(`/organizations/${encodeURIComponent(adminOrganizationId())}/teachers?${params}`, { signal: controller.signal })
      .then((page) => {
        if (controller.signal.aborted) return;
        if (!Array.isArray(page.items)) throw new Error("Invalid teacher list");
        setItems((previous) => cursor ? [...previous, ...page.items.filter((item) => !previous.some((old) => old.account_ref === item.account_ref))] : page.items);
        setNext(page.next_cursor === cursor ? null : page.next_cursor);
      })
      .catch((cause: unknown) => {
        if (controller.signal.aborted) return;
        setError(cause instanceof AdminBe1Error && cause.status === 401
          ? "Phiên đăng nhập đã hết hạn. Hãy đăng nhập lại."
          : "Không tải được danh sách giáo viên. Hãy thử tải lại.");
      }).finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [cursor, reload]);
  const refresh = () => { setCursor(null); setReload((value) => value + 1); };
  const resend = async (accountRef: string) => {
    if (sendingRef.current) return;
    sendingRef.current = true; setSending(accountRef); setNotice("");
    const key = resendKeys.current.get(accountRef) ?? createIdempotencyKey();
    resendKeys.current.set(accountRef, key);
    try {
      await teacherInvitationService.resend(accountRef, key);
      resendKeys.current.delete(accountRef);
      setNotice("Đã gửi lại lời mời. Giáo viên cần kiểm tra email để hoàn tất kích hoạt.");
    } catch (cause) {
      const result = teacherInvitationOutcomeMessage(cause);
      if (!result.keepIdempotencyKey) resendKeys.current.delete(accountRef);
      setNotice(result.message);
    } finally { sendingRef.current = false; setSending(null); }
  };
  return <div className="s2l-page manager-business-page manager-teachers-page">
    <PageHeading eyebrow="Quản lý trường" title="Giáo viên" description="Theo dõi giáo viên và lời mời trong trường của bạn." />
    <TeacherInvitationsPanel onInvited={refresh} />
    <section className="manager-business-card cozy-form-stack manager-teacher-directory" aria-label="Danh sách giáo viên">
      <div className="cozy-form-actions"><h2>Danh sách giáo viên</h2><Button type="button" onClick={refresh} disabled={loading}>Tải lại</Button></div>
      {error && <Alert tone="danger" role="alert">{error}</Alert>}
      {notice && <p role="status">{notice}</p>}
      {loading && <p role="status">Đang tải giáo viên…</p>}
      {!loading && !error && !items.length && <p>Chưa có giáo viên trong trường. Gửi lời mời để thêm giáo viên.</p>}
      {items.length > 0 && <div className="manager-teacher-directory__scroll"><table>
        <thead><tr><th>Giáo viên</th><th>Email</th><th>Trạng thái</th><th>Lớp phụ trách</th><th>Thao tác</th></tr></thead>
        <tbody>{items.map((teacher) => <tr key={teacher.account_ref}>
          <td>{teacher.display_name || "Chưa có tên hiển thị"}</td><td>{teacher.email_masked || "Chưa có thông tin"}</td>
          <td><StatusBadge tone={teacher.state === "active" ? "success" : teacher.state === "pending_verification" ? "warn" : "neutral"}>{teacher.state === "active" ? "Đang hoạt động" : teacher.state === "pending_verification" ? "Chờ xác minh" : teacher.state === "disabled" ? "Đã khóa tài khoản" : "Chưa khả dụng"}</StatusBadge></td>
          <td>{teacher.classes.map((item) => item.display_name).join(", ") || (teacher.state === "pending_verification" ? "Chờ kích hoạt tài khoản" : "Chưa phân công")}</td>
          <td>{teacher.state === "pending_verification" ? <Button type="button" disabled={sending !== null} loading={sending === teacher.account_ref} onClick={() => void resend(teacher.account_ref)}>Gửi lại lời mời</Button> : teacher.state === "active" ? <Link to="/school/teacher-assignments">Phân công lớp</Link> : "—"}</td>
        </tr>)}</tbody>
      </table></div>}
      {next && !error && <Button type="button" disabled={loading} onClick={() => setCursor(next)}>Tải thêm giáo viên</Button>}
    </section>
  </div>;
}
