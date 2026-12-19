import React, { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
  Activity,
  Bell,
  BookOpen,
  BookOpenCheck,
  PencilRuler,
  CalendarDays,
  Check,
  ChevronDown,
  ChevronRight,
  ClipboardCheck,
  ContactRound,
  CreditCard,
  DatabaseBackup,
  Eye,
  EyeOff,
  FileClock,
  Gauge,
  GraduationCap,
  Inbox,
  KeyRound,
  LayoutDashboard,
  LoaderCircle,
  LogOut,
  MailCheck,
  Menu,
  MessageSquareText,
  Puzzle,
  School,
  ScrollText,
  Shapes,
  ShieldCheck,
  TriangleAlert,
  UserRound,
  Users,
  Video,
  X,
  type LucideIcon,
} from "lucide-react";
import platformAdminLogo from "../assets/sketch2life-logo-mark-128.png";
import { useUnreadCount } from "../notifications/useUnreadCount";
import { AccessibleDialog } from "../components/ui";
import { Alert, Button, FormField } from "../ui";
import { authService } from "../../modules/school-manager/be1/services/authService";
import { ThemeToggle } from "../theme/ThemeToggle";
import { maskEmail } from "../ui/maskEmail";

export type PortalNavigationItem = {
  href: string;
  label: string;
  icon: LucideIcon;
  state?: "available" | "waiting";
  matchPrefix?: boolean;
  /** Other paths that belong to this item, so it stays highlighted. */
  alsoActive?: string[];
};

export type PortalNavigationGroup = {
  label: string;
  items: PortalNavigationItem[];
};

type PortalNavigationStatus = "pending" | "done" | "failed";

const NAV_STATUS_LABELS: Record<PortalNavigationStatus, string> = {
  pending: "Đang xử lý yêu cầu AI",
  done: "Yêu cầu AI đã xong",
  failed: "Yêu cầu AI chưa thành công",
};

export const TEACHER_NAVIGATION: PortalNavigationGroup[] = [
  {
    label: "",
    items: [
      { href: "/teacher/t01-lesson-workspace", label: "Tổng quan", icon: LayoutDashboard, state: "available" },
      { href: "/teacher/t02-lesson-authoring", label: "Giáo án", icon: BookOpen, state: "available", alsoActive: ["/teacher/t03-document-import-review", "/teacher/t12-activities"] },
      { href: "/teacher/svg-catalog", label: "Danh mục hình vẽ", icon: Shapes, state: "available" },
      { href: "/teacher/t14-feedback", label: "Phản hồi giáo án", icon: MessageSquareText, state: "available" },
      { href: "/teacher/t05-classes-and-children", label: "Lớp được phân công", icon: Users, state: "available", matchPrefix: true },
      { href: "/teacher/t04-session-sketch-deck", label: "Buổi dạy", icon: CalendarDays, state: "available", alsoActive: ["/teacher/t09-history"] },
    ],
  },
];

export const SCHOOL_MANAGER_NAVIGATION: PortalNavigationGroup[] = [
  {
    label: "Nhà trường",
    items: [
      { href: "/school", label: "Tổng quan", icon: LayoutDashboard, state: "available" },
      { href: "/school/classes", label: "Lớp học", icon: School, state: "available" },
      { href: "/school/teachers", label: "Hồ sơ & đồng ý", icon: ClipboardCheck, state: "available" },
      { href: "/school/teacher-directory", label: "Giáo viên", icon: ContactRound, state: "available" },
      { href: "/school/teacher-assignments", label: "Phân công giáo viên", icon: GraduationCap, state: "available" },
      { href: "/school/parent-groups", label: "Nhóm phụ huynh", icon: Users, state: "available" },
      { href: "/school/data-requests", label: "Yêu cầu dữ liệu", icon: FileClock, state: "available" },
    ],
  },
  {
    label: "Học liệu & phản hồi",
    items: [
      { href: "/school/review-content", label: "Duyệt học liệu", icon: BookOpenCheck, state: "available" },
      { href: "/school/svg-catalog", label: "Danh mục SVG", icon: Shapes, state: "available" },
      { href: "/school/guide-review", label: "Duyệt hình vẽ mới", icon: PencilRuler, state: "available" },
      { href: "/school/feedback", label: "Phản hồi trong trường", icon: MessageSquareText, state: "available" },
    ],
  },
  {
    label: "Nguồn lực",
    items: [
      { href: "/school/capacity", label: "Sức chứa", icon: Gauge, state: "available" },
      { href: "/school/quota", label: "Hạn mức video", icon: Video, state: "available" },
      { href: "/school/billing", label: "Thanh toán", icon: CreditCard, state: "available" },
    ],
  },
  {
    label: "Thông báo",
    items: [
      { href: "/school/inbox", label: "Hộp thư", icon: Inbox, state: "available" },
    ],
  },
  {
    label: "Tài khoản",
    items: [
      { href: "/school/account", label: "Thông tin tài khoản", icon: UserRound, state: "available" },
    ],
  },
];
export const SCHOOL_MANAGER_SECTIONS = [
  { href: "/school/classes", label: "Lớp học", tabs: [
    { href: "/school/classes", label: "Danh sách lớp" },
    { href: "/school/teachers", label: "Hồ sơ & đồng ý" },
  ] },
  { href: "/school/teacher-directory", label: "Giáo viên", tabs: [
    { href: "/school/teacher-directory", label: "Danh sách giáo viên" },
    { href: "/school/teacher-assignments", label: "Phân công lớp" },
  ] },
  { href: "/school/review-content", label: "Học liệu", tabs: [
    { href: "/school/review-content", label: "Duyệt công khai" },
    { href: "/school/svg-catalog", label: "Danh mục SVG" },
    { href: "/school/feedback", label: "Phản hồi" },
  ] },
  { href: "/school/capacity", label: "Hạn mức & thanh toán", tabs: [
    { href: "/school/capacity", label: "Sức chứa lớp" },
    { href: "/school/quota", label: "Hạn mức video" },
    { href: "/school/billing", label: "Gói & hóa đơn" },
  ] },
];

export const PLATFORM_ADMIN_NAVIGATION: PortalNavigationGroup[] = [
  { label: "", items: [
    { href: "/platform/a02-platform-operations", label: "Tổng quan", icon: LayoutDashboard, state: "available" },
  ] },
  { label: "Quản lý", items: [
    { href: "/platform/a02-platform-operations?panel=orgs", label: "Trường học", icon: School, state: "available" },
    { href: "/platform/accounts", label: "Tài khoản & vai trò", icon: Users, state: "available" },
    { href: "/platform/a02-platform-operations?panel=permissions", label: "Phân quyền duyệt", icon: ShieldCheck, state: "available" },
  ] },
  { label: "Nội dung", items: [
    { href: "/platform/a01-content-moderation", label: "Học liệu", icon: BookOpen, state: "available" },
    { href: "/platform/a02-platform-operations?panel=catalog", label: "Hoạt động", icon: Puzzle, state: "available" },
    { href: "/platform/a02-platform-operations?panel=feedback", label: "Phản hồi", icon: MessageSquareText, state: "available" },
    { href: "/platform/a02-platform-operations?panel=svgcatalog", label: "Danh mục hình vẽ", icon: Shapes, state: "available" },
  ] },
  { label: "Tài chính & hạn mức", items: [
    { href: "/platform/a02-platform-operations?panel=billing", label: "Thanh toán", icon: CreditCard, state: "available" },
    { href: "/platform/a02-platform-operations?panel=quota", label: "Hạn mức video", icon: Video, state: "available" },
    { href: "/platform/a02-platform-operations?panel=capacity", label: "Sức chứa lớp", icon: Gauge, state: "available" },
  ] },
  { label: "Hệ thống", items: [
    { href: "/platform/a02-platform-operations?panel=queues", label: "Giám sát vận hành", icon: Activity, state: "available" },
    { href: "/platform/a02-platform-operations?panel=lifecycle", label: "Dữ liệu & lưu trữ", icon: DatabaseBackup, state: "available" },
    { href: "/platform/a02-platform-operations?panel=audit", label: "Nhật ký kiểm toán", icon: ScrollText, state: "available" },
    { href: "/platform/a02-platform-operations?panel=settings", label: "Email hệ thống", icon: MailCheck, state: "available" },
  ] },
];

/** The Platform Admin sidebar shows one flat list, like the other web roles; related pages open as tabs. */
export const PLATFORM_ADMIN_SECTIONS = [
  { href: "/platform/a01-content-moderation", label: "Học liệu", icon: BookOpen, tabs: [
    { href: "/platform/a01-content-moderation", label: "Học liệu" },
    { href: "/platform/a02-platform-operations?panel=catalog", label: "Hoạt động" },
    { href: "/platform/a02-platform-operations?panel=feedback", label: "Phản hồi" },
    { href: "/platform/a02-platform-operations?panel=svgcatalog", label: "Danh mục hình vẽ" },
  ] },
  { href: "/platform/a02-platform-operations?panel=billing", label: "Tài chính & hạn mức", icon: CreditCard, tabs: [
    { href: "/platform/a02-platform-operations?panel=billing", label: "Thanh toán" },
    { href: "/platform/a02-platform-operations?panel=quota", label: "Hạn mức video" },
    { href: "/platform/a02-platform-operations?panel=capacity", label: "Sức chứa lớp" },
  ] },
  { href: "/platform/a02-platform-operations?panel=queues", label: "Hệ thống", icon: Activity, tabs: [
    { href: "/platform/a02-platform-operations?panel=queues", label: "Giám sát vận hành" },
    { href: "/platform/a02-platform-operations?panel=lifecycle", label: "Dữ liệu & lưu trữ" },
    { href: "/platform/a02-platform-operations?panel=audit", label: "Nhật ký kiểm toán" },
    { href: "/platform/a02-platform-operations?panel=settings", label: "Email hệ thống" },
  ] },
] as const;
const PLATFORM_ADMIN_SIDEBAR: PortalNavigationGroup[] = [{ label: "", items: [
  { href: "/platform/a02-platform-operations", label: "Tổng quan", icon: LayoutDashboard, state: "available" },
  { href: "/platform/a02-platform-operations?panel=orgs", label: "Trường học", icon: School, state: "available" },
  { href: "/platform/accounts", label: "Tài khoản & vai trò", icon: Users, state: "available" },
  ...PLATFORM_ADMIN_SECTIONS.map((section) => ({ href: section.href, label: section.label, icon: section.icon, state: "available" as const })),
] }];

type SessionToast = { kind: "ok" | "info" | "warn" | "err"; text: string };

function navigationMatches(href: string, pathname: string, search: string, matchPrefix?: boolean) {
  const [itemPath, query = ""] = href.split("?");
  if (matchPrefix && pathname.startsWith(itemPath)) return true;
  if (pathname !== itemPath) return false;
  const itemParams = new URLSearchParams(query);
  const currentParams = new URLSearchParams(search);
  for (const [key, value] of itemParams.entries()) {
    if (currentParams.get(key) !== value) return false;
  }
  if (itemPath.startsWith("/platform/")) {
    return itemParams.has("panel") || !currentParams.has("panel");
  }
  if (!query) return true;
  return itemParams.toString() === currentParams.toString();
}

function itemMatches(item: PortalNavigationItem, pathname: string, search: string) {
  return navigationMatches(item.href, pathname, search, item.matchPrefix) || !!item.alsoActive?.includes(pathname);
}

function pageTitle(groups: PortalNavigationGroup[], pathname: string, search: string) {
  for (const group of groups) {
    for (const item of group.items) {
      if (navigationMatches(item.href, pathname, search, item.matchPrefix)) return item.label;
    }
  }
  if (pathname.startsWith("/teacher/t03-document-import-review")) return "Nhập tài liệu";
  if (pathname.startsWith("/teacher/t12-activities")) return "Hoạt động";
  if (pathname.startsWith("/teacher/t09-history")) return "Lịch sử buổi dạy";
  if (pathname.startsWith("/teacher/t10-inbox")) return "Hộp thư";
  if (pathname.startsWith("/teacher/t11-profile") || pathname.startsWith("/teacher/t08-settings")) return "Hồ sơ cá nhân";
  if (pathname.startsWith("/teacher/t02-presentation")) return "Trình bày giáo án";
  if (pathname.startsWith("/teacher/t06-sample-story-run")) return "Video mẫu";
  if (pathname.startsWith("/teacher/t07-video-presentation-confirmation")) return "Chiếu cho lớp";
  return "Không gian làm việc";
}

export function WebAppShell({
  portal,
  roleLabel,
  navigation,
  navStatus,
  loginHref,
  modeLabel,
  toast,
  onLogout,
  children,
}: {
  portal: "teacher" | "manager" | "platform";
  roleLabel: string;
  /** Kept for callers; the shared shell no longer shows a caption under the brand. */
  roleSubtitle?: string;
  navigation: PortalNavigationGroup[];
  navStatus?: Partial<Record<string, PortalNavigationStatus | undefined>>;
  loginHref: string;
  modeLabel: string;
  toast?: SessionToast | null;
  onLogout: () => void;
  children: React.ReactNode;
}) {
  const location = useLocation();
  const navigate = useNavigate();
  const isTeacher = portal === "teacher";
  const hasInbox = isTeacher || navigation.some((group) => group.items.some((item) => item.href === "/school/inbox"));
  const unreadCount = useUnreadCount(hasInbox, location.pathname + location.search + location.hash);
  const unreadLabel = unreadCount && unreadCount > 0 ? unreadCount > 99 ? "hơn 99 thông báo chưa đọc" : `${unreadCount} thông báo chưa đọc` : null;
  const badge = unreadCount && unreadCount > 0 ? <span className="s2l-nav-unread" aria-hidden="true">{unreadCount > 99 ? "99+" : unreadCount}</span> : null;
  const [menuOpen, setMenuOpen] = useState(false);
  const [passwordDialogOpen, setPasswordDialogOpen] = useState(false);
  const [visiblePasswords, setVisiblePasswords] = useState([false, false, false]);
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [passwordConfirmation, setPasswordConfirmation] = useState("");
  const [passwordMessage, setPasswordMessage] = useState("");
  const [passwordTouched, setPasswordTouched] = useState({ current: false, next: false, confirmation: false });
  const [wrongPassword, setWrongPassword] = useState(false);
  const [passwordBusy, setPasswordBusy] = useState(false);
  const isPlatformAdmin = portal === "platform";
  const isSchoolManager = portal === "manager";
  const hasAccountMenu = isPlatformAdmin || isSchoolManager || isTeacher;
  const [account, setAccount] = useState({ displayName: "", email: "" });
  useEffect(() => {
    if (!hasAccountMenu) return;
    return authService.observe((user) => setAccount({ displayName: user?.displayName ?? "", email: user?.email ?? "" }));
  }, [hasAccountMenu]);
  const accountRoleName = isSchoolManager ? "Quản lý trường" : isTeacher ? "Giáo viên" : "Quản trị viên";
  const inboxHref = isTeacher ? "/teacher/t10-inbox" : "/school/inbox";
  const accountProfileHref = isTeacher ? "/teacher/t11-profile" : "/school/account";
  const accountDisplayName = account.displayName || accountRoleName;
  const managerSection = SCHOOL_MANAGER_SECTIONS.find((section) => section.tabs.some((tab) => tab.href === location.pathname));
  const managerMenuOrder = ["/school", "/school/classes", "/school/teacher-directory", "/school/parent-groups", "/school/review-content", "/school/capacity", "/school/data-requests"];
  const sidebarNavigation = isSchoolManager ? [{ label: "Nhà trường", items: navigation.flatMap((group) => group.items)
    .filter((item) => managerMenuOrder.includes(item.href))
    .sort((a, b) => managerMenuOrder.indexOf(a.href) - managerMenuOrder.indexOf(b.href))
    .map((item) => ({ ...item, label: SCHOOL_MANAGER_SECTIONS.find((section) => section.href === item.href)?.label ?? item.label })) }]
    : isPlatformAdmin ? PLATFORM_ADMIN_SIDEBAR : navigation;
  const adminSection = isPlatformAdmin
    ? PLATFORM_ADMIN_SECTIONS.find((section) => section.tabs.some((tab) => navigationMatches(tab.href, location.pathname, location.search)))
    : undefined;
  const adminPermissionsOpen = isPlatformAdmin && location.pathname === "/platform/a02-platform-operations" && new URLSearchParams(location.search).get("panel") === "permissions";
  const activeGroup = navigation.find((group) =>
    group.items.some((item) => itemMatches(item, location.pathname, location.search)),
  )?.label ?? navigation[0]?.label;
  const [expandedGroups, setExpandedGroups] = useState<Record<string, boolean>>({});
  const topAccountDetails = useRef<HTMLDetailsElement>(null);
  const menuButton = useRef<HTMLButtonElement>(null);
  const firstLink = useRef<HTMLAnchorElement>(null);
  const heading = isPlatformAdmin && new URLSearchParams(location.search).get("panel") === "inbox"
    ? "Hộp thư"
    : pageTitle(navigation, location.pathname, location.search);
  const homePath = navigation[0]?.items[0]?.href.split("?")[0] ?? "/";
  const portalBreadcrumb = isPlatformAdmin
    ? "Không gian quản trị"
    : isSchoolManager
      ? "Không gian quản lý"
      : "Không gian giáo viên";
  const navStatusAnnouncement = navigation
    .flatMap((group) => group.items)
    .flatMap((item) => {
      const status = navStatus?.[item.href];
      return status ? [item.label + ": " + NAV_STATUS_LABELS[status]] : [];
    })
    .join(". ");

  useEffect(() => {
    const closeAccount = (event: PointerEvent) => {
      if (!topAccountDetails.current?.contains(event.target as Node) && topAccountDetails.current) topAccountDetails.current.open = false;
    };
    document.addEventListener("pointerdown", closeAccount);
    return () => document.removeEventListener("pointerdown", closeAccount);
  }, []);

  useEffect(() => {
    if (menuOpen) firstLink.current?.focus();
  }, [menuOpen]);

  useEffect(() => {
    setMenuOpen(false);
    if (topAccountDetails.current) topAccountDetails.current.open = false;
  }, [location.pathname, location.search]);

  const closeMenu = () => {
    setMenuOpen(false);
    menuButton.current?.focus();
  };

  const logout = () => {
    setMenuOpen(false);
    onLogout();
    navigate(loginHref);
  };

  const changePassword = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setPasswordMessage("");
    setPasswordTouched({ current: true, next: true, confirmation: true });
    setWrongPassword(false);
    const invalidId = !currentPassword ? "s2l-current-password" : newPassword.length < 6 ? "s2l-new-password" : newPassword !== passwordConfirmation ? "s2l-confirm-password" : null;
    if (invalidId) { document.getElementById(invalidId)?.focus(); return; }
    setPasswordBusy(true);
    try {
      await authService.changePassword(currentPassword, newPassword);
      setPasswordMessage("Đã đổi mật khẩu.");
      setCurrentPassword("");
      setNewPassword("");
      setPasswordConfirmation("");
      setPasswordTouched({ current: false, next: false, confirmation: false });
    } catch (cause) {
      const code = (cause as { code?: unknown } | null)?.code;
      if (code === "auth/wrong-password" || code === "auth/invalid-credential") {
        setWrongPassword(true);
        document.getElementById("s2l-current-password")?.focus();
      }
      setPasswordMessage("Không thể đổi mật khẩu. Kiểm tra mật khẩu hiện tại rồi thử lại.");
    } finally {
      setPasswordBusy(false);
    }
  };

  return (
    <div className={"s2l-app-shell s2l-shell-v9" + (isSchoolManager ? " is-school-manager" : "") + (menuOpen ? " is-menu-open" : "")} onKeyDown={(event) => {
      if (event.key === "Escape" && menuOpen) closeMenu();
      if (event.key === "Escape" && topAccountDetails.current?.open) {
        topAccountDetails.current.open = false;
        topAccountDetails.current.querySelector("summary")?.focus();
      }
    }}>
      <a className="s2l-skip-link" href="#s2l-main">Bỏ qua điều hướng</a>
      <div className="s2l-visually-hidden" role="status" aria-live="polite" aria-atomic="true">{navStatusAnnouncement}</div>
      <aside className="s2l-sidebar" id="s2l-navigation" aria-label={"Cổng " + roleLabel}>
        <div className="s2l-brand-lockup">
          <span className="s2l-brand-logo-chip"><img src={platformAdminLogo} alt="Sketch2Life" /></span>
          <div className="s2l-brand-wordmark"><strong>Sketch2Life</strong><span>{roleLabel}</span></div>
          <button type="button" className="s2l-close-menu" aria-label="Đóng điều hướng" onClick={closeMenu}><X size={19} /></button>
        </div>
        <nav className="s2l-nav" aria-label={"Điều hướng " + roleLabel}>
          {sidebarNavigation.map((group, groupIndex) => {
            const groupId = `s2l-nav-group-${groupIndex}`;
            const preference = expandedGroups[group.label];
            const defaultOpen = group.label === "Quản lý" || group.label === "Nội dung"
              || (portal === "teacher" && (group.label === "Học liệu" || group.label === "Lên lớp"))
              || isSchoolManager || activeGroup === group.label;
            const isActiveGroup = activeGroup === group.label;
            const groupHasInbox = group.items.some((item) => item.href === "/teacher/t10-inbox" || item.href === "/school/inbox");
            const isCollapsed = !!group.label && !isActiveGroup && !(preference ?? defaultOpen);
            return (
            <section className={"s2l-nav-group" + (group.label ? " is-collapsible" : "") + (isCollapsed ? " is-collapsed" : "")} key={group.label || groupIndex} aria-label={group.label || undefined}>
              {group.label ? (
                <button
                  className="s2l-nav-group-toggle"
                  type="button"
                  aria-expanded={!isCollapsed}
                  aria-label={isCollapsed && groupHasInbox && unreadLabel ? `${group.label}, ${unreadLabel}` : undefined}
                  aria-controls={groupId}
                  onClick={() => {
                    if (isActiveGroup) return;
                    setExpandedGroups((current) => ({ ...current, [group.label]: isCollapsed }));
                  }}
                >
                  <span>{group.label}</span>
                  {isCollapsed && groupHasInbox && badge}
                  <ChevronDown size={15} strokeWidth={1.8} aria-hidden="true" />
                </button>
              ) : null}
              <div className="s2l-nav-group-items" id={groupId} hidden={isCollapsed}>
              {group.items.map((item, index) => {
                const active = itemMatches(item, location.pathname, location.search)
                  || (isSchoolManager && managerSection?.href === item.href)
                  || (adminSection?.href === item.href)
                  || (adminPermissionsOpen && item.href === "/platform/accounts");
                const Icon = item.icon;
                const isInbox = item.href === "/teacher/t10-inbox" || item.href === "/school/inbox";
                const hasNavStatus = navStatus !== undefined && Object.prototype.hasOwnProperty.call(navStatus, item.href);
                const taskStatus = navStatus?.[item.href];
                const statusText = taskStatus ? NAV_STATUS_LABELS[taskStatus] : undefined;
                const StatusIcon = taskStatus === "pending" ? LoaderCircle : taskStatus === "done" ? Check : taskStatus === "failed" ? TriangleAlert : null;
                return (
                  <Link
                    key={item.href}
                    ref={groupIndex === 0 && index === 0 ? firstLink : undefined}
                    to={item.href}
                    className={"s2l-nav-link" + (active ? " is-active" : "") + (hasNavStatus ? " has-ai-status" : "")}
                    aria-current={active ? "page" : false}
                    aria-label={isInbox && unreadLabel ? `${item.label}, ${unreadLabel}` : statusText ? item.label + " " + statusText : undefined}
                    title={statusText}
                    onClick={() => { if (menuOpen) menuButton.current?.focus(); setMenuOpen(false); }}
                  >
                    <Icon size={18} strokeWidth={1.85} aria-hidden="true" />
                    <span>{item.label}</span>
                    {isInbox && badge}
                    {item.state === "waiting" && <span className="s2l-nav-state" title="Đang chờ dịch vụ">Chờ dịch vụ</span>}
                    {statusText && <span className="s2l-visually-hidden"> {statusText}</span>}
                    {hasNavStatus && (
                      <span className={"s2l-nav-ai-status" + (taskStatus ? " is-" + taskStatus : "")} aria-hidden="true">
                        {StatusIcon && <StatusIcon size={18} strokeWidth={2} aria-hidden="true" />}
                      </span>
                    )}
                  </Link>
                );
              })}
              </div>
            </section>
          );})}
        </nav>
        {!hasAccountMenu && <div className="s2l-sidebar-bottom">
          {modeLabel && <div className="s2l-session-status"><span aria-hidden="true" /><div><strong>{modeLabel}</strong></div></div>}
          <button className="s2l-password-button" type="button" onClick={() => { setPasswordMessage(""); setPasswordDialogOpen(true); }}><KeyRound size={17} aria-hidden="true" />Đổi mật khẩu</button>
          <button className="s2l-logout-button" type="button" onClick={logout}><LogOut size={17} aria-hidden="true" />Đăng xuất</button>
        </div>}
      </aside>
      <button className="s2l-nav-scrim" type="button" aria-label="Đóng điều hướng" tabIndex={menuOpen ? 0 : -1} onClick={closeMenu} />
      <div className="s2l-workspace">
        <header className="s2l-topbar">
          <div className="s2l-topbar-title">
            <button ref={menuButton} className="s2l-menu-button" type="button" aria-label={menuOpen ? "Đóng điều hướng" : "Mở điều hướng"} aria-controls="s2l-navigation" aria-expanded={menuOpen} onClick={() => setMenuOpen((open) => !open)}>
              {menuOpen ? <X size={20} /> : <Menu size={20} />}
            </button>
            <nav className="s2l-topbar-breadcrumb" aria-label="Đường dẫn trang">
              <Link to={homePath}>{portalBreadcrumb}</Link>
              <ChevronRight size={15} aria-hidden="true" />
              <span aria-current="page">{heading}</span>
            </nav>
          </div>
          <div className="s2l-topbar-tools">
            {(isSchoolManager || isTeacher) && <Link className="s2l-manager-inbox" to={inboxHref} aria-label={unreadLabel ? `Hộp thư, ${unreadLabel}` : "Hộp thư"} aria-current={location.pathname === inboxHref ? "page" : undefined}>
              <Bell size={20} aria-hidden="true" />
              {badge}
            </Link>}
            {hasAccountMenu ? <details className="s2l-topbar-account" ref={topAccountDetails}>
              <summary aria-label={isSchoolManager ? "Mở tài khoản quản lý trường" : isTeacher ? "Mở tài khoản giáo viên" : "Mở tài khoản quản trị viên"}>
                <span className="s2l-account-avatar" aria-hidden="true">{isSchoolManager ? "QL" : isTeacher ? "GV" : "PA"}</span>
                <span className="s2l-topbar-account-name">{isSchoolManager || isTeacher ? accountRoleName : accountDisplayName}</span>
                <ChevronDown size={15} aria-hidden="true" />
              </summary>
              <div className="s2l-account-popover s2l-topbar-popover">
                <div className="s2l-topbar-account-info">
                  <strong>{accountDisplayName}</strong>
                  <span>{account.email ? maskEmail(account.email) : "Tài khoản của tôi"}</span>
                  {accountDisplayName !== accountRoleName && <span>{accountRoleName}</span>}
                </div>
                <div className="s2l-account-theme"><span>Giao diện</span><ThemeToggle /></div>
                {modeLabel && <div className="s2l-account-session"><span aria-hidden="true" />{modeLabel}</div>}
                {(isSchoolManager || isTeacher) && <Link className="s2l-account-menu-action" to={accountProfileHref} aria-current={location.pathname === accountProfileHref ? "page" : undefined} onClick={() => { if (topAccountDetails.current) topAccountDetails.current.open = false; }}><UserRound size={17} aria-hidden="true" />Thông tin tài khoản</Link>}
                <button type="button" className="s2l-account-menu-action" onClick={() => { if (topAccountDetails.current) topAccountDetails.current.open = false; setPasswordMessage(""); setPasswordDialogOpen(true); }}><KeyRound size={17} aria-hidden="true" />Đổi mật khẩu</button>
                <button type="button" className="s2l-account-menu-action s2l-account-logout" onClick={() => { if (topAccountDetails.current) topAccountDetails.current.open = false; logout(); }}><LogOut size={17} aria-hidden="true" />Đăng xuất</button>
              </div>
            </details> : null}
          </div>
        </header>
        {toast && <div className={"s2l-toast is-" + toast.kind} role="status" aria-live="polite">{toast.text}</div>}
        <main className="s2l-main" id="s2l-main" tabIndex={-1} key={location.pathname + location.search}>
          {isSchoolManager && managerSection && <nav className="s2l-manager-section-tabs" aria-label={managerSection.label}>
            {managerSection.tabs.map((tab) => <Link key={tab.href} to={tab.href} aria-current={tab.href === location.pathname ? "page" : undefined}>{tab.label}</Link>)}
          </nav>}
          {adminSection && <nav className="s2l-admin-section-tabs" aria-label={adminSection.label}>
            {adminSection.tabs.map((tab) => <Link key={tab.href} to={tab.href} aria-current={navigationMatches(tab.href, location.pathname, location.search) ? "page" : undefined}>{tab.label}</Link>)}
          </nav>}
          {children}
        </main>
      </div>
      <AccessibleDialog
        open={passwordDialogOpen}
        onOpenChange={setPasswordDialogOpen}
        title="Đổi mật khẩu"
        description="Xác minh mật khẩu hiện tại và đặt mật khẩu mới cho tài khoản."
        showTitle
        showDescription
        titleIcon={<span className="s2l-password-icon"><KeyRound size={19} aria-hidden="true" /></span>}
        className="s2l-password-dialog"
      >
        <form className="s2l-password-form cozy-form-stack" noValidate onSubmit={(event) => void changePassword(event)} aria-busy={passwordBusy}>
          <FormField label="Mật khẩu hiện tại" htmlFor="s2l-current-password" required error={wrongPassword ? "Mật khẩu hiện tại không đúng." : passwordTouched.current && !currentPassword ? "Nhập mật khẩu hiện tại." : undefined}>
            <div className="s2l-password-control">
            <input id="s2l-current-password" className="cozy-input" type={visiblePasswords[0] ? "text" : "password"} autoComplete="current-password" required value={currentPassword} onBlur={() => setPasswordTouched((value) => ({ ...value, current: true }))} onChange={(event) => { setCurrentPassword(event.target.value); setWrongPassword(false); }} />
              <button type="button" className="s2l-password-visibility" aria-label={visiblePasswords[0] ? "\u1ea8n m\u1eadt kh\u1ea9u hi\u1ec7n t\u1ea1i" : "Hi\u1ec7n m\u1eadt kh\u1ea9u hi\u1ec7n t\u1ea1i"} aria-pressed={visiblePasswords[0]} aria-controls="s2l-current-password" onClick={() => setVisiblePasswords((values) => values.map((value, index) => index === 0 ? !value : value))}>{visiblePasswords[0] ? <EyeOff size={18} aria-hidden="true" /> : <Eye size={18} aria-hidden="true" />}</button>
            </div>
          </FormField>
          <FormField label="Mật khẩu mới" htmlFor="s2l-new-password" required error={passwordTouched.next && newPassword.length < 6 ? "Mật khẩu mới cần ít nhất 6 ký tự." : undefined}>
            <div className="s2l-password-control">
            <input id="s2l-new-password" className="cozy-input" type={visiblePasswords[1] ? "text" : "password"} autoComplete="new-password" minLength={6} required value={newPassword} onBlur={() => setPasswordTouched((value) => ({ ...value, next: true }))} onChange={(event) => setNewPassword(event.target.value)} />
              <button type="button" className="s2l-password-visibility" aria-label={visiblePasswords[1] ? "\u1ea8n m\u1eadt kh\u1ea9u m\u1edbi" : "Hi\u1ec7n m\u1eadt kh\u1ea9u m\u1edbi"} aria-pressed={visiblePasswords[1]} aria-controls="s2l-new-password" onClick={() => setVisiblePasswords((values) => values.map((value, index) => index === 1 ? !value : value))}>{visiblePasswords[1] ? <EyeOff size={18} aria-hidden="true" /> : <Eye size={18} aria-hidden="true" />}</button>
            </div>
          </FormField>
          <FormField label="Xác nhận mật khẩu mới" htmlFor="s2l-confirm-password" required error={passwordTouched.confirmation && newPassword !== passwordConfirmation ? "Hai mật khẩu không trùng nhau." : undefined}>
            <div className="s2l-password-control">
            <input id="s2l-confirm-password" className="cozy-input" type={visiblePasswords[2] ? "text" : "password"} autoComplete="new-password" minLength={6} required value={passwordConfirmation} onBlur={() => setPasswordTouched((value) => ({ ...value, confirmation: true }))} onChange={(event) => setPasswordConfirmation(event.target.value)} />
              <button type="button" className="s2l-password-visibility" aria-label={visiblePasswords[2] ? "\u1ea8n m\u1eadt kh\u1ea9u x\u00e1c nh\u1eadn" : "Hi\u1ec7n m\u1eadt kh\u1ea9u x\u00e1c nh\u1eadn"} aria-pressed={visiblePasswords[2]} aria-controls="s2l-confirm-password" onClick={() => setVisiblePasswords((values) => values.map((value, index) => index === 2 ? !value : value))}>{visiblePasswords[2] ? <EyeOff size={18} aria-hidden="true" /> : <Eye size={18} aria-hidden="true" />}</button>
            </div>
          </FormField>
          {passwordMessage && (
            <Alert
              tone={passwordMessage === "Đã đổi mật khẩu." ? "success" : "danger"}
              role={passwordMessage === "Đã đổi mật khẩu." ? "status" : "alert"}
            >
              {passwordMessage}
            </Alert>
          )}
          <div className="cozy-form-actions">
            <Button type="button" variant="secondary" disabled={passwordBusy} onClick={() => setPasswordDialogOpen(false)}>
              Hủy
            </Button>
            <Button type="submit" variant="primary" loading={passwordBusy} disabled={passwordBusy}>
              {passwordBusy ? "Đang lưu…" : "Cập nhật"}
            </Button>
          </div>
        </form>
      </AccessibleDialog>
    </div>
  );
}
