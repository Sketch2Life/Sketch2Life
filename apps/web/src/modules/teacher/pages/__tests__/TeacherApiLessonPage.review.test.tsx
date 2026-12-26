import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, useLocation } from "react-router-dom";
import { PortalSessionProvider } from "../../../../shared/auth/PortalSessionContext";
import { BackendApiError, backendApi, type AccessGrant, type TeacherLessonDetail } from "../../../../shared/api/backendApi";
import { TeacherApiLessonPage } from "../TeacherApiLessonPage";
import { clearAiWorkflowSession } from "../../services/aiWorkflowSession";

const mocks = vi.hoisted(() => ({ listLessonVersions: vi.fn(), getLessonVersion: vi.fn() }));

vi.mock("../../../../shared/api/teacherLessonLibraryApi", async () => ({
  ...(await vi.importActual("../../../../shared/api/teacherLessonLibraryApi")),
  listLessonVersions: mocks.listLessonVersions,
  getLessonVersion: mocks.getLessonVersion,
}));

vi.mock("../../../../shared/api/teacherSvgCatalogApi", async () => ({
  ...(await vi.importActual("../../../../shared/api/teacherSvgCatalogApi")),
  listSvgCatalogAssets: vi.fn(async () => ({ items: [], total: 0 })),
  getSvgCatalogAsset: vi.fn(),
}));

vi.mock("../../../../shared/api/teacherLessonIllustrationApi", () => ({
  teacherLessonIllustrationApi: { upload: vi.fn(), image: vi.fn() },
}));

const LESSON_ID = "8f1c2b7e-0000-4000-8000-000000000116";
const PAGE = "/teacher/t02-lesson-authoring";

function makeDetail(reviewState: string, returnReason?: string | null): TeacherLessonDetail {
  return {
    contract: "LessonDetailV1",
    lesson_id: LESSON_ID,
    organization_id: "org-test",
    owner_kind: "ORGANIZATION",
    created_by: "teacher-1",
    state: "ACTIVE",
    visibility: "PRIVATE",
    moderation_state: "VISIBLE",
    current_version: {
      contract: "LessonVersionV1",
      lesson_id: LESSON_ID,
      version_id: "lesson-v1",
      version_no: 1,
      review_state: reviewState,
      structured_content_hash: "a".repeat(64),
      source_document_revision_id: null,
      authored_principal_ref: "teacher-1",
      created_at: "2026-12-08T00:00:00Z",
      content: {
        locale: "vi-VN",
        title: "Bài quả táo",
        topic: "Trái cây",
        target_age_band_ref: "age-36-71-months-v1",
        target_age_band_version: 1,
        objectives: ["Gọi tên quả táo"],
        drawing_subject: "Quả táo",
        drawing_steps_text: "Vẽ hình tròn",
        subject_learning_notes: "Táo có màu đỏ",
        script_direction: null,
        script_following_allowed: false,
        activities: [],
      },
      ...(returnReason === undefined ? {} : { review_decision_reason: returnReason }),
    },
    revision: 1,
    created_at: "2026-12-08T00:00:00Z",
    updated_at: "2026-12-08T00:00:00Z",
  } as unknown as TeacherLessonDetail;
}

function lessonPage(reviewState: string) {
  return {
    contract: "LessonPageV1",
    items: [{ contract: "LessonSummaryV1", lesson_id: LESSON_ID, title: "Bài quả táo", topic: "Trái cây", current_version_no: 1, review_state: reviewState, visibility: "PRIVATE", activity_count: 0, updated_at: "2026-12-08T00:00:00Z" }],
    next_cursor: null,
  } as unknown as Awaited<ReturnType<typeof backendApi.lessons>>;
}

function versionPage(reviewState: string) {
  return {
    contract: "LessonVersionPageV1",
    lesson_id: LESSON_ID,
    items: [{ contract: "LessonVersionSummaryV1", version_id: "lesson-v1", version_no: 1, review_state: reviewState, structured_content_hash: "a".repeat(64), source_document_revision_id: null, authored_principal_ref: "teacher-1", created_at: "2026-12-08T00:00:00Z" }],
    next_cursor: null,
  };
}

const pendingGrant = { contract: "LessonAccessGrantV1", access_grant_id: "grant-2", lesson_id: LESSON_ID, version_id: "lesson-v1", audience_kind: "PUBLIC", audience_ref: null, capability: "VIEW", state: "PENDING_REVIEW", granted_by: "teacher-1", approved_by: null, approved_at: null, expires_at: null, revoked_at: null, revision: 1 } as AccessGrant;

function LocationProbe() {
  const location = useLocation();
  return <output data-testid="address">{location.pathname + location.search}</output>;
}

function renderAt(entry: string) {
  return render(<MemoryRouter initialEntries={[entry]}><PortalSessionProvider><TeacherApiLessonPage /><LocationProbe /></PortalSessionProvider></MemoryRouter>);
}

const address = () => screen.getByTestId("address").textContent;
const headerChips = () => within(document.querySelector(".teacher-lesson-editor-title") as HTMLElement);
const never = <T,>() => new Promise<T>(() => undefined);

async function openReturnedLesson() {
  renderAt(`${PAGE}?lesson=${LESSON_ID}`);
  const send = await screen.findByRole("button", { name: "Gửi duyệt công khai" });
  expect(headerChips().getByText("Cần chỉnh sửa")).toBeTruthy();
  return send;
}

beforeEach(() => {
  window.sketch2lifeConfig = { organizationId: "org-test" };
  window.sketch2lifeAuth = {
    signIn: vi.fn(async () => undefined),
    getIdToken: vi.fn(async () => "unit-test-id-token"),
    signOut: vi.fn(async () => undefined),
  };
  vi.spyOn(backendApi, "assignments").mockResolvedValue({
    assignments: [{ role: "teacher", active: true }],
  } as unknown as Awaited<ReturnType<typeof backendApi.assignments>>);
  vi.spyOn(backendApi, "lessons").mockResolvedValue(lessonPage("CHANGES_REQUESTED"));
  mocks.listLessonVersions.mockResolvedValue(versionPage("CHANGES_REQUESTED"));
});

afterEach(() => {
  clearAiWorkflowSession();
  cleanup();
  vi.restoreAllMocks();
  vi.clearAllMocks();
  mocks.listLessonVersions.mockReset();
  mocks.getLessonVersion.mockReset();
  delete window.sketch2lifeConfig;
  delete window.sketch2lifeAuth;
});

describe("Teacher lesson page: a returned lesson is sent for review again (FEAT-116 follow-up 1a)", () => {
  it("shows the new state in the header as soon as the request is recorded, before the lesson is read again", async () => {
    vi.spyOn(backendApi, "teacherLesson")
      .mockResolvedValueOnce(makeDetail("CHANGES_REQUESTED"))
      .mockReturnValueOnce(never());
    const request = vi.spyOn(backendApi, "requestPublicReview").mockResolvedValue(pendingGrant);

    fireEvent.click(await openReturnedLesson());

    await waitFor(() => expect(headerChips().getByText("Chờ duyệt")).toBeTruthy());
    expect(headerChips().queryByText("Cần chỉnh sửa")).toBeNull();
    expect(request).toHaveBeenCalledTimes(1);
    expect(request).toHaveBeenCalledWith("org-test", expect.objectContaining({ lesson_id: LESSON_ID }), expect.any(String));
  });

  it("keeps the new state and shows no error when the read after the request fails", async () => {
    vi.spyOn(backendApi, "teacherLesson")
      .mockResolvedValueOnce(makeDetail("CHANGES_REQUESTED"))
      .mockRejectedValueOnce(new BackendApiError("Không kết nối được backend.", "NETWORK_ERROR", 0));
    vi.spyOn(backendApi, "requestPublicReview").mockResolvedValue(pendingGrant);

    fireEvent.click(await openReturnedLesson());

    await waitFor(() => expect(headerChips().getByText("Chờ duyệt")).toBeTruthy());
    // The request is not offered a second time, and the page explains what happens next.
    await waitFor(() => expect(screen.queryByRole("button", { name: "Gửi duyệt công khai" })).toBeNull());
    expect(screen.getByText("Giáo án đang chờ quản lý nhà trường duyệt công khai.")).toBeTruthy();
    expect(screen.queryByText("Không thể lưu hoặc tải phiên bản")).toBeNull();
  });

  it("takes the state the backend returns when the lesson is read again", async () => {
    const teacherLesson = vi.spyOn(backendApi, "teacherLesson")
      .mockResolvedValueOnce(makeDetail("CHANGES_REQUESTED"))
      .mockResolvedValueOnce(makeDetail("PENDING_REVIEW"));
    vi.spyOn(backendApi, "requestPublicReview").mockResolvedValue(pendingGrant);

    fireEvent.click(await openReturnedLesson());

    await waitFor(() => expect(teacherLesson).toHaveBeenCalledTimes(2));
    await waitFor(() => expect(headerChips().getByText("Chờ duyệt")).toBeTruthy());
    expect(screen.queryByRole("button", { name: "Gửi duyệt công khai" })).toBeNull();
  });

  it("reloads the version history, whose lesson revision did not change", async () => {
    vi.spyOn(backendApi, "teacherLesson")
      .mockResolvedValueOnce(makeDetail("CHANGES_REQUESTED"))
      .mockResolvedValueOnce(makeDetail("PENDING_REVIEW"));
    vi.spyOn(backendApi, "requestPublicReview").mockResolvedValue(pendingGrant);
    mocks.listLessonVersions
      .mockResolvedValueOnce(versionPage("CHANGES_REQUESTED"))
      .mockResolvedValue(versionPage("PENDING_REVIEW"));

    await openReturnedLesson();
    fireEvent.click(screen.getByRole("tab", { name: "Phiên bản" }));
    const versions = screen.getByRole("tabpanel", { name: "Phiên bản" });
    expect(await within(versions).findByText("Cần chỉnh sửa")).toBeTruthy();
    expect(mocks.listLessonVersions).toHaveBeenCalledTimes(1);

    // The action bar belongs to the content tab, so the button is looked up again.
    fireEvent.click(screen.getByRole("tab", { name: "Nội dung" }));
    fireEvent.click(screen.getByRole("button", { name: "Gửi duyệt công khai" }));

    await waitFor(() => expect(mocks.listLessonVersions).toHaveBeenCalledTimes(2));
    expect(await within(versions).findByText("Chờ duyệt")).toBeTruthy();
    expect(within(versions).queryByText("Cần chỉnh sửa")).toBeNull();
  });

  it("shows the new state on the list row before the list is loaded again", async () => {
    vi.spyOn(backendApi, "teacherLesson")
      .mockResolvedValueOnce(makeDetail("CHANGES_REQUESTED"))
      .mockResolvedValueOnce(makeDetail("PENDING_REVIEW"));
    vi.spyOn(backendApi, "requestPublicReview").mockResolvedValue(pendingGrant);
    vi.spyOn(backendApi, "lessons")
      .mockResolvedValueOnce(lessonPage("CHANGES_REQUESTED"))
      .mockReturnValueOnce(never());

    fireEvent.click(await openReturnedLesson());
    await waitFor(() => expect(headerChips().getByText("Chờ duyệt")).toBeTruthy());
    fireEvent.click(screen.getByRole("button", { name: "Quay lại danh sách" }));

    const row = (await screen.findByRole("button", { name: "Mở Bài quả táo" })).closest("tr") as HTMLElement;
    expect(within(row).getByText("Chờ duyệt")).toBeTruthy();
    expect(within(row).queryByText("Cần chỉnh sửa")).toBeNull();
  });

  it("leaves the state alone when the request is refused", async () => {
    vi.spyOn(backendApi, "teacherLesson").mockResolvedValue(makeDetail("CHANGES_REQUESTED"));
    vi.spyOn(backendApi, "requestPublicReview").mockRejectedValue(new BackendApiError("Yêu cầu không hợp lệ.", "INVALID_REQUEST", 422));

    fireEvent.click(await openReturnedLesson());

    expect(await screen.findByText("Không thể lưu hoặc tải phiên bản")).toBeTruthy();
    expect(headerChips().getByText("Cần chỉnh sửa")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Gửi duyệt công khai" })).toBeTruthy();
  });
});

describe("Teacher lesson page: the ?lesson= link is used once (FEAT-116 follow-up 1b)", () => {
  beforeEach(() => {
    vi.spyOn(backendApi, "teacherLesson").mockResolvedValue(makeDetail("CHANGES_REQUESTED"));
  });

  it("keeps ?lesson= in the address while the linked lesson is shown", async () => {
    await openReturnedLesson();
    expect(address()).toBe(`${PAGE}?lesson=${LESSON_ID}`);
  });

  it("drops ?lesson= after the lesson is archived", async () => {
    const archive = vi.spyOn(backendApi, "archiveLesson").mockResolvedValue(makeDetail("CHANGES_REQUESTED"));

    await openReturnedLesson();
    fireEvent.click(screen.getByRole("button", { name: "Lưu trữ giáo án" }));
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Lưu trữ giáo án" }));

    await waitFor(() => expect(archive).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(address()).toBe(PAGE));
    expect(await screen.findByRole("heading", { name: "Giáo án của tôi" })).toBeTruthy();
  });

  it("keeps ?lesson= when the archive fails and the lesson stays open", async () => {
    vi.spyOn(backendApi, "archiveLesson").mockRejectedValue(new BackendApiError("Không kết nối được backend.", "NETWORK_ERROR", 0));

    await openReturnedLesson();
    fireEvent.click(screen.getByRole("button", { name: "Lưu trữ giáo án" }));
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Lưu trữ giáo án" }));

    expect(await screen.findByText("Không thể lưu hoặc tải phiên bản")).toBeTruthy();
    expect(address()).toBe(`${PAGE}?lesson=${LESSON_ID}`);
  });

  it("drops ?lesson= when the Teacher goes back to the list, and keeps other parameters", async () => {
    renderAt(`${PAGE}?from=inbox&lesson=${LESSON_ID}`);
    await screen.findByRole("button", { name: "Gửi duyệt công khai" });

    fireEvent.click(screen.getByRole("button", { name: "Quay lại danh sách" }));

    await waitFor(() => expect(address()).toBe(`${PAGE}?from=inbox`));
  });

  it("drops ?lesson= when the Teacher starts a new lesson", async () => {
    await openReturnedLesson();

    fireEvent.click(screen.getByRole("button", { name: /Giáo án mới/ }));

    await waitFor(() => expect(address()).toBe(PAGE));
    expect(await screen.findByRole("heading", { name: "Tạo giáo án" })).toBeTruthy();
  });
});

describe("Teacher lesson page: the author reads why the lesson was returned (FEAT-116 follow-up 2)", () => {
  const LABEL = "Lý do Quản lý trường trả về";
  const REASON = "Cần bổ sung mục tiêu.\nThêm bước vẽ thứ ba.";
  const notice = () => screen.queryByText(LABEL)?.closest("section") ?? null;

  it("shows the School Manager's reason under the lesson title, with its line breaks", async () => {
    vi.spyOn(backendApi, "teacherLesson").mockResolvedValue(makeDetail("CHANGES_REQUESTED", REASON));

    await openReturnedLesson();

    const box = notice() as HTMLElement;
    expect(box).toBeTruthy();
    const text = within(box).getByText((_, node) => node?.tagName === "SPAN" && node.textContent === REASON);
    expect(text.style.whiteSpace).toBe("pre-wrap");
    // The reason sits between the title and the tabs, so every tab shows it.
    const title = document.querySelector(".teacher-lesson-editor-title") as HTMLElement;
    const tabs = screen.getByRole("tablist");
    expect(title.compareDocumentPosition(box) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(box.compareDocumentPosition(tabs) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("keeps the reason on screen while the Teacher edits the lesson and on the other tabs", async () => {
    vi.spyOn(backendApi, "teacherLesson").mockResolvedValue(makeDetail("CHANGES_REQUESTED", REASON));

    await openReturnedLesson();
    fireEvent.click(screen.getByRole("button", { name: "Chỉnh sửa" }));
    expect(await screen.findByRole("heading", { name: "Cập nhật giáo án" })).toBeTruthy();
    expect(notice()).toBeTruthy();

    fireEvent.click(screen.getByRole("tab", { name: "Phiên bản" }));
    expect(notice()).toBeTruthy();
  });

  it.each([
    ["no reason is sent (another Teacher's shared lesson)", "CHANGES_REQUESTED", null],
    ["the field is absent (an older backend)", "CHANGES_REQUESTED", undefined],
    ["the reason is blank", "CHANGES_REQUESTED", "   "],
  ])("shows no reason box when %s", async (_name, state, reason) => {
    vi.spyOn(backendApi, "teacherLesson").mockResolvedValue(makeDetail(state, reason));

    await openReturnedLesson();

    expect(screen.queryByText(LABEL)).toBeNull();
  });

  it.each(["DRAFT", "PENDING_REVIEW", "APPROVED"])("never shows a reason next to the state %s", async (state) => {
    vi.spyOn(backendApi, "lessons").mockResolvedValue(lessonPage(state));
    vi.spyOn(backendApi, "teacherLesson").mockResolvedValue(makeDetail(state, REASON));

    renderAt(`${PAGE}?lesson=${LESSON_ID}`);
    await screen.findByRole("heading", { name: "Bài quả táo" });

    expect(screen.queryByText(LABEL)).toBeNull();
  });

  it("removes the reason as soon as the lesson is sent for review again", async () => {
    vi.spyOn(backendApi, "teacherLesson")
      .mockResolvedValueOnce(makeDetail("CHANGES_REQUESTED", REASON))
      .mockReturnValueOnce(never());
    vi.spyOn(backendApi, "requestPublicReview").mockResolvedValue(pendingGrant);

    const send = await openReturnedLesson();
    expect(notice()).toBeTruthy();
    fireEvent.click(send);

    await waitFor(() => expect(headerChips().getByText("Chờ duyệt")).toBeTruthy());
    expect(screen.queryByText(LABEL)).toBeNull();
  });
});
