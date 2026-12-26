import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { PortalSessionProvider } from "../../../../shared/auth/PortalSessionContext";
import { backendApi } from "../../../../shared/api/backendApi";
import { authService } from "../../../school-manager/be1/services/authService";
import { aiWorkflowService } from "../../services/aiWorkflowService";
import { clearAiWorkflowSession } from "../../services/aiWorkflowSession";
import { getAiTaskMark } from "../../services/aiTaskStatus";
import { TeacherApiLessonPage } from "../TeacherApiLessonPage";

const storageKey = "sketch2life:teacher-ai-workflow:v1:teacher-1:org-1";
const account = { change: (_uid: string | null) => undefined as void };

const reply = {
  request_id: "req-1",
  suggestion: {
    title: "Giáo án về mèo",
    script_direction: "Mời trẻ kể điều đã quan sát.",
    drawing_steps_text: "1. Vẽ đầu\n2. Vẽ tai\n3. Vẽ đuôi",
    subject_learning_notes: "1. Mèo có bốn chân. 2. Mèo có đuôi.",
    activities: [{
      title: "Quan sát mèo",
      objective: "Gọi tên bộ phận",
      materials_text: "Giấy",
      preparation_text: "",
      instructions_text: "Cùng quan sát",
      observation_notes: "",
      safety_notes: "Không chạm vào mèo lạ",
      activity_kind: "indoor",
    }],
  },
} as never;

beforeEach(() => {
  sessionStorage.clear();
  window.sketch2lifeConfig = { organizationId: "org-1" };
  window.sketch2lifeAuth = { getIdToken: vi.fn(async () => "unit-test-token") } as never;
  vi.spyOn(authService, "getCurrentUser").mockReturnValue({ uid: "teacher-1" } as never);
  vi.spyOn(authService, "observe").mockImplementation((callback) => {
    account.change = (uid) => callback(uid ? ({ uid } as never) : null);
    account.change("teacher-1");
    return () => undefined;
  });
  vi.spyOn(backendApi, "assignments").mockResolvedValue({ assignments: [{ role: "teacher" }] } as never);
  vi.spyOn(backendApi, "lessons").mockResolvedValue({ items: [], next_cursor: null } as never);
});

afterEach(() => {
  cleanup();
  clearAiWorkflowSession();
  vi.restoreAllMocks();
  window.sketch2lifeAuth = undefined;
  window.sketch2lifeConfig = undefined;
});

const renderPage = () => render(
  <MemoryRouter initialEntries={["/teacher/t02-lesson-authoring?new=1"]}><PortalSessionProvider><TeacherApiLessonPage /></PortalSessionProvider></MemoryRouter>,
);

// The public lesson search on the same page has its own "Chủ đề" field.
const field = (label: RegExp) => screen.getByLabelText(label, { selector: "form.teacher-lesson-form *" }) as HTMLInputElement;
const type = (label: RegExp, value: string) => fireEvent.change(field(label), { target: { value } });
const askButton = () => screen.getByRole("button", { name: /Gợi ý giáo án bằng AI|Đang tạo bản nháp/ }) as HTMLButtonElement;
const createButton = () => screen.getByRole("button", { name: /Tạo giáo án/ }) as HTMLButtonElement;

async function fillRequest() {
  type(/^Chủ đề/, "Con mèo");
  fireEvent.click(within(document.querySelector("form.teacher-lesson-form") as HTMLElement).getByRole("combobox", { name: /Nhóm tuổi/ }));
  fireEvent.click(await screen.findByRole("option", { name: "36–71 tháng" }));
  type(/^Đối tượng cần vẽ/, "con mèo");
  type(/^Mục tiêu học tập/, "Quan sát");
}

function deferredSuggestion() {
  let finish: () => void = () => undefined;
  const spy = vi.spyOn(aiWorkflowService, "suggestLessonPlan").mockImplementation(
    () => new Promise((resolve) => { finish = () => resolve(reply); }),
  );
  return { spy, finish: () => act(async () => { finish(); }) };
}

async function suggest() {
  const spy = vi.spyOn(aiWorkflowService, "suggestLessonPlan").mockResolvedValue(reply);
  renderPage();
  await fillRequest();
  fireEvent.click(askButton());
  await screen.findByDisplayValue("Giáo án về mèo");
  return spy;
}

describe("AI suggestion inside the lesson form", () => {
  it.each(["Phiên đăng nhập đã hết hạn. Hãy đăng nhập lại.", "Chưa thể hoàn tất lúc này. Hãy thử lại sau."])(
    "shows the suggestion service message %s", async (message) => {
      vi.spyOn(aiWorkflowService, "suggestLessonPlan").mockRejectedValue(new Error(message));
      renderPage();
      await fillRequest();
      fireEvent.click(askButton());
      expect(await screen.findByText(message)).toBeTruthy();
    },
  );

  it("lists what is missing and sends nothing", () => {
    const spy = vi.spyOn(aiWorkflowService, "suggestLessonPlan");
    renderPage();
    fireEvent.click(askButton());
    expect(screen.getByRole("alert").textContent).toContain("Nhập chủ đề.");
    expect(screen.getByRole("alert").textContent).toContain("Chọn nhóm tuổi.");
    expect(spy).not.toHaveBeenCalled();
  });

  it("treats Enter in an AI field as asking for a suggestion, not as saving the lesson", async () => {
    const save = vi.spyOn(backendApi, "createLesson");
    const spy = vi.spyOn(aiWorkflowService, "suggestLessonPlan").mockResolvedValue(reply);
    renderPage();
    await fillRequest();
    fireEvent.keyDown(field(/^Số hoạt động/), { key: "Enter" });
    await screen.findByDisplayValue("Giáo án về mèo");
    expect(spy).toHaveBeenCalledTimes(1);
    expect(save).not.toHaveBeenCalled();
  });

  it("fills the form, uses the middle age of the band and requires review before creating", async () => {
    const spy = await suggest();
    expect(spy.mock.calls[0][0]).toMatchObject({ topic: "Con mèo", target_age_months: 54, activity_count: 1 });
    expect(field(/Các bước hướng dẫn vẽ/).value).toContain("Bước 1: Vẽ đầu — vị trí: trên trang vẽ");
    expect(field(/Ghi chú kiến thức/).value).toBe("Mèo có bốn chân.\nMèo có đuôi.");
    expect(createButton().disabled).toBe(true);

    const review = screen.getByRole("checkbox", { name: /Tôi đã đọc và rà soát/ });
    fireEvent.click(review);
    expect(createButton().disabled).toBe(false);

    expect(screen.getByText(/Nên viết 4 câu/)).toBeTruthy();
    expect(createButton().disabled).toBe(false);
    type(/Ghi chú kiến thức/, "Đã sửa");
    expect(createButton().disabled).toBe(true);
  });

  it("asks before replacing content that is already in the form", async () => {
    const spy = await suggest();
    fireEvent.click(askButton());
    const dialog = screen.getByRole("dialog", { name: "Thay nội dung đang có bằng gợi ý AI?" });
    fireEvent.click(within(dialog).getByRole("button", { name: "Giữ nội dung" }));
    expect(spy).toHaveBeenCalledTimes(1);
  });

  it("keeps the running request and its result while the Teacher is on another screen", async () => {
    const { spy, finish } = deferredSuggestion();
    const view = renderPage();
    await fillRequest();
    fireEvent.click(askButton());
    view.unmount();

    const back = renderPage();
    expect(field(/^Chủ đề/).value).toBe("Con mèo");
    expect(askButton().disabled).toBe(true);
    expect(createButton().disabled).toBe(true);
    expect(getAiTaskMark("suggestion")?.status).toBe("pending");
    back.unmount();

    await finish();
    renderPage();
    expect(screen.getByDisplayValue("Giáo án về mèo")).toBeTruthy();
    expect(spy).toHaveBeenCalledTimes(1);
    expect(window.localStorage.length).toBe(0);
    expect(JSON.parse(sessionStorage.getItem(storageKey) ?? "{}").busy).toBe("");
  });

  it("clears the draft on sign-out and ignores a result that arrives afterwards", async () => {
    const { finish } = deferredSuggestion();
    renderPage();
    await fillRequest();
    fireEvent.click(askButton());
    act(() => account.change(null));
    expect(field(/^Chủ đề/).value).toBe("");
    expect(sessionStorage.getItem(storageKey)).toBeNull();
    await finish();
    expect(screen.queryByDisplayValue("Giáo án về mèo")).toBeNull();
    // The session store watches the account once per tab: sign back in for the next test.
    act(() => account.change("teacher-1"));
  });

  it("restores a draft only for the same account and organization and reports an interrupted request", () => {
    const draft = {
      locale: "vi-VN", title: "Bản nháp đã lưu", topic: "Chủ đề đã lưu", target_age_band_ref: "", target_age_band_version: 0,
      objectives: [""], drawing_subject: "", drawing_steps_text: "", subject_learning_notes: "", script_direction: null,
      script_following_allowed: false,
      activities: [{ title: "", objective: "", materials_text: "", preparation_text: "", instructions_text: "", observation_notes: "", safety_notes: "", activity_kind: "outdoor" }],
    };
    sessionStorage.setItem(storageKey, JSON.stringify({ lessonDraft: draft, busy: "suggestion" }));
    sessionStorage.setItem("sketch2life:teacher-ai-workflow:v1:teacher-2:org-2", JSON.stringify({ lessonDraft: { ...draft, topic: "Tài khoản khác" } }));
    renderPage();
    expect(field(/^Chủ đề/).value).toBe("Chủ đề đã lưu");
    expect(screen.getByRole("alert").textContent).toContain("Trang đã tải lại khi yêu cầu đang xử lý");
    expect(askButton().disabled).toBe(false);
  });

  it("reuses the idempotency key when creating is retried after leaving the screen, then drops the draft", async () => {
    const save = vi.spyOn(backendApi, "createLesson").mockRejectedValue(new Error("network"));
    vi.spyOn(aiWorkflowService, "suggestLessonPlan").mockResolvedValue(reply);
    const view = renderPage();
    await fillRequest();
    fireEvent.click(askButton());
    await screen.findByDisplayValue("Giáo án về mèo");
    fireEvent.click(screen.getByRole("checkbox", { name: /Tôi đã đọc và rà soát/ }));
    fireEvent.click(createButton());
    await waitFor(() => expect(save).toHaveBeenCalledTimes(1));
    view.unmount();

    renderPage();
    fireEvent.click(createButton());
    await waitFor(() => expect(save).toHaveBeenCalledTimes(2));
    expect(save.mock.calls[1][2]).toBe(save.mock.calls[0][2]);
  });
});
