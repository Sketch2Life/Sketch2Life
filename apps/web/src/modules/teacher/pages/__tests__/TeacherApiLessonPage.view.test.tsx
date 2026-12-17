import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { PortalSessionProvider } from "../../../../shared/auth/PortalSessionContext";
import { BackendApiError, backendApi, type LessonIllustration, type TeacherLessonDetail } from "../../../../shared/api/backendApi";
import { TeacherApiLessonPage } from "../TeacherApiLessonPage";
import { clearAiWorkflowSession } from "../../services/aiWorkflowSession";

const mocks = vi.hoisted(() => ({
  listSvgCatalogAssets: vi.fn(),
  getSvgCatalogAsset: vi.fn(),
  upload: vi.fn(),
  image: vi.fn(),
}));

vi.mock("../../../../shared/api/teacherSvgCatalogApi", async () => ({
  ...(await vi.importActual("../../../../shared/api/teacherSvgCatalogApi")),
  listSvgCatalogAssets: mocks.listSvgCatalogAssets,
  getSvgCatalogAsset: mocks.getSvgCatalogAsset,
}));

vi.mock("../../../../shared/api/teacherLessonIllustrationApi", () => ({
  teacherLessonIllustrationApi: { upload: mocks.upload, image: mocks.image },
}));

function makeDetail(title: string, revision = 1, illustration?: LessonIllustration): TeacherLessonDetail {
  return {
    contract: "LessonDetailV1",
    lesson_id: "lesson-1",
    organization_id: "org-test",
    owner_kind: "ORGANIZATION",
    created_by: "teacher-1",
    state: "ACTIVE",
    visibility: "PRIVATE",
    moderation_state: "VISIBLE",
    current_version: {
      contract: "LessonVersionV1",
      lesson_id: "lesson-1",
      version_id: `lesson-1-v${revision}`,
      version_no: revision,
      review_state: "DRAFT",
      structured_content_hash: "a".repeat(64),
      source_document_revision_id: null,
      authored_principal_ref: "teacher-1",
      created_at: "2026-12-08T00:00:00Z",
      content: {
        locale: "vi-VN",
        title,
        topic: "Động vật",
        target_age_band_ref: "age-36-71-months-v1",
        target_age_band_version: 1,
        objectives: ["Gọi tên con mèo", "Tô màu gọn"],
        drawing_subject: "Con mèo",
        drawing_steps_text: "Vẽ đầu tròn\nVẽ hai tai",
        subject_learning_notes: "Mèo có bốn chân",
        script_direction: null,
        script_following_allowed: false,
        activities: [{
          title: "Bắt chước tiếng mèo",
          objective: "Vận động nhẹ",
          materials_text: "",
          preparation_text: "",
          instructions_text: "Cả lớp cùng kêu meo meo",
          observation_notes: "",
          safety_notes: "",
          activity_kind: "indoor",
        }],
        ...(illustration ? { illustration } : {}),
      },
    },
    revision,
    created_at: "2026-12-08T00:00:00Z",
    updated_at: "2026-12-08T00:00:00Z",
  } as unknown as TeacherLessonDetail;
}

const catAsset = {
  catalog_entry_id: "svg-cat",
  title_vi: "Con mèo",
  topic_key: "con-meo",
  readiness: "STROKE_READY",
  review_state: "APPROVED",
  document: { schema_version: "1", view_box: "0 0 10 10", paths: [{ path_id: "p1", d: "M0 0L5 5", fill: null, stroke: null, stroke_width: 1 }] },
};
const fishAsset = { ...catAsset, catalog_entry_id: "svg-fish", title_vi: "Con cá", topic_key: "con-ca" };

function renderPage() {
  return render(<MemoryRouter><PortalSessionProvider><TeacherApiLessonPage /></PortalSessionProvider></MemoryRouter>);
}

async function openLesson() {
  fireEvent.click(await screen.findByRole("button", { name: /Mở Bài con mèo/ }));
  const edit = await screen.findByRole("button", { name: "Chỉnh sửa" }) as HTMLButtonElement;
  await waitFor(() => expect(edit.disabled).toBe(false));
  return edit;
}

beforeEach(() => {
  window.sketch2lifeConfig = { organizationId: "org-test" };
  window.sketch2lifeAuth = {
    signIn: vi.fn(async () => undefined),
    getIdToken: vi.fn(async () => "unit-test-id-token"),
    signOut: vi.fn(async () => undefined),
  };
  URL.createObjectURL = vi.fn(() => "blob:lesson-picture");
  URL.revokeObjectURL = vi.fn();
  vi.spyOn(backendApi, "assignments").mockResolvedValue({
    assignments: [{ role: "teacher", active: true }],
  } as unknown as Awaited<ReturnType<typeof backendApi.assignments>>);
  vi.spyOn(backendApi, "lessons").mockResolvedValue({
    contract: "LessonPageV1",
    items: [{ contract: "LessonSummaryV1", lesson_id: "lesson-1", title: "Bài con mèo", topic: "Động vật", current_version_no: 1, review_state: "DRAFT", visibility: "PRIVATE", activity_count: 1, updated_at: "2026-12-08T00:00:00Z" }],
    next_cursor: null,
  } as unknown as Awaited<ReturnType<typeof backendApi.lessons>>);
  mocks.listSvgCatalogAssets.mockResolvedValue({ items: [], total: 0 });
  mocks.getSvgCatalogAsset.mockImplementation(async (_org: string, id: string) => (id === "svg-fish" ? fishAsset : catAsset));
});

afterEach(() => {
  clearAiWorkflowSession();
  cleanup();
  vi.restoreAllMocks();
  vi.clearAllMocks();
  delete window.sketch2lifeConfig;
  delete window.sketch2lifeAuth;
});

describe("Teacher lesson view and edit modes (FEAT-114 revision 6)", () => {
  it("shows approved status in the saved lesson slide preview", async () => {
    const detail = makeDetail("Bài con mèo");
    detail.current_version.review_state = "APPROVED";
    vi.spyOn(backendApi, "teacherLesson").mockResolvedValue(detail);
    renderPage();
    await openLesson();
    fireEvent.click(screen.getByRole("button", { name: "Xem thử slide" }));
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getAllByText("Đã duyệt")).toHaveLength(2);
    expect(within(dialog).queryByText(/Bản nháp/)).toBeNull();
  });

  it("labels unsaved edits in the slide preview", async () => {
    const detail = makeDetail("Bài con mèo");
    detail.current_version.review_state = "APPROVED";
    vi.spyOn(backendApi, "teacherLesson").mockResolvedValue(detail);
    renderPage();
    fireEvent.click(await openLesson());
    fireEvent.change(screen.getByLabelText(/Tiêu đề/), { target: { value: "Tên khác" } });
    fireEvent.click(screen.getByRole("button", { name: "Xem thử slide" }));
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText("Bản xem trước")).toBeTruthy();
    expect(within(dialog).getByText("Bản xem trước · nội dung chưa lưu")).toBeTruthy();
  });

  it("does not save when Enter is pressed in the illustration search", async () => {
    vi.spyOn(backendApi, "teacherLesson").mockResolvedValue(makeDetail("Bài con mèo"));
    const updateLesson = vi.spyOn(backendApi, "updateLesson");
    const { container } = renderPage();
    fireEvent.click(await openLesson());
    fireEvent.click(screen.getByRole("button", { name: "Chọn hình vẽ" }));
    const search = screen.getByLabelText("Tìm trong kho hình vẽ");
    fireEvent.change(search, { target: { value: "cá" } });
    expect(fireEvent.keyDown(search, { key: "Enter", code: "Enter" })).toBe(false);
    expect(updateLesson).not.toHaveBeenCalled();
    expect(container.querySelector("form.teacher-lesson-form")).toBeTruthy();
  });

  it("shows the full age band in the slide preview", async () => {
    const detail = makeDetail("Bài con mèo");
    detail.current_version.content!.target_age_band_ref = "age-72-107-months-v1";
    vi.spyOn(backendApi, "teacherLesson").mockResolvedValue(detail);
    renderPage();
    fireEvent.click(await openLesson());
    fireEvent.click(screen.getByRole("button", { name: "Xem thử slide" }));
    expect(screen.getByText(/Động vật · Nhóm tuổi khác/i)).toBeTruthy();
  });

  it("opens a saved lesson as a read-only page and shows the form only after Chỉnh sửa", async () => {
    vi.spyOn(backendApi, "teacherLesson").mockResolvedValue(makeDetail("Bài con mèo"));
    const { container } = renderPage();
    await openLesson();

    expect(screen.getByRole("heading", { name: "Bài con mèo" })).toBeTruthy();
    const page = screen.getByRole("article", { name: "Nội dung giáo án" });
    expect(within(page).getByText("Động vật")).toBeTruthy();
    expect(within(page).getByText("36–71 tháng")).toBeTruthy();
    expect(within(page).getByText("Gọi tên con mèo")).toBeTruthy();
    expect(within(page).getByText("Vẽ hai tai")).toBeTruthy();
    expect(within(page).getByText("Mèo có bốn chân")).toBeTruthy();
    expect(within(page).getByText(/Bắt chước tiếng mèo/)).toBeTruthy();
    expect(within(page).getByText("Cả lớp cùng kêu meo meo")).toBeTruthy();
    expect(container.querySelector("form.teacher-lesson-form")).toBeNull();
    expect(screen.queryByRole("button", { name: "Lưu" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Hủy" })).toBeNull();
    // No drawing fits and no picture is uploaded: one quiet line, no error.
    expect(await screen.findByText("Chưa có hình minh họa cho giáo án này.")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Chỉnh sửa" }));
    expect(screen.getByRole("heading", { name: "Cập nhật giáo án" })).toBeTruthy();
    expect((screen.getByLabelText(/Tiêu đề/) as HTMLInputElement).value).toBe("Bài con mèo");
    expect(screen.getByRole("button", { name: "Lưu" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Chỉnh sửa" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Lưu trữ giáo án" })).toBeNull();
  });

  it("enters edit mode without saving the lesson", async () => {
    vi.spyOn(backendApi, "teacherLesson").mockResolvedValue(makeDetail("Bài con mèo"));
    const updateLesson = vi.spyOn(backendApi, "updateLesson");
    const { container } = renderPage();

    fireEvent.click(await openLesson());

    expect(updateLesson).not.toHaveBeenCalled();
    expect(container.querySelector("form.teacher-lesson-form")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Lưu" })).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Cập nhật giáo án" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Chỉnh sửa" })).toBeNull();
  });

  it("asks before Hủy drops unsaved edits and leaves at once when nothing changed", async () => {
    vi.spyOn(backendApi, "teacherLesson").mockResolvedValue(makeDetail("Bài con mèo"));
    const updateLesson = vi.spyOn(backendApi, "updateLesson");
    renderPage();
    fireEvent.click(await openLesson());

    fireEvent.click(screen.getByRole("button", { name: "Hủy" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.getByRole("article", { name: "Nội dung giáo án" })).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Chỉnh sửa" }));
    fireEvent.change(screen.getByLabelText(/Tiêu đề/), { target: { value: "Tên khác" } });
    fireEvent.click(screen.getByRole("button", { name: "Hủy" }));
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByRole("heading", { name: "Bỏ thay đổi chưa lưu?" })).toBeTruthy();
    fireEvent.click(within(dialog).getByRole("button", { name: "Ở lại chỉnh sửa" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect((screen.getByLabelText(/Tiêu đề/) as HTMLInputElement).value).toBe("Tên khác");

    fireEvent.click(screen.getByRole("button", { name: "Hủy" }));
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Bỏ thay đổi" }));
    expect(await screen.findByRole("heading", { name: "Bài con mèo" })).toBeTruthy();
    expect(screen.queryByLabelText(/Tiêu đề/)).toBeNull();
    expect(updateLesson).not.toHaveBeenCalled();

    // The dropped text does not come back with the form.
    fireEvent.click(screen.getByRole("button", { name: "Chỉnh sửa" }));
    expect((screen.getByLabelText(/Tiêu đề/) as HTMLInputElement).value).toBe("Bài con mèo");
  });

  it("shows the catalog drawing that fits the lesson, and saves a removed or changed pick", async () => {
    vi.spyOn(backendApi, "teacherLesson").mockResolvedValue(makeDetail("Bài con mèo"));
    const updateLesson = vi.spyOn(backendApi, "updateLesson")
      .mockResolvedValueOnce(makeDetail("Bài con mèo", 2, { svg_catalog_entry_id: null, svg_hidden: true, image_asset_ref: null }))
      .mockResolvedValueOnce(makeDetail("Bài con mèo", 3, { svg_catalog_entry_id: "svg-fish", svg_hidden: false, image_asset_ref: null }));
    mocks.listSvgCatalogAssets.mockImplementation(async (_org: string, options: { query?: string }) => (
      options.query === "Con mèo" ? { items: [{ ...catAsset, document: null }], total: 1 } : { items: [{ ...fishAsset, document: null }], total: 1 }
    ));
    renderPage();
    const edit = await openLesson();

    expect(await screen.findByRole("img", { name: "Hình vẽ mẫu: Con mèo" })).toBeTruthy();
    expect(mocks.listSvgCatalogAssets).toHaveBeenCalledWith("org-test", expect.objectContaining({ query: "Con mèo", reviewState: "APPROVED" }));
    expect(screen.queryByRole("button", { name: "Bỏ hình vẽ" })).toBeNull();

    fireEvent.click(edit);
    fireEvent.click(await screen.findByRole("button", { name: "Bỏ hình vẽ" }));
    expect(screen.getByText("Đã bỏ hình vẽ mẫu khỏi giáo án này.")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Lưu" }));
    await waitFor(() => expect(updateLesson).toHaveBeenCalledTimes(1));
    expect(updateLesson.mock.calls[0][2].illustration).toEqual({ svg_catalog_entry_id: null, svg_hidden: true, image_asset_ref: null });
    // Saved without a drawing: the read-only page shows none.
    expect(await screen.findByText("Chưa có hình minh họa cho giáo án này.")).toBeTruthy();
    expect(screen.queryByRole("img", { name: /Hình vẽ mẫu/ })).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Chỉnh sửa" }));
    fireEvent.click(screen.getByRole("button", { name: "Chọn hình vẽ" }));
    fireEvent.change(screen.getByLabelText("Tìm trong kho hình vẽ"), { target: { value: "cá" } });
    fireEvent.click(await screen.findByRole("button", { name: "Chọn hình Con cá" }));
    expect(await screen.findByRole("img", { name: "Hình vẽ mẫu: Con cá" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Lưu" }));
    await waitFor(() => expect(updateLesson).toHaveBeenCalledTimes(2));
    expect(updateLesson.mock.calls[1][2].illustration).toEqual({ svg_catalog_entry_id: "svg-fish", svg_hidden: false, image_asset_ref: null });
    expect(await screen.findByRole("img", { name: "Hình vẽ mẫu: Con cá" })).toBeTruthy();
  });

  it("sends no illustration key for a lesson without illustration choices", async () => {
    vi.spyOn(backendApi, "teacherLesson").mockResolvedValue(makeDetail("Bài con mèo"));
    const updateLesson = vi.spyOn(backendApi, "updateLesson").mockResolvedValueOnce(makeDetail("Bài con mèo mới", 2));
    renderPage();
    fireEvent.click(await openLesson());
    fireEvent.change(screen.getByLabelText(/Tiêu đề/), { target: { value: "Bài con mèo mới" } });
    fireEvent.click(screen.getByRole("button", { name: "Lưu" }));
    await waitFor(() => expect(updateLesson).toHaveBeenCalledTimes(1));
    expect("illustration" in updateLesson.mock.calls[0][2]).toBe(false);
  });

  it("uploads, replaces and removes the lesson picture in edit mode and shows it on the read-only page", async () => {
    vi.spyOn(backendApi, "teacherLesson").mockResolvedValue(makeDetail("Bài con mèo"));
    const updateLesson = vi.spyOn(backendApi, "updateLesson")
      .mockResolvedValueOnce(makeDetail("Bài con mèo", 2, { svg_catalog_entry_id: null, svg_hidden: false, image_asset_ref: "upl_two" }))
      .mockResolvedValueOnce(makeDetail("Bài con mèo", 3));
    mocks.upload.mockResolvedValueOnce("upl_one").mockResolvedValueOnce("upl_two");
    mocks.image.mockResolvedValue(new Blob(["x"], { type: "image/png" }));
    renderPage();
    fireEvent.click(await openLesson());

    const box = screen.getByRole("heading", { name: "Tranh minh họa" }).parentElement as HTMLElement;
    expect(within(box).getByText(/Chưa có tranh/)).toBeTruthy();
    const input = within(box).getByLabelText("Chọn tệp tranh minh họa") as HTMLInputElement;
    expect(input.accept).toContain("image/png");
    const first = new File(["a"], "meo.png", { type: "image/png" });
    fireEvent.change(input, { target: { files: [first] } });
    expect(await within(box).findByRole("img", { name: "Tranh minh họa của giáo án" })).toBeTruthy();
    expect(mocks.upload).toHaveBeenCalledWith(first, "lesson-1", undefined, expect.any(Function));

    fireEvent.click(within(box).getByRole("button", { name: "Đổi tranh" }));
    fireEvent.change(input, { target: { files: [new File(["b"], "meo2.webp", { type: "image/webp" })] } });
    await waitFor(() => expect(mocks.upload).toHaveBeenCalledTimes(2));
    fireEvent.click(await screen.findByRole("button", { name: "Lưu" }));
    await waitFor(() => expect(updateLesson).toHaveBeenCalledTimes(1));
    expect(updateLesson.mock.calls[0][2].illustration).toEqual({ svg_catalog_entry_id: null, svg_hidden: false, image_asset_ref: "upl_two" });

    // Read-only page shows the saved picture.
    expect(await screen.findByRole("img", { name: "Tranh minh họa của giáo án" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Gỡ tranh" })).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Chỉnh sửa" }));
    fireEvent.click(await screen.findByRole("button", { name: "Gỡ tranh" }));
    expect(screen.queryByRole("img", { name: "Tranh minh họa của giáo án" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Lưu" }));
    await waitFor(() => expect(updateLesson).toHaveBeenCalledTimes(2));
    expect("illustration" in updateLesson.mock.calls[1][2]).toBe(false);
  });

  it("reads a stored picture from the backend and keeps an upload error next to the box", async () => {
    vi.spyOn(backendApi, "teacherLesson").mockResolvedValue(
      makeDetail("Bài con mèo", 1, { svg_catalog_entry_id: null, svg_hidden: true, image_asset_ref: "upl_saved" }),
    );
    mocks.image.mockResolvedValue(new Blob(["x"], { type: "image/png" }));
    mocks.upload.mockRejectedValueOnce(new BackendApiError("Chọn ảnh JPEG, PNG hoặc WebP có kích thước tối đa 20 MiB.", "INVALID_REQUEST", 400));
    renderPage();
    const edit = await openLesson();
    expect(await screen.findByRole("img", { name: "Tranh minh họa của giáo án" })).toBeTruthy();
    expect(mocks.image).toHaveBeenCalledWith("org-test", "lesson-1", "upl_saved", expect.anything());
    // The drawing was removed from this lesson, so the catalog is not asked.
    expect(mocks.listSvgCatalogAssets).not.toHaveBeenCalled();

    fireEvent.click(edit);
    fireEvent.change(screen.getByLabelText("Chọn tệp tranh minh họa"), { target: { files: [new File(["a"], "to.gif", { type: "image/gif" })] } });
    expect((await screen.findByRole("alert")).textContent).toContain("JPEG, PNG hoặc WebP");
    expect(screen.getByRole("img", { name: "Tranh minh họa của giáo án" })).toBeTruthy();
  });

  it("offers no picture upload before a new lesson is saved", async () => {
    render(<MemoryRouter initialEntries={["/teacher/t02-lesson-authoring?new=1"]}><PortalSessionProvider><TeacherApiLessonPage /></PortalSessionProvider></MemoryRouter>);
    expect(await screen.findByText(/Lưu giáo án trước/)).toBeTruthy();
    expect(screen.queryByLabelText("Chọn tệp tranh minh họa")).toBeNull();
    expect(screen.getByRole("button", { name: "Tạo giáo án" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Hủy" })).toBeTruthy();
  });
});

describe("Lesson picture in the slide preview (FEAT-116 revision 3)", () => {
  it("shows the saved lesson picture on the opening slide of the preview", async () => {
    vi.spyOn(backendApi, "teacherLesson").mockResolvedValue(
      makeDetail("Bài con mèo", 1, { svg_catalog_entry_id: null, svg_hidden: true, image_asset_ref: "upl_saved" }),
    );
    mocks.image.mockResolvedValue(new Blob(["x"], { type: "image/png" }));
    renderPage();
    await openLesson();
    fireEvent.click(screen.getByRole("button", { name: "Xem thử slide" }));
    const dialog = screen.getByRole("dialog");
    const image = await within(dialog).findByRole("img", { name: /^Tranh minh họa của giáo án: / });
    expect(image.getAttribute("src")).toBe("blob:lesson-picture");
  });

  it("shows no picture in the preview for a lesson without one, and after the picture is removed", async () => {
    vi.spyOn(backendApi, "teacherLesson").mockResolvedValue(
      makeDetail("Bài con mèo", 1, { svg_catalog_entry_id: null, svg_hidden: true, image_asset_ref: "upl_saved" }),
    );
    mocks.image.mockResolvedValue(new Blob(["x"], { type: "image/png" }));
    renderPage();
    fireEvent.click(await openLesson());
    fireEvent.click(await screen.findByRole("button", { name: "Gỡ tranh" }));
    fireEvent.click(screen.getByRole("button", { name: "Xem thử slide" }));
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).queryByTestId("deck-lesson-picture")).toBeNull();
    expect(within(dialog).queryByRole("img", { name: /Tranh minh họa/ })).toBeNull();
  });

  it("shows a newly uploaded picture in the preview before the lesson is saved", async () => {
    vi.spyOn(backendApi, "teacherLesson").mockResolvedValue(makeDetail("Bài con mèo"));
    // An earlier test may leave an unused one-time answer on the shared mock.
    mocks.upload.mockReset();
    mocks.upload.mockResolvedValueOnce("upl_new");
    renderPage();
    fireEvent.click(await openLesson());
    const file = new File(["a"], "meo.png", { type: "image/png" });
    fireEvent.change(screen.getByLabelText("Chọn tệp tranh minh họa"), { target: { files: [file] } });
    expect(await screen.findByRole("img", { name: "Tranh minh họa của giáo án" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Xem thử slide" }));
    const dialog = screen.getByRole("dialog");
    expect(await within(dialog).findByRole("img", { name: /^Tranh minh họa của giáo án: / })).toBeTruthy();
    expect(mocks.image).not.toHaveBeenCalled();
  });
});

describe("Activity slide label in the lesson preview (FEAT-116 revision 3)", () => {
  async function openActivitySlide() {
    renderPage();
    await openLesson();
    fireEvent.click(screen.getByRole("button", { name: "Xem thử slide" }));
    const dialog = screen.getByRole("dialog");
    fireEvent.click(within(dialog).getByRole("button", { name: /^Slide \d+: Bắt chước tiếng mèo$/ }));
    return dialog;
  }

  it("does not call the activities approved for a draft lesson", async () => {
    vi.spyOn(backendApi, "teacherLesson").mockResolvedValue(makeDetail("Bài con mèo"));
    const dialog = await openActivitySlide();
    expect(within(dialog).getByText("Hoạt động")).toBeTruthy();
    expect(within(dialog).queryByText("Hoạt động đã duyệt")).toBeNull();
  });

  it("calls the activities approved for an approved lesson", async () => {
    const detail = makeDetail("Bài con mèo");
    detail.current_version.review_state = "APPROVED";
    vi.spyOn(backendApi, "teacherLesson").mockResolvedValue(detail);
    const dialog = await openActivitySlide();
    expect(within(dialog).getByText("Hoạt động đã duyệt")).toBeTruthy();
  });
});
