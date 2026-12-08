import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { PortalSessionProvider } from "../../../../shared/auth/PortalSessionContext";
import { backendApi, type TeacherLessonDetail } from "../../../../shared/api/backendApi";
import { TeacherApiLessonPage } from "../TeacherApiLessonPage";
import { clearAiWorkflowSession } from "../../services/aiWorkflowSession";

vi.mock("../../../../shared/api/teacherSvgCatalogApi", async () => ({
  ...(await vi.importActual("../../../../shared/api/teacherSvgCatalogApi")),
  listSvgCatalogAssets: vi.fn(async () => ({ items: [], total: 0 })),
  getSvgCatalogAsset: vi.fn(),
}));

vi.mock("../../../../shared/api/teacherLessonIllustrationApi", () => ({
  teacherLessonIllustrationApi: { upload: vi.fn(), image: vi.fn() },
}));

const LESSON_ID = "8f1c2b7e-0000-4000-8000-000000000002";

function makeDetail(): TeacherLessonDetail {
  return {
    contract: "LessonDetailV1",
    lesson_id: LESSON_ID,
    organization_id: "org-test",
    owner_kind: "ORGANIZATION",
    created_by: "teacher-1",
    state: "ACTIVE",
    visibility: "PUBLIC",
    moderation_state: "VISIBLE",
    current_version: {
      contract: "LessonVersionV1",
      lesson_id: LESSON_ID,
      version_id: "lesson-v1",
      version_no: 1,
      review_state: "APPROVED",
      structured_content_hash: "a".repeat(64),
      source_document_revision_id: null,
      authored_principal_ref: "teacher-1",
      created_at: "2026-12-08T00:00:00Z",
      content: {
        locale: "vi-VN",
        title: "Bài con mèo",
        topic: "Động vật",
        target_age_band_ref: "age-36-71-months-v1",
        target_age_band_version: 1,
        objectives: ["Gọi tên con mèo"],
        drawing_subject: "Con mèo",
        drawing_steps_text: "Vẽ đầu tròn",
        subject_learning_notes: "Mèo có bốn chân",
        script_direction: null,
        script_following_allowed: false,
        activities: [],
      },
    },
    revision: 1,
    created_at: "2026-12-08T00:00:00Z",
    updated_at: "2026-12-08T00:00:00Z",
  } as unknown as TeacherLessonDetail;
}

function renderAt(entry: string) {
  return render(<MemoryRouter initialEntries={[entry]}><PortalSessionProvider><TeacherApiLessonPage /></PortalSessionProvider></MemoryRouter>);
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
  vi.spyOn(backendApi, "lessons").mockResolvedValue({
    contract: "LessonPageV1",
    items: [{ contract: "LessonSummaryV1", lesson_id: LESSON_ID, title: "Bài con mèo", topic: "Động vật", current_version_no: 1, review_state: "APPROVED", visibility: "PUBLIC", activity_count: 0, updated_at: "2026-12-08T00:00:00Z" }],
    next_cursor: null,
  } as unknown as Awaited<ReturnType<typeof backendApi.lessons>>);
});

afterEach(() => {
  clearAiWorkflowSession();
  cleanup();
  vi.restoreAllMocks();
  vi.clearAllMocks();
  delete window.sketch2lifeConfig;
  delete window.sketch2lifeAuth;
});

describe("Teacher lesson page opened from a link (FEAT-116 item 19)", () => {
  it("opens the lesson named by ?lesson= as a read-only page, without a click in the list", async () => {
    const teacherLesson = vi.spyOn(backendApi, "teacherLesson").mockResolvedValue(makeDetail());

    renderAt(`/teacher/t02-lesson-authoring?lesson=${LESSON_ID}`);

    const edit = await screen.findByRole("button", { name: "Chỉnh sửa" }) as HTMLButtonElement;
    await waitFor(() => expect(edit.disabled).toBe(false));
    expect(teacherLesson).toHaveBeenCalledWith("org-test", LESSON_ID);
    expect(screen.queryByRole("button", { name: /Mở Bài con mèo/ })).toBeNull();
  });

  it("ignores a ?lesson= value that is not an opaque reference and shows the list", async () => {
    const teacherLesson = vi.spyOn(backendApi, "teacherLesson").mockResolvedValue(makeDetail());

    renderAt("/teacher/t02-lesson-authoring?lesson=..%2Fother%20path");

    expect(await screen.findByRole("button", { name: /Mở Bài con mèo/ })).toBeTruthy();
    expect(teacherLesson).not.toHaveBeenCalled();
  });
});
