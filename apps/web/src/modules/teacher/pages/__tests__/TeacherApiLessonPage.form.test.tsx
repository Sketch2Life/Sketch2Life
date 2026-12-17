import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { PortalSessionProvider } from "../../../../shared/auth/PortalSessionContext";
import { backendApi, type LessonIllustration, type TeacherLessonDetail } from "../../../../shared/api/backendApi";
import { missingRequiredFields, moveListItem, TeacherApiLessonPage } from "../TeacherApiLessonPage";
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
          title: "Hát về con mèo",
          objective: "Thuộc bài hát",
          materials_text: "",
          preparation_text: "",
          instructions_text: "Cả lớp hát",
          observation_notes: "",
          safety_notes: "",
          activity_kind: "indoor",
        }, {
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

function newLessonPage() {
  return render(<MemoryRouter initialEntries={["/teacher/t02-lesson-authoring?new=1"]}><PortalSessionProvider><TeacherApiLessonPage /></PortalSessionProvider></MemoryRouter>);
}

describe("Teacher lesson form: required fields, activity order, picture checks", () => {
  it("names every empty required field in Vietnamese under the field and focuses the first one", async () => {
    const createLesson = vi.spyOn(backendApi, "createLesson");
    const { container } = newLessonPage();
    const form = await waitFor(() => {
      const found = container.querySelector("form.teacher-lesson-form") as HTMLFormElement | null;
      expect(found).toBeTruthy();
      return found as HTMLFormElement;
    });
    // The browser's own (English) bubbles are off; the page shows its own messages.
    expect(form.noValidate).toBe(true);
    fireEvent.submit(form);
    for (const message of ["Nhập tiêu đề.", "Nhập chủ đề.", "Hãy chọn nhóm tuổi.", "Nhập đối tượng cần vẽ.", "Nhập ít nhất một mục tiêu.", "Nhập các bước hướng dẫn vẽ.", "Nhập ghi chú kiến thức.", "Nhập tên hoạt động.", "Nhập mục tiêu.", "Nhập hướng dẫn."]) {
      expect((await screen.findByText(message)).getAttribute("role")).toBe("alert");
    }
    expect(document.activeElement?.id).toBe("lesson-title");
    expect(createLesson).not.toHaveBeenCalled();
  });

  it("says that the age band is missing when everything else is filled, and does not save", async () => {
    const createLesson = vi.spyOn(backendApi, "createLesson");
    const { container } = newLessonPage();
    const type = (id: string, value: string) => fireEvent.change(document.getElementById(id) as HTMLElement, { target: { value } });
    await screen.findByLabelText(/Tiêu đề/);
    type("lesson-title", "Bài con bướm");
    type("lesson-topic", "Côn trùng");
    type("lesson-drawing-subject", "con bướm");
    type("lesson-objectives", "Bé nhận biết cánh bướm");
    type("lesson-drawing-steps", "Vẽ thân" + String.fromCharCode(10) + "Vẽ cánh");
    type("lesson-learning-notes", "Bướm có bốn cánh");
    type("lesson-activity-title-0", "Ngắm bướm");
    type("lesson-activity-objective-0", "Quan sát");
    type("lesson-activity-instructions-0", "Ra sân xem bướm");
    fireEvent.submit(container.querySelector("form.teacher-lesson-form") as HTMLFormElement);
    const error = await screen.findByText("Hãy chọn nhóm tuổi.");
    expect(error.getAttribute("role")).toBe("alert");
    const ageBand = document.getElementById("lesson-age-band") as HTMLElement;
    expect(ageBand.getAttribute("aria-invalid")).toBe("true");
    expect(document.activeElement).toBe(ageBand);
    expect(createLesson).not.toHaveBeenCalled();
  });

  it("moves an activity up or down and saves the new order", async () => {
    const detail = makeDetail("Bài con mèo");
    vi.spyOn(backendApi, "teacherLesson").mockResolvedValue(detail);
    const updateLesson = vi.spyOn(backendApi, "updateLesson").mockResolvedValue(makeDetail("Bài con mèo", 2));
    renderPage();
    fireEvent.click(await openLesson());
    const up = await screen.findByRole("button", { name: "Chuyển hoạt động 2 lên trên" }) as HTMLButtonElement;
    expect((screen.getByRole("button", { name: "Chuyển hoạt động 1 lên trên" }) as HTMLButtonElement).disabled).toBe(true);
    expect((screen.getByRole("button", { name: "Chuyển hoạt động 2 xuống dưới" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(up);
    expect((document.getElementById("lesson-activity-title-0") as HTMLInputElement).value).toBe("Bắt chước tiếng mèo");
    expect((document.getElementById("lesson-activity-title-1") as HTMLInputElement).value).toBe("Hát về con mèo");
    fireEvent.click(screen.getByRole("button", { name: "Lưu" }));
    await waitFor(() => expect(updateLesson).toHaveBeenCalledTimes(1));
    const saved = updateLesson.mock.calls[0][2] as { activities: Array<{ title: string }> };
    expect(saved.activities.map((activity) => activity.title)).toEqual(["Bắt chước tiếng mèo", "Hát về con mèo"]);
  });

  it("moves list items one place and leaves the ends alone", () => {
    expect(moveListItem(["a", "b", "c"], 2, -1)).toEqual(["a", "c", "b"]);
    expect(moveListItem(["a", "b", "c"], 0, 1)).toEqual(["b", "a", "c"]);
    expect(moveListItem(["a", "b", "c"], 0, -1)).toEqual(["a", "b", "c"]);
    expect(moveListItem(["a", "b", "c"], 2, 1)).toEqual(["a", "b", "c"]);
  });

  it("permits an unchanged older band only on an existing lesson", () => {
    const stored = { ...makeDetail("Bài con mèo").current_version.content!,
      target_age_band_ref: "age-72-107-months-v1", target_age_band_version: 1 };
    expect(missingRequiredFields(stored).some((field) => field.key === "ageBand")).toBe(true);
    expect(missingRequiredFields({ ...stored, title: "Mèo" }, stored)).toEqual([]);
  });

  it("lists missing required fields in form order", () => {
    const content = makeDetail("  ").current_version.content!;
    const missing = missingRequiredFields({ ...content, target_age_band_ref: "", activities: [{ ...content.activities[0], objective: " " }] });
    expect(missing.map((field) => field.controlId)).toEqual(["lesson-title", "lesson-age-band", "lesson-activity-objective-0"]);
  });

  it("gives one message for a wrong file type and another for a file that is too large, with no request", async () => {
    vi.spyOn(backendApi, "teacherLesson").mockResolvedValue(makeDetail("Bài con mèo"));
    renderPage();
    fireEvent.click(await openLesson());
    const input = await screen.findByLabelText("Chọn tệp tranh minh họa");
    fireEvent.change(input, { target: { files: [new File(["a"], "ghi-chu.txt", { type: "text/plain" })] } });
    const wrongType = (await screen.findByText(/không phải ảnh JPEG, PNG hoặc WebP/)).textContent;
    const large = new File(["a"], "to.png", { type: "image/png" });
    Object.defineProperty(large, "size", { value: 21 * 1024 * 1024 });
    fireEvent.change(input, { target: { files: [large] } });
    const tooLarge = (await screen.findByText(/lớn hơn 20 MiB/)).textContent;
    expect(tooLarge).not.toBe(wrongType);
    expect(screen.queryByText(/không phải ảnh JPEG, PNG hoặc WebP/)).toBeNull();
    expect(mocks.upload).not.toHaveBeenCalled();
  });

  it("tells the Teacher that the file is being checked once its bytes are sent", async () => {
    vi.spyOn(backendApi, "teacherLesson").mockResolvedValue(makeDetail("Bài con mèo"));
    let finish: (ref: string) => void = () => undefined;
    mocks.upload.mockImplementation((_file: File, _lessonId: string, _keys: unknown, onProgress?: (done: number, total: number) => void) => {
      onProgress?.(1, 1);
      return new Promise<string>((resolve) => { finish = resolve; });
    });
    renderPage();
    fireEvent.click(await openLesson());
    fireEvent.change(await screen.findByLabelText("Chọn tệp tranh minh họa"), { target: { files: [new File(["a"], "meo.png", { type: "image/png" })] } });
    expect(await screen.findByRole("button", { name: "Đang kiểm tra tệp…" })).toBeTruthy();
    expect(screen.getByText(/đang kiểm tra an toàn tệp/).getAttribute("role")).toBe("status");
    finish("upl_new");
    expect(await screen.findByRole("button", { name: "Đổi tranh" })).toBeTruthy();
    expect(screen.queryByText(/đang kiểm tra an toàn tệp/)).toBeNull();
  });

  it("never writes to the clipboard while the Teacher uses the form", async () => {
    const writeText = vi.fn(async () => undefined);
    const write = vi.fn(async () => undefined);
    const original = Object.getOwnPropertyDescriptor(navigator, "clipboard");
    Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText, write } });
    const execCommand = vi.fn(() => false);
    (document as unknown as { execCommand: unknown }).execCommand = execCommand;
    try {
      vi.spyOn(backendApi, "teacherLesson").mockResolvedValue(makeDetail("Bài con mèo"));
      renderPage();
      fireEvent.click(await openLesson());
      const ageBand = await screen.findByRole("combobox", { name: /Nhóm tuổi/ });
      fireEvent.click(ageBand);
      fireEvent.keyDown(ageBand, { key: "ArrowDown" });
      fireEvent.keyDown(document.activeElement ?? ageBand, { key: "Escape" });
      fireEvent.keyDown(document.activeElement ?? ageBand, { key: "Tab" });
      fireEvent.change(screen.getByLabelText(/Tiêu đề/), { target: { value: "Tên khác" } });
      fireEvent.click(screen.getByRole("button", { name: "Chuyển hoạt động 2 lên trên" }));
      fireEvent.click(screen.getByRole("button", { name: "Xem thử slide" }));
      fireEvent.keyDown(window, { key: "ArrowRight" });
      fireEvent.keyDown(window, { key: "Escape" });
      fireEvent.click(screen.getByRole("button", { name: "Hủy" }));
      expect(writeText).not.toHaveBeenCalled();
      expect(write).not.toHaveBeenCalled();
      expect(execCommand).not.toHaveBeenCalled();
    } finally {
      if (original) Object.defineProperty(navigator, "clipboard", original);
      else Reflect.deleteProperty(navigator, "clipboard");
      Reflect.deleteProperty(document, "execCommand");
    }
  });

  it("keeps disabled buttons and tabs solid and readable in the light theme", async () => {
    // Vitest blanks imported CSS, so the stylesheet is read from disk.
    const fsModule = "node:fs";
    const fs = (await import(/* @vite-ignore */ fsModule)) as { readFileSync(path: string, encoding: string): string };
    const css = fs.readFileSync("src/modules/teacher/styles/teacher-cozy.css", "utf8");
    // The light tokens of the slide card are in the deck's own stylesheet.
    const deckCss = fs.readFileSync("src/modules/teacher/styles/teacher-deck.css", "utf8");
    expect(css.length).toBeGreaterThan(0);
    const rule = (selectorPart: string) => css.split("\n").find((line: string) => line.includes(selectorPart)) ?? "";
    const button = rule('.teacher-workspace .s2l-ui-button:disabled');
    expect(button).toContain(':not([data-theme="dark"])');
    expect(button).toContain("color:var(--s2l-ui-neutral-ink)");
    expect(button).toContain("background:var(--s2l-ui-neutral-soft)");
    expect(button).toContain("opacity:1");
    const tab = rule('[role="tab"]:disabled');
    expect(tab).toContain("color:var(--s2l-ui-neutral-ink)");
    expect(tab).toContain("opacity:1");
    // Light tokens: #51465D on #F5EFFF, a contrast ratio above 4.5:1.
    expect(deckCss).toMatch(/--s2l-ui-neutral-soft:\s*#F5EFFF/);
    expect(deckCss).toMatch(/--s2l-ui-neutral-ink:\s*#51465D/);
  });
  it("lets the deck slide body scroll in the deck stylesheet, except on the drawing-step slide", async () => {
    // jsdom does not load this stylesheet; on staging its rule beat the component's own scroll class.
    const fsModule = "node:fs";
    const fs = (await import(/* @vite-ignore */ fsModule)) as { readFileSync(path: string, encoding: string): string };
    const css = fs.readFileSync("src/modules/teacher/styles/teacher-deck.css", "utf8");
    const bodyRules = css.split(String.fromCharCode(10)).filter((line: string) => line.includes(".teacher-deck-presentation") && line.includes("> div > div:nth-child(3) {"));
    expect(bodyRules.length).toBeGreaterThanOrEqual(3);
    const base = bodyRules.filter((line: string) => !line.includes(".teacher-deck-drawing-slide"));
    for (const rule of base) expect(rule).not.toMatch(/overflow(-y)?:\s*hidden/);
    expect(base.some((rule: string) => /overflow-y:\s*auto/.test(rule) && rule.includes("overscroll-behavior: contain"))).toBe(true);
    const drawing = bodyRules.filter((line: string) => line.includes(".teacher-deck-drawing-slide"));
    expect(drawing.some((rule: string) => /overflow:\s*hidden/.test(rule))).toBe(true);
    // The card clips its corners, so its direct content box must not be the one that hides the text.
    expect(css).not.toMatch(/\.teacher-deck-presentation > main > section > div \{[^}]*overflow:\s*hidden/);
  });
});
