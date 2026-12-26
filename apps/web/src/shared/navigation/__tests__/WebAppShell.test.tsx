import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  PLATFORM_ADMIN_NAVIGATION,
  SCHOOL_MANAGER_NAVIGATION,
  TEACHER_NAVIGATION,
  WebAppShell,
} from "../WebAppShell";
import { InboxPage } from "../../notifications/InboxPage";
import * as notificationsApi from "../../api/notificationsApi";
import { authService } from "../../../modules/school-manager/be1/services/authService";

vi.mock("../../../modules/school-manager/be1/services/authService", () => ({
  authService: {
    observe: () => () => undefined,
    changePassword: vi.fn(),
  },
}));

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

function renderPlatformShell(initialPath = "/platform/a02-platform-operations") {
  return render(
    <MemoryRouter initialEntries={[initialPath]}>
      <WebAppShell
        portal="platform"
        roleLabel="Platform Admin"
        roleSubtitle=""
        navigation={PLATFORM_ADMIN_NAVIGATION}
        loginHref="/login"
        modeLabel="Phiên đã xác minh"
        onLogout={() => undefined}
      >
        <main>Page content</main>
      </WebAppShell>
    </MemoryRouter>,
  );
}

function openPlatformAccountPopover() {
  fireEvent.click(document.querySelector(".s2l-topbar-account summary") as HTMLElement);
}

function renderRoleShell(roleLabel: string, navigation: typeof TEACHER_NAVIGATION, portal: "teacher" | "manager", initialPath: string, navStatus?: Partial<Record<string, "pending" | "done" | "failed" | undefined>>) {
  return render(
    <MemoryRouter initialEntries={[initialPath]}>
      <WebAppShell
        portal={portal}
        roleLabel={roleLabel}
        roleSubtitle={portal === "teacher" ? "Nội dung dành cho giáo viên" : "Nội dung dành cho quản lý"}
        navigation={navigation}
        navStatus={navStatus}
        loginHref="/login"
        modeLabel={portal === "teacher" ? "Phiên đã xác minh" : "Phiên đang hoạt động"}
        onLogout={() => undefined}
      >
        <main>Page content</main>
      </WebAppShell>
    </MemoryRouter>,
  );
}

describe("Platform Admin navigation", () => {
  it("lists the admin links in one plain group like the other web roles", () => {
    renderPlatformShell("/platform/accounts");
    const sidebar = screen.getByRole("navigation", { name: "Điều hướng Platform Admin" });
    expect(within(sidebar).queryAllByRole("button")).toHaveLength(0);
    expect(within(sidebar).getAllByRole("link").map((link) => link.textContent)).toEqual(["Tổng quan", "Trường học", "Tài khoản & vai trò", "Học liệu", "Tài chính & hạn mức", "Hệ thống"]);
    expect(within(sidebar).getByRole("link", { name: "Tài khoản & vai trò" }).getAttribute("aria-current")).toBe("page");
    expect(document.querySelector(".s2l-admin-section-tabs")).toBeNull();
  });

  it("opens related pages as section tabs and keeps their parent link active", () => {
    renderPlatformShell("/platform/a02-platform-operations?panel=quota");
    const sidebar = screen.getByRole("navigation", { name: "Điều hướng Platform Admin" });
    expect(within(sidebar).getByRole("link", { name: "Tài chính & hạn mức" }).getAttribute("aria-current")).toBe("page");
    const tabs = screen.getByRole("navigation", { name: "Tài chính & hạn mức" });
    expect(within(tabs).getAllByRole("link").map((link) => link.textContent)).toEqual(["Thanh toán", "Hạn mức video", "Sức chứa lớp"]);
    expect(within(tabs).getByRole("link", { name: "Hạn mức video" }).getAttribute("aria-current")).toBe("page");
  });

  it("keeps the review permission page under accounts", () => {
    renderPlatformShell("/platform/a02-platform-operations?panel=permissions");
    const sidebar = screen.getByRole("navigation", { name: "Điều hướng Platform Admin" });
    expect(within(sidebar).queryByRole("link", { name: "Phân quyền duyệt" })).toBeNull();
    expect(within(sidebar).getByRole("link", { name: "Tài khoản & vai trò" }).getAttribute("aria-current")).toBe("page");
  });

  it("uses the system email label as the settings panel breadcrumb", () => {
    renderPlatformShell("/platform/a02-platform-operations?panel=settings");
    expect(screen.getByText("Email hệ thống", { selector: 'span[aria-current="page"]' })).toBeTruthy();
  });
});

describe("cozy role shell", () => {
  it("uses the approved logo chip in all three authenticated portals", () => {
    const admin = renderPlatformShell();
    expect(screen.getByRole("img", { name: "Sketch2Life" }).getAttribute("src")).toContain("sketch2life-logo-mark-128.png");
    admin.unmount();

    const teacher = renderRoleShell("Giáo viên", TEACHER_NAVIGATION, "teacher", "/teacher/t01-lesson-workspace");
    expect(screen.getByRole("img", { name: "Sketch2Life" }).getAttribute("src")).toContain("sketch2life-logo-mark-128.png");
    teacher.unmount();

    renderRoleShell("School Manager", SCHOOL_MANAGER_NAVIGATION, "manager", "/school");
    expect(screen.getByRole("img", { name: "Sketch2Life" }).getAttribute("src")).toContain("sketch2life-logo-mark-128.png");
  });

  it("lists the six Teacher links in one plain group and keeps related pages under their parent", () => {
    renderRoleShell("Giáo viên", TEACHER_NAVIGATION, "teacher", "/teacher/t12-activities");
    const sidebar = screen.getByRole("navigation", { name: "Điều hướng Giáo viên" });
    expect(within(sidebar).queryAllByRole("button")).toHaveLength(0);
    expect(within(sidebar).getAllByRole("link").map((link) => link.textContent)).toEqual(["Tổng quan", "Giáo án", "Danh mục hình vẽ", "Phản hồi giáo án", "Lớp được phân công", "Buổi dạy"]);
    expect(within(sidebar).getByRole("link", { name: "Giáo án" }).getAttribute("aria-current")).toBe("page");
    expect(screen.getByText("Hoạt động", { selector: '[aria-current="page"]' })).toBeTruthy();
  });

  it("highlights Buổi dạy on the session history page", () => {
    renderRoleShell("Giáo viên", TEACHER_NAVIGATION, "teacher", "/teacher/t09-history");
    expect(screen.getByRole("link", { name: "Buổi dạy" }).getAttribute("aria-current")).toBe("page");
  });

  it("keeps teacher account actions in one top menu and manager/admin actions in the top menu", () => {
    const teacher = renderRoleShell("Giáo viên", TEACHER_NAVIGATION, "teacher", "/teacher/t01-lesson-workspace");
    expect(screen.queryByText("Nội dung dành cho giáo viên")).toBeNull();
    expect(screen.queryByText("Quyền được kiểm tra theo phiên")).toBeNull();
    expect(document.querySelector(".s2l-mode-chip")).toBeNull();
    expect(document.querySelector(".s2l-sidebar-bottom")).toBeNull();
    expect(document.querySelectorAll(".s2l-topbar-account")).toHaveLength(1);
    expect(document.querySelector(".s2l-account-button")).toBeNull();
    fireEvent.click(screen.getByLabelText("Mở tài khoản giáo viên"));
    expect(document.querySelector(".s2l-account-session")?.textContent).toBe("Phiên đã xác minh");
    expect(screen.getByRole("link", { name: "Thông tin tài khoản" }).getAttribute("href")).toBe("/teacher/t11-profile");
    expect(screen.getByRole("button", { name: "Đổi mật khẩu" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Đăng xuất" })).toBeTruthy();
    expect(screen.getByRole("group", { name: "Giao diện" })).toBeTruthy();
    teacher.unmount();

    const manager = renderRoleShell("Quản lý trường", SCHOOL_MANAGER_NAVIGATION, "manager", "/school");
    expect(screen.queryByText("Nội dung dành cho quản lý")).toBeNull();
    expect(screen.queryByText("Quyền được kiểm tra theo phiên")).toBeNull();
    expect(document.querySelector(".s2l-mode-chip")).toBeNull();
    expect(document.querySelector(".s2l-brand-wordmark")?.textContent).toBe("Sketch2LifeQuản lý trường");
    expect(document.querySelector(".s2l-sidebar-bottom")).toBeNull();
    fireEvent.click(screen.getByLabelText("Mở tài khoản quản lý trường"));
    expect(document.querySelector(".s2l-account-session")?.textContent).toBe("Phiên đang hoạt động");
    expect(screen.getByRole("link", { name: "Thông tin tài khoản" }).getAttribute("href")).toBe("/school/account");
    expect(screen.getByRole("button", { name: "Đổi mật khẩu" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Đăng xuất" })).toBeTruthy();
    expect(screen.getByRole("group", { name: "Giao diện" })).toBeTruthy();
    manager.unmount();

    renderPlatformShell();
    expect(document.querySelector(".s2l-brand-wordmark")?.textContent).toBe("Sketch2LifePlatform Admin");
    expect(document.querySelector(".s2l-sidebar-bottom")).toBeNull();
    openPlatformAccountPopover();
    const adminMenu = document.querySelector(".s2l-topbar-popover") as HTMLElement;
    expect(within(adminMenu).getByText("Phiên đã xác minh")).toBeTruthy();
    expect(within(adminMenu).getByRole("button", { name: "Đổi mật khẩu" })).toBeTruthy();
    expect(within(adminMenu).getByRole("button", { name: "Đăng xuất" })).toBeTruthy();
    expect(within(adminMenu).getByRole("group", { name: "Giao diện" })).toBeTruthy();
  });

  it("shows read-only Admin account details", () => {
    vi.spyOn(authService, "observe").mockImplementation((callback) => {
      callback({ displayName: "Anh Khoa", email: "admin@example.com" } as never);
      return () => undefined;
    });
    renderPlatformShell();
    openPlatformAccountPopover();

    const popover = document.querySelector(".s2l-topbar-popover") as HTMLElement;
    expect(within(popover).getByText("Anh Khoa")).toBeTruthy();
    expect(within(popover).getByText("ad***@example.com")).toBeTruthy();
    expect(within(popover).getByText("Quản trị viên")).toBeTruthy();
    expect(within(popover).queryByRole("link", { name: "Cài đặt tài khoản" })).toBeNull();
  });

  it("shows the Admin fallback name only once when no display name is available", () => {
    renderPlatformShell();
    openPlatformAccountPopover();

    const popover = document.querySelector(".s2l-topbar-popover") as HTMLElement;
    expect(within(popover).getAllByText("Quản trị viên")).toHaveLength(1);
    expect(within(popover).getByText("Tài khoản của tôi")).toBeTruthy();
  });

  it("removes account settings links from all three roles", () => {
    const teacher = renderRoleShell("Giáo viên", TEACHER_NAVIGATION, "teacher", "/teacher/t01-lesson-workspace");
    expect(screen.queryByRole("link", { name: "Cài đặt" })).toBeNull();
    expect(screen.queryByRole("link", { name: "Cài đặt tài khoản" })).toBeNull();
    teacher.unmount();

    const manager = renderRoleShell("Quản lý trường", SCHOOL_MANAGER_NAVIGATION, "manager", "/school/account");
    expect(document.querySelector('.s2l-sidebar a[href="/school/account"]')).toBeNull();
    fireEvent.click(screen.getByLabelText("Mở tài khoản quản lý trường"));
    expect(screen.getByRole("link", { name: "Thông tin tài khoản" })).toBeTruthy();
    expect(screen.queryByRole("link", { name: "Cài đặt" })).toBeNull();
    expect(screen.queryByRole("link", { name: "Cài đặt tài khoản" })).toBeNull();
    manager.unmount();

    renderPlatformShell();
    openPlatformAccountPopover();
    expect(screen.queryByRole("link", { name: "Cài đặt tài khoản" })).toBeNull();
    expect(screen.queryByRole("link", { name: "Cài đặt" })).toBeNull();
  });

  it("gives every menu item of a role its own icon", () => {
    for (const groups of [TEACHER_NAVIGATION, SCHOOL_MANAGER_NAVIGATION, PLATFORM_ADMIN_NAVIGATION]) {
      const icons = groups.flatMap((group) => group.items.map((item) => item.icon));
      expect(new Set(icons).size).toBe(icons.length);
    }
  });

  it("shows the Teacher SVG catalog as an available learning resource", () => {
    const catalog = TEACHER_NAVIGATION.flatMap((group) => group.items).find((item) => item.href === "/teacher/svg-catalog");
    expect(catalog?.label).toBe("Danh mục hình vẽ");
    expect(catalog?.state).toBe("available");
  });

  it("keeps the requested Teacher navigation order with AI help inside the lesson entry", () => {
    expect(TEACHER_NAVIGATION.map((group) => group.label)).toEqual([""]);
    expect(TEACHER_NAVIGATION[0].items.map((item) => item.label)).toEqual(["Tổng quan", "Giáo án", "Danh mục hình vẽ", "Phản hồi giáo án", "Lớp được phân công", "Buổi dạy"]);
    expect(TEACHER_NAVIGATION.flatMap((group) => group.items).some((item) => item.href === "/teacher/t13-ai-lesson-workflow")).toBe(false);
    expect(TEACHER_NAVIGATION.flatMap((group) => group.items).some((item) => item.href === "/teacher/t02-presentation")).toBe(false);
  });

  it("lists the Teacher, School Manager, and Platform Admin additions as available", () => {
    const entries = [TEACHER_NAVIGATION, SCHOOL_MANAGER_NAVIGATION, PLATFORM_ADMIN_NAVIGATION].flatMap((groups) => groups.flatMap((group) => group.items));
    for (const expected of [
      { href: "/teacher/t14-feedback", label: "Phản hồi giáo án" },
      { href: "/school/data-requests", label: "Yêu cầu dữ liệu" },
      { href: "/school/account", label: "Thông tin tài khoản" },
      { href: "/platform/a02-platform-operations?panel=svgcatalog", label: "Danh mục hình vẽ" },
      { href: "/platform/a02-platform-operations?panel=settings", label: "Email hệ thống" },
    ]) {
      expect(entries.find((item) => item.href === expected.href)).toMatchObject({ ...expected, state: "available" });
    }
  });

  it("renders the School Manager breadcrumb and keeps its active group expanded", () => {
    renderRoleShell("School Manager", SCHOOL_MANAGER_NAVIGATION, "manager", "/school");
    expect(screen.getByRole("link", { name: "Không gian quản lý" }).getAttribute("href")).toBe("/school");
    expect(screen.getByRole("button", { name: "Nhà trường" }).getAttribute("aria-expanded")).toBe("true");
  });

  it("shows the active Teacher page title in breadcrumb even with query parameters", () => {
    renderRoleShell("Giáo viên", TEACHER_NAVIGATION, "teacher", "/teacher/t02-presentation?occurrence=occ-1");
    expect(screen.getByRole("link", { name: "Không gian giáo viên" }).getAttribute("href")).toBe("/teacher/t01-lesson-workspace");
    expect(screen.getByText("Trình bày giáo án", { selector: '[aria-current="page"]' })).toBeTruthy();
  });
});

describe("Teacher AI navigation status", () => {
  it.each([
    ["pending", "Đang xử lý yêu cầu AI", "lucide-loader-circle"],
    ["done", "Yêu cầu AI đã xong", "lucide-check"],
    ["failed", "Yêu cầu AI chưa thành công", "lucide-triangle-alert"],
  ] as const)("shows the %s icon, accessible label, title and live announcement", (status, label, iconClass) => {
    renderRoleShell("Giáo viên", TEACHER_NAVIGATION, "teacher", "/teacher/t01-lesson-workspace", {
      "/teacher/t02-lesson-authoring": status,
    });
    const link = screen.getByRole("link", { name: "Giáo án " + label });
    expect(link.getAttribute("title")).toBe(label);
    expect(link.querySelector(".s2l-nav-ai-status")?.getAttribute("aria-hidden")).toBe("true");
    const statusIcon = link.querySelector(".s2l-nav-ai-status svg");
    expect(statusIcon?.getAttribute("aria-hidden")).toBe("true");
    expect(statusIcon?.getAttribute("class")).toContain(iconClass);
    expect(screen.getByRole("status").textContent).toContain("Giáo án: " + label);
  });

  it("keeps the link name unchanged when no status is supplied", () => {
    renderRoleShell("Giáo viên", TEACHER_NAVIGATION, "teacher", "/teacher/t01-lesson-workspace");
    const link = screen.getByRole("link", { name: "Giáo án" });
    expect(link.getAttribute("title")).toBeNull();
    expect(link.querySelector(".s2l-visually-hidden")).toBeNull();
  });

  it("keeps the live region available with the closed phone menu", () => {
    renderRoleShell("Giáo viên", TEACHER_NAVIGATION, "teacher", "/teacher/t09-history", {
      "/teacher/t02-lesson-authoring": "failed",
    });
    const liveRegion = document.querySelector('[role="status"][aria-live="polite"]');
    expect(liveRegion?.textContent).toContain("Giáo án: Yêu cầu AI chưa thành công");
    expect(liveRegion?.closest("aside")).toBeNull();
    expect(screen.getByRole("button", { name: "Mở điều hướng" }).getAttribute("aria-expanded")).toBe("false");
  });
});


describe("inbox navigation badge", () => {
  it("marks the SVG catalog tab inside the seven-link manager menu", () => {
    renderRoleShell("Quản lý trường", SCHOOL_MANAGER_NAVIGATION, "manager", "/school/svg-catalog");
    const sidebar = screen.getByRole("navigation", { name: "Điều hướng Quản lý trường" });
    expect(within(sidebar).getAllByRole("link")).toHaveLength(7);
    expect(within(sidebar).getByRole("link", { name: "Học liệu" }).getAttribute("aria-current")).toBe("page");
    const tabs = screen.getByRole("navigation", { name: "Học liệu" });
    expect(within(tabs).getByRole("link", { name: "Danh mục SVG" }).getAttribute("aria-current")).toBe("page");
    expect(SCHOOL_MANAGER_NAVIGATION.flatMap((group) => group.items).find((item) => item.href === "/school/svg-catalog")).toMatchObject({ label: "Danh mục SVG", state: "available" });
  });
  it("moves manager inbox to the topbar and groups related routes", async () => {
    vi.spyOn(notificationsApi, "listNotifications").mockResolvedValue({ contract: "NotificationPageV1", items: [], next_cursor: null, unread_count: 3 });
    renderRoleShell("Quản lý trường", SCHOOL_MANAGER_NAVIGATION, "manager", "/school/teacher-assignments");
    const inbox = await screen.findByRole("link", { name: "Hộp thư, 3 thông báo chưa đọc" });
    expect(inbox.closest("header")).toBeTruthy();
    expect(inbox.querySelector(".s2l-nav-unread")?.textContent).toBe("3");
    const sidebar = screen.getByRole("navigation", { name: "Điều hướng Quản lý trường" });
    expect(within(sidebar).getAllByRole("link")).toHaveLength(7);
    expect(within(sidebar).getByRole("link", { name: "Giáo viên" }).getAttribute("aria-current")).toBe("page");
    const tabs = screen.getByRole("navigation", { name: "Giáo viên" });
    expect(within(tabs).getByRole("link", { name: "Phân công lớp" }).getAttribute("aria-current")).toBe("page");
    expect(within(tabs).getByRole("link", { name: "Danh sách giáo viên" }).getAttribute("href")).toBe("/school/teacher-directory");
  });

  it("shows the Teacher inbox badge on the top bar bell", async () => {
    vi.spyOn(notificationsApi, "listNotifications").mockResolvedValue({ contract: "NotificationPageV1", items: [], next_cursor: null, unread_count: 3 });
    renderRoleShell("Role", TEACHER_NAVIGATION, "teacher", "/teacher/t01-lesson-workspace");
    const bell = await screen.findByRole("link", { name: "Hộp thư, 3 thông báo chưa đọc" });
    expect(bell.closest("header")).toBeTruthy();
    expect(bell.getAttribute("href")).toBe("/teacher/t10-inbox");
    expect(bell.querySelector(".s2l-nav-unread")?.textContent).toBe("3");
  });

  it("caps the visible and accessible count at 99+", async () => {
    vi.spyOn(notificationsApi, "listNotifications").mockResolvedValue({ contract: "NotificationPageV1", items: [], next_cursor: null, unread_count: 105 });
    renderRoleShell("Role", TEACHER_NAVIGATION, "teacher", "/teacher/t10-inbox");
    const link = await screen.findByRole("link", { name: "Hộp thư, hơn 99 thông báo chưa đọc" });
    expect(link.querySelector(".s2l-nav-unread")?.textContent).toBe("99+");
  });

  it("refreshes the badge after an inbox item is marked read", async () => {
    const item: notificationsApi.NotificationItem = { contract: "NotificationV1", inbox_item_id: "one", notification_type: "CLASS_ARCHIVED", template_version: 1, safe_parameters: {}, created_at: "2026-11-20T10:00:00Z", read_at: null, expires_at: null };
    let count = 1;
    vi.spyOn(notificationsApi, "listNotifications").mockImplementation(async (options) => ({ contract: "NotificationPageV1", items: options?.limit === 1 ? [] : [item], next_cursor: null, unread_count: count }));
    vi.spyOn(notificationsApi, "markNotificationRead").mockImplementation(async () => { count = 0; return { ...item, read_at: "2026-11-20T12:00:00Z" }; });
    render(<MemoryRouter initialEntries={["/teacher/t10-inbox"]}><WebAppShell portal="teacher" roleLabel="Teacher" navigation={TEACHER_NAVIGATION} loginHref="/login" modeLabel="" onLogout={() => undefined}><InboxPage /></WebAppShell></MemoryRouter>);
    expect(await screen.findByRole("link", { name: "H\u1ed9p th\u01b0, 1 th\u00f4ng b\u00e1o ch\u01b0a \u0111\u1ecdc" })).toBeTruthy();
    fireEvent.click(await screen.findByRole("button", { name: "Th\u00f4ng b\u00e1o m\u1edbi: \u0111\u00e1nh d\u1ea5u \u0111\u00e3 \u0111\u1ecdc" }));
    expect(await screen.findByRole("link", { name: "H\u1ed9p th\u01b0" })).toBeTruthy();
  });

  it("does not fetch for the admin menu", () => {
    const list = vi.spyOn(notificationsApi, "listNotifications");
    renderPlatformShell();
    expect(list).not.toHaveBeenCalled();
  });
});

it("validates password fields and identifies an incorrect current password", async () => {
  vi.mocked(authService.changePassword).mockRejectedValueOnce({ code: "auth/wrong-password" });
  renderPlatformShell();
  openPlatformAccountPopover();
  fireEvent.click(screen.getByRole("button", { name: "Đổi mật khẩu" }));
  const current = screen.getByLabelText("Mật khẩu hiện tại");
  const next = screen.getByLabelText("Mật khẩu mới");
  const confirmation = screen.getByLabelText("Xác nhận mật khẩu mới");
  fireEvent.change(current, { target: { value: "old-secret" } });
  fireEvent.change(next, { target: { value: "short" } });
  fireEvent.change(confirmation, { target: { value: "different" } });
  fireEvent.submit(next.closest("form")!);
  expect(screen.getByText("Mật khẩu mới cần ít nhất 6 ký tự.")).toBeTruthy();
  expect(screen.getByText("Hai mật khẩu không trùng nhau.")).toBeTruthy();
  expect(document.activeElement).toBe(next);
  fireEvent.change(next, { target: { value: "new-secret" } });
  fireEvent.change(confirmation, { target: { value: "new-secret" } });
  expect(screen.queryByText("Hai mật khẩu không trùng nhau.")).toBeNull();
  fireEvent.submit(next.closest("form")!);
  expect(await screen.findByText("Mật khẩu hiện tại không đúng.")).toBeTruthy();
  expect(screen.getByText("Không thể đổi mật khẩu. Kiểm tra mật khẩu hiện tại rồi thử lại.")).toBeTruthy();
  expect(document.activeElement).toBe(current);
  fireEvent.change(current, { target: { value: "other-secret" } });
  expect(screen.queryByText("Mật khẩu hiện tại không đúng.")).toBeNull();
});
