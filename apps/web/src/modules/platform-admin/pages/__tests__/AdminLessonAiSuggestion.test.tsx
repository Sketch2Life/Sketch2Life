import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { A01ContentModerationPage } from "../AdminScreens";

beforeEach(() => {
  window.sketch2lifeAuth = { getIdToken: async () => "synthetic-token" };
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  delete window.sketch2lifeAuth;
  window.sessionStorage.clear();
});
const response = (data: unknown, status = 200) =>
  new Response(JSON.stringify(data), { status, headers: { "Content-Type": "application/json" } });
const suggestion = {
  title: "Vẽ bướm",
  drawing_steps_text: "Vẽ thân, rồi vẽ cánh.",
  subject_learning_notes: "Bướm có bốn cánh.",
  activities: [
    { title: "Quan sát bướm", objective: "Nhận ra cánh bướm.", instructions_text: "Quan sát từ xa.", activity_kind: "outdoor" },
  ],
};

async function openEditor(aiResponse: () => Response) {
  const fetch = vi.fn(async (url: string, _init?: RequestInit) =>
    url.endsWith("/ai/lesson-plan-suggestions") ? aiResponse() : response({ items: [], total: 0 }),
  );
  vi.stubGlobal("fetch", fetch);
  render(
    <MemoryRouter>
      <A01ContentModerationPage />
    </MemoryRouter>,
  );
  fireEvent.click((await screen.findAllByRole("button", { name: /Soạn học liệu|Tạo học liệu/ }))[0]);
  return fetch;
}
const aiCalls = (fetch: Awaited<ReturnType<typeof openEditor>>) =>
  fetch.mock.calls.filter(([url]) => url.endsWith("/ai/lesson-plan-suggestions"));
const fill = (label: string, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
function fillRequest() {
  fill("Chủ đề", "Con bướm");
  fill("Mục tiêu (mỗi dòng một mục tiêu)", "Quan sát cánh bướm");
  fill("Chủ thể vẽ", "con bướm");
}
const askAi = () => fireEvent.click(screen.getByRole("button", { name: "Gợi ý bằng AI" }));

describe("Admin lesson AI suggestion", () => {
  it("offers only the preschool age band for a new lesson", async () => {
    await openEditor(() => response({ suggestion }));
    const band = screen.getByText("36–71 tháng", { selector: "option" }) as HTMLOptionElement;
    expect(band.value).toBe("age-36-71-months-v1");
    expect(band.selected).toBe(true);
    expect(screen.queryByText("6–8 tuổi")).toBeNull();
    expect(screen.queryByText("9–10 tuổi")).toBeNull();
  });

  it("does not call AI until topic, objective and drawing subject are entered", async () => {
    const fetch = await openEditor(() => response({ suggestion }));
    askAi();
    expect((await screen.findByRole("alert")).textContent).toContain("Nhập chủ đề");
    expect(aiCalls(fetch)).toHaveLength(0);
  });

  it("fills the draft form from the suggestion without saving it", async () => {
    const fetch = await openEditor(() => response({ suggestion }));
    fillRequest();
    askAi();
    await waitFor(() => expect(screen.getByDisplayValue("Vẽ thân, rồi vẽ cánh.")).toBeTruthy());
    expect(screen.getByDisplayValue("Vẽ bướm")).toBeTruthy();
    expect(screen.getByDisplayValue("Quan sát bướm")).toBeTruthy();
    expect(JSON.parse(String(aiCalls(fetch)[0][1]?.body))).toMatchObject({
      topic: "Con bướm",
      target_age_months: 54,
      objectives: ["Quan sát cánh bướm"],
      activity_count: 1,
    });
    expect(fetch.mock.calls.filter(([, init]) => init?.method === "POST")).toHaveLength(1);
  });

  it("keeps typed content when the author declines the overwrite", async () => {
    const fetch = await openEditor(() => response({ suggestion }));
    fillRequest();
    fill("Các bước hướng dẫn vẽ", "Bản tự soạn");
    vi.stubGlobal("confirm", vi.fn(() => false));
    askAi();
    expect(screen.getByDisplayValue("Bản tự soạn")).toBeTruthy();
    expect(aiCalls(fetch)).toHaveLength(0);
  });

  it("shows an error and keeps the form when AI is unavailable", async () => {
    await openEditor(() => response({ detail: { code: "MODAL_AI_NOT_ENABLED", message: "off" } }, 503));
    fillRequest();
    askAi();
    expect((await screen.findByRole("alert")).textContent).toContain("tạm thời chưa sẵn sàng");
    expect(screen.getByDisplayValue("Con bướm")).toBeTruthy();
  });
});
