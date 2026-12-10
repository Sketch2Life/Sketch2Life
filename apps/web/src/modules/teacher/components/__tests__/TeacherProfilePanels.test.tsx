import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { BackendApiError } from "../../../../shared/api/backendApi";
import { teacherProfileApi } from "../../../../shared/api/teacherProfileApi";
import { OccurrenceApiError } from "../../../../shared/api/teacherHttp";
import { TeacherProfileInterestsFact, TeacherProfilePanels } from "../TeacherProfilePanels";

vi.mock("../../../../shared/api/teacherProfileApi", () => ({
  teacherProfileApi: {
    listProfileRevisions: vi.fn(),
    getProfileRevision: vi.fn(),
    editProfile: vi.fn(),
  },
}));

const api = vi.mocked(teacherProfileApi);
const revision = (
  revisionNo = 2,
  displayName = "Synthetic Sample",
  ageMonths = 60,
  interests = ["Building"],
) => ({
  contract: "Be1ProfileRevisionV1" as const,
  child_id: "child-1",
  profile_revision_id: `rev-${revisionNo}`,
  revision_no: revisionNo,
  display_name: displayName,
  age_months: ageMonths,
  age_band: { band_version: 1, band_code: "AGE_36_71" as const },
  structured_interests: interests,
  revision_hash: `hash-${revisionNo}`,
  created_at: "2026-11-24T09:00:00Z",
});
const revisionPage = (item = revision(), nextCursor: string | null = null) => ({
  contract: "Be1ProfileRevisionPageV1" as const,
  items: [item],
  next_cursor: nextCursor,
});
const editResult = { contract: "Be1ProfileEditResultV1" as const, child_id: "child-1", profile_revision_id: "rev-3", revision_no: 3, revision_hash: "hash-3" };

function renderPanels(onProfileSaved = vi.fn()) {
  return {
    onProfileSaved,
    ...render(<TeacherProfilePanels organizationId="org-1" classId="class-1" childId="child-1" canEdit onProfileSaved={onProfileSaved} />),
  };
}

beforeEach(() => {
  api.listProfileRevisions.mockReset();
  api.getProfileRevision.mockReset();
  api.editProfile.mockReset();
  api.listProfileRevisions.mockResolvedValue(revisionPage());
  api.getProfileRevision.mockResolvedValue(revision());
  api.editProfile.mockResolvedValue(editResult);
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("Teacher profile revision panel", () => {
  it("shows interests without repeating the age band", async () => {
    render(<TeacherProfileInterestsFact organizationId="org-1" classId="class-1" childId="child-1" />);
    expect(await screen.findByText("Building")).toBeTruthy();
    expect(screen.queryByText(/Nhóm tuổi/)).toBeNull();
  });

  it("loads history only after open, shows no author, and pages on demand", async () => {
    const newest = revision(2);
    api.listProfileRevisions
      .mockResolvedValueOnce({ ...revisionPage(newest), items: [{ ...newest, author: "Never rendered" } as never, revision(1, "Synthetic Earlier")], next_cursor: "opaque /+?=cursor" })
      .mockResolvedValueOnce(revisionPage(revision(3, "Synthetic New")));
    renderPanels();
    expect(api.listProfileRevisions).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Lịch sử hồ sơ" }));
    expect(await screen.findByText("Phiên bản 2")).toBeTruthy();
    const newestCard = document.querySelectorAll(".teacher-profile-revision")[0];
    expect(newestCard?.textContent).toContain("60 tháng · 36–71 tháng");
    expect(newestCard?.textContent).toContain("Sở thích: Building");
    expect(newestCard?.textContent).toContain("Thời điểm:");
    expect(Array.from(document.querySelectorAll(".teacher-profile-revision h4")).map((item) => item.textContent)).toEqual(["Phiên bản 2", "Phiên bản 1"]);
    expect(screen.queryByText("Never rendered")).toBeNull();
    expect(api.listProfileRevisions).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "Tải thêm" }));
    expect(await screen.findByText("Phiên bản 3")).toBeTruthy();
    expect(api.listProfileRevisions).toHaveBeenNthCalledWith(2, "org-1", "class-1", "child-1", "opaque /+?=cursor");
  });

  it("sends only changed fields with the head revision and refreshes both views", async () => {
    const { onProfileSaved } = renderPanels();
    fireEvent.click(screen.getByRole("button", { name: "Lịch sử hồ sơ" }));
    await screen.findByText("Phiên bản 2");
    fireEvent.click(screen.getByRole("button", { name: "Sửa hồ sơ" }));
    fireEvent.change(screen.getByLabelText("Tuổi (tháng)"), { target: { value: "72" } });
    fireEvent.click(screen.getByRole("button", { name: "Lưu thay đổi" }));
    await waitFor(() => expect(api.editProfile).toHaveBeenCalledTimes(1));
    expect(api.editProfile).toHaveBeenCalledWith("org-1", "class-1", "child-1", { expected_revision: 2, age_months: 72 }, expect.stringMatching(/^[\x21-\x7E]{1,128}$/));
    expect(onProfileSaved).toHaveBeenCalledTimes(1);
    await waitFor(() => expect(api.listProfileRevisions).toHaveBeenCalledTimes(2));
  });

  it("reuses a key for a retry and creates a new key after the form changes", async () => {
    api.editProfile
      .mockRejectedValueOnce(new BackendApiError("private server message", "PROVIDER_UNAVAILABLE", 503))
      .mockRejectedValueOnce(new BackendApiError("private server message", "PROVIDER_UNAVAILABLE", 503))
      .mockResolvedValueOnce(editResult);
    renderPanels();
    fireEvent.click(screen.getByRole("button", { name: "Lịch sử hồ sơ" }));
    await screen.findByText("Phiên bản 2");
    fireEvent.click(screen.getByRole("button", { name: "Sửa hồ sơ" }));
    fireEvent.change(screen.getByLabelText("Tuổi (tháng)"), { target: { value: "72" } });
    fireEvent.click(screen.getByRole("button", { name: "Lưu thay đổi" }));
    expect(await screen.findByText("Chưa thể hoàn tất thao tác lúc này. Hãy thử lại sau.")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Thử lại cùng yêu cầu" }));
    await waitFor(() => expect(api.editProfile).toHaveBeenCalledTimes(2));
    const firstKey = api.editProfile.mock.calls[0][4];
    const retryKey = api.editProfile.mock.calls[1][4];
    expect(retryKey).toBe(firstKey);
    fireEvent.change(screen.getByLabelText("Tuổi (tháng)"), { target: { value: "84" } });
    fireEvent.click(screen.getByRole("button", { name: "Lưu thay đổi" }));
    await waitFor(() => expect(api.editProfile).toHaveBeenCalledTimes(3));
    expect(api.editProfile.mock.calls[2][4]).not.toBe(firstKey);
  });

  it("reloads the head after a stale edit and asks for review", async () => {
    api.listProfileRevisions
      .mockResolvedValueOnce(revisionPage(revision(2)))
      .mockResolvedValueOnce(revisionPage(revision(3, "Synthetic Updated", 72, ["Blocks"])));
    api.editProfile.mockRejectedValueOnce(new BackendApiError("private server message", "STALE_REVISION", 409));
    renderPanels();
    fireEvent.click(screen.getByRole("button", { name: "Lịch sử hồ sơ" }));
    await screen.findByText("Phiên bản 2");
    fireEvent.click(screen.getByRole("button", { name: "Sửa hồ sơ" }));
    fireEvent.change(screen.getByLabelText("Tuổi (tháng)"), { target: { value: "84" } });
    fireEvent.click(screen.getByRole("button", { name: "Lưu thay đổi" }));
    expect(await screen.findByText("Thông tin đã thay đổi. Đã tải bản mới nhất; hãy kiểm tra lại trước khi lưu.")).toBeTruthy();
    expect((screen.getByLabelText("Tên hiển thị") as HTMLInputElement).value).toBe("Updated");
    expect(screen.queryByText("private server message")).toBeNull();
  });

  it("offers the parent's shared interests and keeps the synthetic marker on a renamed profile", async () => {
    vi.spyOn(teacherProfileApi, "listProfileRevisions").mockResolvedValue(revisionPage(revision(2, "Synthetic Sample", 60, [])));
    const edit = vi.spyOn(teacherProfileApi, "editProfile").mockResolvedValue(undefined as never);
    render(<TeacherProfilePanels organizationId="org" classId="k1" childId="a" canEdit onProfileSaved={vi.fn()} parentInterests="động vật" />);
    fireEvent.click(screen.getByRole("button", { name: "Lịch sử hồ sơ" }));
    fireEvent.click(await screen.findByRole("button", { name: "Sửa hồ sơ" }));
    fireEvent.change(screen.getByLabelText("Tên hiển thị"), { target: { value: "Renamed" } });
    fireEvent.click(screen.getByRole("button", { name: "Thêm vào sở thích" }));
    expect(screen.getByRole("button", { name: "Đã thêm" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Lưu thay đổi" }));
    await waitFor(() => expect(edit).toHaveBeenCalled());
    expect(edit.mock.calls[0][3]).toEqual({ expected_revision: 2, display_name: "Synthetic Renamed", structured_interests: ["động vật"] });
  });

  it("maps diagnosis field errors without echoing text", async () => {
    api.editProfile.mockRejectedValueOnce(new OccurrenceApiError(
      "private server message",
      "INVALID_REQUEST",
      400,
      "request-1",
      [{ field: "structured_interests.0", code: "DIAGNOSIS_LIKE" }],
    ));
    renderPanels();
    fireEvent.click(screen.getByRole("button", { name: "Lịch sử hồ sơ" }));
    await screen.findByText("Phiên bản 2");
    fireEvent.click(screen.getByRole("button", { name: "Sửa hồ sơ" }));
    fireEvent.change(screen.getByLabelText("Sở thích"), { target: { value: "fixture stem" } });
    fireEvent.click(screen.getByRole("button", { name: "Thêm sở thích" }));
    fireEvent.click(screen.getByRole("button", { name: "Lưu thay đổi" }));
    expect(await screen.findByText("Sở thích không nên nêu chẩn đoán.")).toBeTruthy();
    expect(screen.queryByText("private server message")).toBeNull();
  });

  it.each([
    [404, "RESOURCE_NOT_FOUND", "Không tìm thấy nội dung hoặc bạn không có quyền truy cập. Hãy làm mới danh sách."],
    [409, "CONSENT_NOT_EFFECTIVE", "Hồ sơ hiện chưa khả dụng để chỉnh sửa."],
    [409, "INVALID_STATE_TRANSITION", "Lớp tạm ngưng chỉ đọc, mọi dữ liệu vẫn được giữ."],
    [503, "PROVIDER_UNAVAILABLE", "Chưa thể hoàn tất thao tác lúc này. Hãy thử lại sau."],
  ])("uses safe profile copy for status %s", async (status, code, safeText) => {
    api.editProfile.mockRejectedValueOnce(new BackendApiError("private server message", code, status));
    renderPanels();
    fireEvent.click(screen.getByRole("button", { name: "Lịch sử hồ sơ" }));
    await screen.findByText("Phiên bản 2");
    fireEvent.click(screen.getByRole("button", { name: "Sửa hồ sơ" }));
    fireEvent.change(screen.getByLabelText("Tuổi (tháng)"), { target: { value: "72" } });
    fireEvent.click(screen.getByRole("button", { name: "Lưu thay đổi" }));
    expect(await screen.findByText(safeText)).toBeTruthy();
    expect(screen.queryByText("private server message")).toBeNull();
  });
});

describe("Teacher profile panel actions", () => {
  it("offers the profile history only (FEAT-116)", () => {
    renderPanels();
    expect(screen.getAllByRole("button").map((button) => button.textContent)).toEqual(["Lịch sử hồ sơ"]);
  });
});
