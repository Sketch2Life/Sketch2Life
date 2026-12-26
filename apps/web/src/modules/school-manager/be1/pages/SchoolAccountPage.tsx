import { useEffect, useState } from "react";
import { PageHeading } from "../../../../shared/components/FeatureAvailability";
import { authService } from "../services/authService";
import { Mail, ShieldCheck, UserRound } from "lucide-react";
import "../styles/school-account.css";
import { maskEmail } from "../../../../shared/ui/maskEmail";

type AccountIdentity = {
  displayName: string | null;
  email: string | null;
};

export function SchoolAccountPage() {
  const [account, setAccount] = useState<AccountIdentity | null>(null);

  useEffect(() => authService.observe((user) => {
    setAccount({ displayName: user?.displayName ?? null, email: user?.email ?? null });
  }), []);
  const displayName = account?.displayName?.trim() || "Chưa có tên hiển thị";
  const initials = account?.displayName?.trim().split(/\s+/).slice(-2).map((part) => part[0]).join("").toLocaleUpperCase("vi-VN") || "QL";

  return (
    <div className="s2l-page manager-business-page manager-account-page">
      <PageHeading
        eyebrow="Quản lý trường"
        title="Thông tin tài khoản"
        description="Xem thông tin đăng nhập và vai trò của bạn."
      />
      <section className="manager-account-card" aria-label="Thông tin tài khoản" aria-busy={account === null}>
        <div className="manager-account-avatar" aria-hidden="true">{initials}</div>
        <dl className="manager-account-details">
          <div className="manager-account-name">
            <dt><UserRound size={16} strokeWidth={1.7} aria-hidden="true" />Tên hiển thị</dt>
            <dd><h2>{account === null ? "Đang tải tài khoản…" : displayName}</h2></dd>
          </div>
          <div>
            <dt><Mail size={16} strokeWidth={1.7} aria-hidden="true" />Thư điện tử</dt>
            <dd>{account?.email ? maskEmail(account.email) : "Chưa có thông tin"}</dd>
          </div>
          <div>
            <dt><ShieldCheck size={16} strokeWidth={1.7} aria-hidden="true" />Vai trò</dt>
            <dd>Quản lý trường</dd>
          </div>
        </dl>
        <p className="manager-account-help">Đổi mật khẩu tại menu tài khoản ở góc trên bên phải.</p>
      </section>
    </div>
  );
}
