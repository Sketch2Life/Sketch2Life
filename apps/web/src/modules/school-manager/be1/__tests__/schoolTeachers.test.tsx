import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { SchoolTeachersPage } from "../pages/SchoolTeachersPage";
const mocks = vi.hoisted(() => ({ request: vi.fn() }));
vi.mock("../services/be1Client", async (original) => ({ ...await original<typeof import("../services/be1Client")>(), adminBe1Request: mocks.request, adminOrganizationId: () => "school-1" }));
vi.mock("../pages/TeacherInvitationsPanel", () => ({ TeacherInvitationsPanel: ({ onInvited }: { onInvited: () => void }) => <button onClick={onInvited}>Hoàn tất lời mời</button> }));
afterEach(() => { cleanup(); vi.clearAllMocks(); });
const teacher = { account_ref: "teacher-1", display_name: "Cô Mai", email_masked: "m…@example.test", state: "active", classes: [{ class_id: "class-1", display_name: "Lớp Mầm" }] };
const show = () => render(<MemoryRouter><SchoolTeachersPage /></MemoryRouter>);
describe("School teacher directory", () => {
  it("shows school teachers and paginates without duplicate accounts", async () => {
    mocks.request.mockResolvedValueOnce({ items: [teacher], next_cursor: "teacher-1" }).mockResolvedValueOnce({ items: [teacher, { ...teacher, account_ref: "teacher-2", display_name: "Cô Lan", state: "pending_verification", classes: [] }], next_cursor: null });
    show();
    expect(await screen.findByText("Lớp Mầm")).toBeTruthy();
    expect(mocks.request.mock.calls[0][0]).toContain("/organizations/school-1/teachers?limit=25");
    fireEvent.click(screen.getByRole("button", { name: "Tải thêm giáo viên" }));
    expect(await screen.findByText("Cô Lan")).toBeTruthy();
    expect(screen.getAllByText("Cô Mai")).toHaveLength(1);
    expect(screen.getByText("Chờ xác minh")).toBeTruthy();
    expect(mocks.request.mock.calls[1][0]).toContain("cursor=teacher-1");
  });
  it("refreshes membership after an invitation succeeds", async () => {
    mocks.request.mockResolvedValueOnce({ items: [], next_cursor: null }).mockResolvedValueOnce({ items: [teacher], next_cursor: null });
    show();
    expect(await screen.findByText(/Chưa có giáo viên trong trường/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Hoàn tất lời mời" }));
    expect(await screen.findByText("Cô Mai")).toBeTruthy();
  });
  it("keeps failed loading distinct from an empty school", async () => {
    mocks.request.mockRejectedValue(new Error("provider secret"));
    show();
    expect(await screen.findByRole("alert")).toHaveProperty("textContent", "Không tải được danh sách giáo viên. Hãy thử tải lại.");
    expect(screen.queryByText(/Chưa có giáo viên trong trường/)).toBeNull();
    expect(screen.queryByText("provider secret")).toBeNull();
  });
});
