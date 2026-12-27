import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { M01PublicationReviewPage } from "../ManagerScreens";
import {
  backendApi,
  type AccessGrant,
  type AccessGrantPage,
  type TeacherLessonDetail,
} from "../../../../shared/api/backendApi";
import { teacherLessonIllustrationApi } from "../../../../shared/api/teacherLessonIllustrationApi";
import { aiWorkflowService } from "../../../teacher/services/aiWorkflowService";
import { guideApi } from "../../../../shared/guides/guideApi";

const mocks = vi.hoisted(() => ({
  listSvgCatalogAssets: vi.fn(),
  getSvgCatalogAsset: vi.fn(),
}));

vi.mock("../../../../shared/api/teacherSvgCatalogApi", async () => ({
  ...(await vi.importActual("../../../../shared/api/teacherSvgCatalogApi")),
  listSvgCatalogAssets: mocks.listSvgCatalogAssets,
  getSvgCatalogAsset: mocks.getSvgCatalogAsset,
}));

const nestAsset = {
  catalog_entry_id: "svg-1",
  title_vi: "Tổ chim",
  topic_key: "to-chim",
  readiness: "STROKE_READY",
  review_state: "APPROVED",
  document: { schema_version: "1", view_box: "0 0 10 10", paths: [{ path_id: "p1", d: "M0 0L5 5", fill: null, stroke: null, stroke_width: 1 }] },
};
const nestStrokes = {
  viewbox: [0, 0, 100, 100],
  strokes: [{ kind: "circle", cx: 50, cy: 50, r: 20, stroke: "#203228", stroke_width: 2 }],
  source: "catalog",
  sha256: "a".repeat(64),
};

const grant = (id: string): AccessGrant => ({
  contract: "LessonAccessGrantV1",
  access_grant_id: "grant-" + id,
  lesson_id: "lesson-" + id,
  lesson_title: "Giáo án " + id,
  version_id: "version-" + id,
  version_no: 3,
  audience_kind: "PUBLIC",
  audience_ref: null,
  capability: "VIEW",
  state: "PENDING_REVIEW",
  granted_by: "teacher-1",
  approved_by: null,
  approved_at: null,
  expires_at: null,
  revoked_at: null,
  revision: 3,
});

const lessonFor = (id: string): TeacherLessonDetail => ({
  contract: "LessonDetailV1",
  lesson_id: "lesson-" + id,
  organization_id: "org-test",
  owner_kind: "ORGANIZATION",
  created_by: "teacher-1",
  state: "ACTIVE",
  visibility: "PUBLIC",
  moderation_state: "VISIBLE",
  current_version: {
    contract: "LessonVersionV1",
    lesson_id: "lesson-" + id,
    version_id: "version-" + id,
    version_no: 1,
    review_state: "PENDING_REVIEW",
    structured_content_hash: "hash-" + id,
    source_document_revision_id: null,
    authored_principal_ref: "teacher-1",
    created_at: "2026-11-19T00:00:00Z",
    content: {
      locale: "vi-VN",
      title: "Giáo án mẫu " + id,
      topic: "Con vật",
      target_age_band_ref: "age-band-test",
      target_age_band_version: 1,
      objectives: ["Quan sát"],
      drawing_subject: "Con mèo",
      drawing_steps_text: "Vẽ đầu",
      subject_learning_notes: "Ghi chú",
      script_direction: null,
      script_following_allowed: false,
      activities: [],
    },
  },
  revision: 1,
  created_at: "2026-11-19T00:00:00Z",
  updated_at: "2026-11-19T00:00:00Z",
});

const grantPage = (items: AccessGrant[], next: string | null): AccessGrantPage => ({
  contract: "LessonAccessGrantPageV1",
  items,
  next_cursor: next,
});

beforeEach(() => {
  window.sketch2lifeConfig = { organizationId: "org-test" };
  window.sketch2lifeAuth = {
    signIn: vi.fn(async () => undefined),
    getIdToken: vi.fn(async () => "unit-test-id-token"),
    signOut: vi.fn(async () => undefined),
  };
  vi.spyOn(backendApi, "assignments").mockResolvedValue({
    assignments: [{ role: "school_admin", active: true }],
  } as unknown as Awaited<ReturnType<typeof backendApi.assignments>>);
  vi.spyOn(backendApi, "teacherLesson").mockImplementation(async (_organizationId, lessonId) =>
    lessonFor(lessonId.replace("lesson-", "")),
  );
  mocks.listSvgCatalogAssets.mockReset().mockResolvedValue({ items: [], total: 0 });
  mocks.getSvgCatalogAsset.mockReset().mockResolvedValue(nestAsset);
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  delete window.sketch2lifeConfig;
  delete window.sketch2lifeAuth;
});

describe("School Manager public review queue", () => {
  it("loads the next cursor page and merges the grants by id", async () => {
    const list = vi.spyOn(backendApi, "accessGrants").mockImplementation(async (_organizationId, options) =>
      options?.cursor === "c2"
        ? grantPage([grant("2")], null)
        : grantPage([grant("1")], "c2"),
    );

    render(<M01PublicationReviewPage showToast={vi.fn()} />);

    expect(await screen.findByRole("button", { name: /^Giáo án 1/ })).toBeTruthy();
    fireEvent.click(await screen.findByRole("button", { name: "Tải thêm yêu cầu" }));
    expect(await screen.findByText("Giáo án 2", { selector: ".manager-review-item-copy strong" })).toBeTruthy();
    // The first page stays in the list: the second page was merged in, not swapped for it.
    expect(screen.getByText("Giáo án 1", { selector: ".manager-review-item-copy strong" })).toBeTruthy();
    expect(screen.getAllByText("Phiên bản 3", { selector: ".manager-review-item-copy span" })).toHaveLength(2);
    expect(screen.getByText("Công khai · Chờ duyệt")).toBeTruthy();
    expect(screen.queryByText("lesson-1", { selector: ".manager-review-item-copy strong" })).toBeNull();
    expect(screen.queryByText("lesson-2", { selector: ".manager-review-item-copy strong" })).toBeNull();
    expect(list).toHaveBeenLastCalledWith("org-test", {
      state: "PENDING_REVIEW",
      audience_kind: "PUBLIC",
      cursor: "c2",
    });
    expect(screen.queryByRole("button", { name: "Tải thêm yêu cầu" })).toBeNull();
  });

  it("uses a readable ordinal when the existing lesson read has no title", async () => {
    vi.spyOn(backendApi, "accessGrants").mockResolvedValue(grantPage([{ ...grant("1"), lesson_title: null }], null));
    vi.spyOn(backendApi, "teacherLesson").mockRejectedValue(new Error("private lesson read error"));

    render(<M01PublicationReviewPage showToast={vi.fn()} />);

    expect(await screen.findByRole("button", { name: /^Giáo án chờ duyệt 1/ })).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Giáo án chờ duyệt 1" })).toBeTruthy();
    expect(screen.queryByText("lesson-1")).toBeNull();
  });

  it("uses plain Vietnamese for approval and change-request toasts", async () => {
    const list = vi.spyOn(backendApi, "accessGrants").mockResolvedValue(grantPage([grant("1")], null));
    const decide = vi.spyOn(backendApi, "decideAccessGrant").mockResolvedValue({});
    const showToast = vi.fn();
    render(<M01PublicationReviewPage showToast={showToast} />);

    const confirm = await screen.findByRole("checkbox");
    await waitFor(() => expect(confirm.hasAttribute("disabled")).toBe(false));
    fireEvent.click(confirm);
    fireEvent.click(screen.getByRole("button", { name: "Duyệt công khai" }));
    await waitFor(() => expect(decide).toHaveBeenCalledTimes(1));
    expect(showToast).toHaveBeenCalledWith("Đã ghi nhận quyết định duyệt học liệu công khai.", "ok");

    // The decision reloads the queue, which rebuilds the form: wait for that before typing into it.
    await waitFor(() => expect(list).toHaveBeenCalledTimes(2));
    await waitFor(() => expect(screen.getByRole("checkbox").hasAttribute("disabled")).toBe(false));
    const reason = await screen.findByLabelText(/Lý do yêu cầu chỉnh sửa/);
    await waitFor(() => expect(reason.hasAttribute("disabled")).toBe(false));
    fireEvent.change(reason, { target: { value: "Cần bổ sung hướng dẫn." } });
    const sendBack = screen.getByRole("button", { name: "Yêu cầu chỉnh sửa" });
    await waitFor(() => expect(sendBack.hasAttribute("disabled")).toBe(false));
    fireEvent.click(sendBack);
    await waitFor(() => expect(decide).toHaveBeenCalledTimes(2));
    expect(showToast).toHaveBeenCalledWith("Đã gửi yêu cầu chỉnh sửa học liệu công khai.", "ok");
    expect(showToast.mock.calls.every(([text]) => !/\b(API|grant|PUBLIC)\b/.test(text))).toBe(true);
  });

  it("keeps the decision key for the same decision and changes it when the reason changes", async () => {
    vi.spyOn(backendApi, "accessGrants").mockResolvedValue(grantPage([grant("1")], null));
    const decide = vi.spyOn(backendApi, "decideAccessGrant").mockRejectedValue(new Error("Mất kết nối"));

    render(<M01PublicationReviewPage showToast={vi.fn()} />);

    const reason = await screen.findByLabelText(/Lý do yêu cầu chỉnh sửa/);
    await waitFor(() => expect(reason.hasAttribute("disabled")).toBe(false));
    const requestChanges = screen.getByRole("button", { name: /Yêu cầu chỉnh sửa/ });
    const submitWith = async (text: string, expectedCalls: number) => {
      fireEvent.change(reason, { target: { value: text } });
      await waitFor(() => expect(requestChanges.hasAttribute("disabled")).toBe(false));
      fireEvent.click(requestChanges);
      await waitFor(() => expect(decide).toHaveBeenCalledTimes(expectedCalls));
      await waitFor(() => expect(requestChanges.hasAttribute("disabled")).toBe(false));
    };

    await submitWith("A", 1);
    await submitWith("A", 2);
    await submitWith("B", 3);
    await submitWith("A", 4);

    const keys = decide.mock.calls.map((call) => call[4]);
    expect(keys[0]).toBeTruthy();
    expect(keys[1]).toBe(keys[0]);
    expect(keys[2]).not.toBe(keys[0]);
    expect(keys[3]).toBe(keys[0]);
  });

  it("keeps the decision key when the same approval is sent again after a failure", async () => {
    vi.spyOn(backendApi, "accessGrants").mockResolvedValue(grantPage([grant("1")], null));
    const decide = vi
      .spyOn(backendApi, "decideAccessGrant")
      .mockRejectedValueOnce(new Error("Mất kết nối"))
      .mockResolvedValue({});

    render(<M01PublicationReviewPage showToast={vi.fn()} />);

    const confirm = await screen.findByRole("checkbox");
    await waitFor(() => expect(confirm.hasAttribute("disabled")).toBe(false));
    fireEvent.click(confirm);
    const approve = screen.getByRole("button", { name: /Duyệt công khai/ });
    await waitFor(() => expect(approve.hasAttribute("disabled")).toBe(false));
    fireEvent.click(approve);
    await waitFor(() => expect(decide).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(approve.hasAttribute("disabled")).toBe(false));
    fireEvent.click(approve);
    await waitFor(() => expect(decide).toHaveBeenCalledTimes(2));

    expect(decide.mock.calls[0][2]).toBe("APPROVE");
    expect(decide.mock.calls[0][4]).toBeTruthy();
    expect(decide.mock.calls[1][4]).toBe(decide.mock.calls[0][4]);
  });

  it("shows the whole lesson read-only like the Teacher view, with the drawing, the picture and the slide preview (FEAT-116 items 18 and 18b)", async () => {
    vi.spyOn(backendApi, "accessGrants").mockResolvedValue(grantPage([{ ...grant("1"), version_no: 1 }], null));
    const base = lessonFor("1");
    vi.spyOn(backendApi, "teacherLesson").mockResolvedValue({
      ...base,
      current_version: {
        ...base.current_version,
        content: {
          ...base.current_version.content!,
          target_age_band_ref: "age-36-71-months-v1",
          script_direction: "Chim mẹ tìm cành khô",
          drawing_steps_text: ["Vẽ thân tổ", "Vẽ ba quả trứng", "Vẽ cành cây", "Vẽ chim mẹ"].join("\n"),
          illustration: { svg_catalog_entry_id: "guide:cat", svg_hidden: false, image_asset_ref: "upl_picture-1" },
          activities: [{
            title: "Khám phá vật liệu",
            objective: "Gọi tên vật liệu",
            materials_text: "Cành nhỏ",
            preparation_text: "Xếp khay",
            instructions_text: "Cho trẻ sờ",
            observation_notes: "Trẻ gọi đúng tên",
            safety_notes: "Không bỏ vào miệng",
            activity_kind: "outdoor",
          }],
        },
      },
    });
    const image = vi.spyOn(teacherLessonIllustrationApi, "image").mockResolvedValue(new Blob(["x"], { type: "image/png" }));
    const previewDrawing = vi.spyOn(aiWorkflowService, "previewDrawing").mockResolvedValue({ drawings: [nestStrokes, nestStrokes, nestStrokes, nestStrokes] });
    const guidePicture = vi.spyOn(guideApi, "photoUrl").mockResolvedValue("blob:guide-cat");
    const createUrl = vi.fn(() => "blob:lesson-picture");
    Object.assign(URL, { createObjectURL: createUrl, revokeObjectURL: vi.fn() });

    render(<M01PublicationReviewPage showToast={vi.fn()} />);

    expect(await screen.findByText("36–71 tháng")).toBeTruthy();
    expect(screen.getByText("Chim mẹ tìm cành khô")).toBeTruthy();
    expect(screen.getByText("Ngoài trời")).toBeTruthy();
    expect(screen.getByText("Trẻ gọi đúng tên")).toBeTruthy();
    expect(screen.getByText("Xếp khay")).toBeTruthy();
    expect(await screen.findByRole("img", { name: "Tranh minh họa của giáo án" })).toBeTruthy();
    expect(image).toHaveBeenCalledWith("org-test", "lesson-1", "upl_picture-1", expect.anything());
    // The privacy note stays: the picture is the Teacher's lesson picture, read from the lesson route, not child media.
    expect(screen.getByText(/không tải ảnh, video hay câu chuyện của trẻ/)).toBeTruthy();
    // Item 18b: the drawing is the picture of the guide the Teacher picked; the Manager page never lists the catalog for it.
    expect(await screen.findByRole("img", { name: "Hình vẽ mẫu: Mèo" })).toBeTruthy();
    expect(guidePicture).toHaveBeenCalledWith("ill_cat");
    expect(mocks.listSvgCatalogAssets).not.toHaveBeenCalled();
    // Edit tools of the Teacher view stay hidden: no picker, no search, no upload, no delete.
    expect(screen.queryByRole("button", { name: /Đổi hình vẽ|Chọn hình vẽ|Ẩn hình vẽ|Tải ảnh|Xóa/ })).toBeNull();
    expect(screen.queryByRole("searchbox")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: /Xem trình chiếu/ }));
    const deck = await screen.findByRole("dialog", { name: "Trình chiếu Sketch Deck" });
    expect(within(deck).getByText(/Chờ duyệt công khai · Quản lý trường xem/)).toBeTruthy();
    // The drawing slide shows the step text and the same strokes the Teacher sees.
    fireEvent.keyDown(window, { key: "ArrowRight" });
    expect(await within(deck).findByRole("heading", { name: "Các bước vẽ" })).toBeTruthy();
    expect(within(deck).getByText("Vẽ thân tổ")).toBeTruthy();
    expect(await within(deck).findByRole("img", { name: /Minh họa nét vẽ cho .*bước 1 trên 4/ })).toBeTruthy();
    expect(previewDrawing).toHaveBeenCalledWith("Con mèo", 4);
    expect(within(deck).queryByText(/Bài này chưa có hình vẽ mẫu/)).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Đóng trình chiếu" }));
    await waitFor(() => expect(screen.queryByRole("dialog", { name: "Trình chiếu Sketch Deck" })).toBeNull());
  });

  it("keeps the review usable when the drawing cannot be read (FEAT-116 item 18b)", async () => {
    vi.spyOn(backendApi, "accessGrants").mockResolvedValue(grantPage([{ ...grant("1"), version_no: 1 }], null));
    const base = lessonFor("1");
    vi.spyOn(backendApi, "teacherLesson").mockResolvedValue({
      ...base,
      current_version: {
        ...base.current_version,
        content: { ...base.current_version.content!, drawing_steps_text: ["Vẽ đầu", "Vẽ tai", "Vẽ thân", "Vẽ đuôi"].join("\n") },
      },
    });
    const guidePicture = vi.spyOn(guideApi, "photoUrl").mockRejectedValue(new Error("not found"));
    vi.spyOn(aiWorkflowService, "previewDrawing").mockRejectedValue(new Error("not found"));

    render(<M01PublicationReviewPage showToast={vi.fn()} />);

    expect(await screen.findByText("Vẽ đuôi")).toBeTruthy();
    // No picked drawing: the page asks for the guide picture that matches the words of the lesson, as the Teacher view does.
    await waitFor(() => expect(guidePicture).toHaveBeenCalledWith("ill_cat"));
    expect(screen.queryByRole("img", { name: /Hình vẽ mẫu/ })).toBeNull();
    expect(document.querySelector(".teacher-lesson-illustration-svg")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: /Xem trình chiếu/ }));
    const deck = await screen.findByRole("dialog", { name: "Trình chiếu Sketch Deck" });
    fireEvent.keyDown(window, { key: "ArrowRight" });
    expect(await within(deck).findByText(/Bài này chưa có hình vẽ mẫu/)).toBeTruthy();
    expect(deck.querySelector("svg, figure")).toBeNull();
    expect(screen.getByRole("button", { name: /Duyệt công khai/, hidden: true })).toBeTruthy();
  });

  it("gives the deck its layout, scrolling and theme on the Manager portal (FEAT-116 item 18)", async () => {
    // Vitest blanks imported CSS, so the files are read from disk. The Teacher stylesheet is not
    // loaded on /school routes; the deck imports its own stylesheet, scoped to both portals.
    const fsModule = "node:fs";
    const fs = (await import(/* @vite-ignore */ fsModule)) as { readFileSync(path: string, encoding: string): string };
    const component = fs.readFileSync("src/modules/teacher/components/TeacherDeckPresentation.tsx", "utf8");
    expect(component).toContain('import "../styles/teacher-deck.css"');
    const css = fs.readFileSync("src/modules/teacher/styles/teacher-deck.css", "utf8");
    const deckLines = css.split(String.fromCharCode(10)).filter((line: string) => line.includes(".teacher-deck-presentation"));
    expect(deckLines.length).toBeGreaterThan(40);
    for (const line of deckLines) expect(line).toContain(':is([data-portal="teacher"], [data-portal="school-be1"])');
    expect(deckLines.some((line: string) => line.includes("> div > div:nth-child(3) {") && /overflow-y:\s*auto/.test(line))).toBe(true);
    expect(css).toMatch(/position:\s*fixed/);
    expect(css).toMatch(/\[data-theme="dark"\] \.teacher-deck-presentation/);
    // No deck rule is left behind in the Teacher-only stylesheet.
    expect(fs.readFileSync("src/modules/teacher/styles/teacher-cozy.css", "utf8")).not.toContain(".teacher-deck-presentation");
  });
});
