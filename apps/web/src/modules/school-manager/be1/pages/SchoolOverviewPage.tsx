import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, BookOpenCheck, ClipboardCheck, Gauge, GraduationCap, School, ShieldCheck, Users } from "lucide-react";
import { PageHeading } from "../../../../shared/components/FeatureAvailability";
import { StatusBadge } from "../../../../shared/ui";
import {
  managerBusinessService,
  type Be1Organization,
} from "../services/managerBusinessService";

const DESTINATIONS = [
  {
    id: "classes",
    title: "Lớp học",
    description: "Tạo lớp và quản lý trạng thái lớp.",
    href: "/school/classes",
    action: "Mở lớp học",
    icon: School,
  },
  {
    id: "review",
    title: "Duyệt học liệu",
    description: "Rà soát yêu cầu công khai học liệu.",
    href: "/school/review-content",
    action: "Mở yêu cầu",
    icon: BookOpenCheck,
  },
  {
    id: "roster",
    title: "Danh sách lớp & đồng ý",
    description: "Theo dõi sĩ số và xác nhận của phụ huynh.",
    href: "/school/teachers",
    action: "Xem theo lớp",
    icon: ClipboardCheck,
  },
  {
    id: "parent-groups",
    title: "Nhóm phụ huynh",
    description: "Tạo nhóm và quản lý lời mời.",
    href: "/school/parent-groups",
    action: "Mở nhóm",
    icon: Users,
  },
  {
    id: "assignments",
    title: "Phân công giáo viên",
    description: "Chọn giáo viên phụ trách từng lớp.",
    href: "/school/teacher-assignments",
    action: "Mở phân công",
    icon: GraduationCap,
  },
  {
    id: "capacity",
    title: "Sức chứa",
    description: "Xem giới hạn lớp và gói sức chứa.",
    href: "/school/capacity",
    action: "Xem sức chứa",
    icon: Gauge,
  },
];

export function SchoolOverviewPage() {
  const [organization, setOrganization] = useState<Be1Organization | null>(null);
  const [organizationError, setOrganizationError] = useState("");
  const [organizationLoading, setOrganizationLoading] = useState(true);

  useEffect(() => {
    const controller = new AbortController();
    managerBusinessService.organization(controller.signal)
      .then((result) => {
        if (!controller.signal.aborted) {
          setOrganization(result);
          setOrganizationError("");
        }
      })
      .catch((cause: unknown) => {
        if (!controller.signal.aborted) {
          setOrganization(null);
          setOrganizationError(
            cause instanceof Error ? cause.message : "Không tải được thông tin trường học.",
          );
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setOrganizationLoading(false);
      });
    return () => controller.abort();
  }, []);

  return (
    <div className="s2l-page school-manager-overview">
      <PageHeading
        eyebrow="Quản lý trường"
        title="Tổng quan nhà trường"
        description="Quản lý lớp học, giáo viên và hoạt động của trường."
      />

      <section className="school-manager-overview-identity" aria-labelledby="school-organization-title">
        <div className="school-manager-overview-identity-main">
          <span className="school-manager-overview-icon"><School size={20} aria-hidden="true" /></span>
          <div>
            <p className="school-manager-overview-identity-label">Nhà trường</p>
            <h2 id="school-organization-title">{organization?.display_name ?? "Thông tin trường học"}</h2>
            {organizationLoading ? (
              <p role="status">Đang tải thông tin nhà trường…</p>
            ) : organizationError ? (
              <p role="alert">{organizationError}</p>
            ) : !organization && (
              <p>Chưa có thông tin trường học.</p>
            )}
          </div>
        </div>
        {organization && !organizationLoading && !organizationError && <StatusBadge tone="success" icon={<ShieldCheck size={14} aria-hidden="true" />}>Đã xác minh</StatusBadge>}
      </section>

      <nav className="school-manager-overview-grid" aria-label="Nghiệp vụ nhà trường">
        {DESTINATIONS.map((card) => {
          const Icon = card.icon;
          const titleId = `school-overview-${card.id}-title`;
          const descriptionId = `school-overview-${card.id}-description`;
          return (
            <Link
              className="school-manager-overview-card"
              key={card.href}
              to={card.href}
              aria-labelledby={titleId}
              aria-describedby={descriptionId}
            >
              <div className="school-manager-overview-card-heading">
                <span className="school-manager-overview-icon"><Icon size={20} aria-hidden="true" /></span>
                <h2 id={titleId}>{card.title}</h2>
              </div>
              <p id={descriptionId}>{card.description}</p>
              <span className="school-manager-overview-action">
                {card.action}<ArrowRight size={16} aria-hidden="true" />
              </span>
            </Link>
          );
        })}
      </nav>
    </div>
  );
}
