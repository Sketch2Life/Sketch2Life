import { Alert, Button } from "../../../shared/ui";
import { useEffect, useState } from "react";
import { ArrowRight, Clapperboard } from "lucide-react";
import { Link } from "react-router-dom";
import { BackendApiError, configuredOrganizationId } from "../../../shared/api/backendApi";
import { teacherQuotaApi, type TeacherVideoQuota } from "../../../shared/api/teacherQuotaApi";

function quotaError(cause: unknown): string {
  if (cause instanceof BackendApiError && cause.status === 503) return "Dịch vụ hạn mức video tạm thời chưa sẵn sàng.";
  if (cause instanceof BackendApiError && cause.status === 401) return "Phiên đăng nhập chưa sẵn sàng.";
  return "Chưa tải được số dư lượt tạo video.";
}

export function TeacherQuotaCard({ reloadKey }: { reloadKey: number }) {
  const organizationId = configuredOrganizationId();
  const [retry, setRetry] = useState(0);
  const requestKey = JSON.stringify([organizationId, reloadKey, retry]);
  const [result, setResult] = useState<
    | { key: string; status: "loading" }
    | { key: string; status: "success"; quota: TeacherVideoQuota }
    | { key: string; status: "error"; message: string }
  >({ key: "", status: "loading" });

  useEffect(() => {
    let active = true;
    if (!organizationId) return () => { active = false; };
    teacherQuotaApi.getMyVideoQuota(organizationId)
      .then((quota) => { if (active) setResult({ key: requestKey, status: "success", quota }); })
      .catch((cause: unknown) => { if (active) setResult({ key: requestKey, status: "error", message: quotaError(cause) }); });
    return () => { active = false; };
  }, [organizationId, requestKey]);

  const current = result.key === requestKey ? result : null;
  const loading = !!organizationId && (!current || current.status === "loading");
  const error = !organizationId ? "Chưa cấu hình tổ chức để tải số dư hạn mức." : current?.status === "error" ? current.message : "";
  const quota = current?.status === "success" ? current.quota : null;

  return <article className="teacher-panel">
    <div className="s2l-dashboard-card-title"><span className="s2l-summary-icon"><Clapperboard size={19} aria-hidden="true" /></span><div><h2>Hạn mức video cá nhân</h2><p className="teacher-panel-copy">Lượt được phân bổ từ hạn mức của tổ chức</p></div></div>
    {loading && <Alert>Đang tải số dư lượt tạo video…</Alert>}
    {!loading && error && <Alert tone="danger"><div className="cozy-form-stack">{error}<div><Button type="button" onClick={() => setRetry((value) => value + 1)}>Thử lại</Button></div></div></Alert>}
    {!loading && !error && (!quota?.allocation || !quota.allocation.active) && <p className="teacher-quota-balance is-empty">Chưa được cấp lượt tạo video</p>}
    {!loading && !error && quota?.allocation?.active && <p className="teacher-quota-balance"><span>Số dư lượt tạo video:</span> <strong>{quota.allocation.available_units}</strong></p>}
    <Link className="s2l-card-link" to="/teacher/t06-sample-story-run">Mở video mẫu <ArrowRight size={15} aria-hidden="true" /></Link>
  </article>;
}
