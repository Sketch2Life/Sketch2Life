import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { GuideLessonPlayer } from "../GuideLessonPlayer";
import { GuideStepEditor } from "../GuideStepEditor";
import { guideApi, type GuideDoc, type Learning, type LearningStep, type Mark } from "../guideApi";
import { liveLearning } from "../guideLive";
import { moveToCloseup, setCloseup } from "../guideEditorLogic";

const ring = (label: string, x: number): Mark => ({ label, note: "", x, y: 0.1, w: 0.2, h: 0.2 });
const step = (patch: Partial<LearningStep> = {}): LearningStep => ({
  step_index: 3, term_vi: "tai", callout_vi: "Tai xoay để nghe rõ",
  knowledge: { core_vi: "Tai mèo nhọn.", more_vi: "Tai xoay được.", challenge_vi: "Con thấy gì?" },
  photo: { photo_id: "ill_cat", aspect: 1, marks: [ring("tai", 0.2), ring("tai", 0.6)], focus: null, origin: "illustration" },
  closeup: { photo_id: "gem_cat_03", aspect: 1, marks: [], focus: null, origin: "illustration" },
  videos: [], tour: [], ...patch,
});
const builtin = (item: LearningStep): Learning => ({ subject_id: "cat", steps: [item] });
const doc = (patch: Partial<GuideDoc> = {}): GuideDoc => ({ schema_version: "sketch2life.guide-customization.v1", subject_id: "cat", status: "DRAFT", uploads: {}, steps: [], ...patch });

afterEach(() => { cleanup(); vi.restoreAllMocks(); });

it("shows one large picture and switches to the whole drawing from the button below", () => {
  vi.spyOn(guideApi, "photoUrl").mockResolvedValue("blob:x");
  render(<GuideLessonPlayer step={step()} />);
  const toggle = screen.getByRole("button", { name: "Xem hình gốc" });
  expect(toggle.textContent).toContain("hình gốc");
  expect(document.querySelectorAll(".gp-pair .gp-frame")).toHaveLength(1);
  expect(document.querySelectorAll(".gp-main ellipse")).toHaveLength(0); // none on the close-up
  fireEvent.click(toggle);
  expect(screen.getByRole("button", { name: "Xem ảnh nhìn gần" }).textContent).toContain("nhìn gần");
  expect(document.querySelectorAll(".gp-main ellipse.gp-line")).toHaveLength(2);
});

it("an older guide with one picture and its own rings still shows that picture alone", () => {
  vi.spyOn(guideApi, "photoUrl").mockResolvedValue("blob:x");
  render(<GuideLessonPlayer step={step({ closeup: null, photo: { photo_id: "gem_cat_03", aspect: 1, marks: [ring("tai", 0.2)], focus: null } })} />);
  expect(screen.queryByRole("button", { name: /Xem/ })).toBeNull();
  expect(document.querySelectorAll(".gp-frame")).toHaveLength(1);
});

it("puts the selected step's reading cards beside the compact preview", () => {
  vi.spyOn(guideApi, "photoUrl").mockResolvedValue("blob:x");
  const host = document.createElement("div");
  document.body.append(host);
  try {
    render(<GuideLessonPlayer step={step()} compact readAloudHost={host} />);
    expect(host.textContent).toContain("Lời đọc của bước 3");
    expect(host.textContent).toContain("Tai mèo nhọn.");
    expect(host.querySelectorAll(".gp-lines li")).toHaveLength(3);
    expect(document.querySelector(".gp-chips")).toBeNull();
  } finally {
    host.remove();
  }
});

it("a teacher's rings land on the whole drawing and their own picture becomes the close-up, live", () => {
  const edited = doc({ steps: [{ step_index: 3, photo: { photo_id: "ill_cat", marks: [ring("tai trái", 0.3)] }, closeup: { photo_id: "up_a1" } }], uploads: { up_a1: { aspect: 1.5 } } });
  const live = liveLearning(builtin(step()), edited).steps[0];
  expect(live.photo?.marks.map((mark) => mark.label)).toEqual(["tai trái"]);
  expect(live.closeup).toMatchObject({ photo_id: "up_a1", aspect: 1.5, origin: "teacher", marks: [] });
});

it("an older draft that rings its own picture moves to the new way with one tap: the picture becomes the close-up", () => {
  const older = doc({ steps: [{ step_index: 3, photo: { photo_id: "gem_cat_03", marks: [ring("tai", 0.2)] } }] });
  expect(liveLearning(builtin(step()), older).steps[0].closeup).toBeNull();
  const moved = moveToCloseup(older, 3);
  expect(moved.steps[0]).toEqual({ step_index: 3, closeup: { photo_id: "gem_cat_03" } });
  expect(setCloseup(moved, 3, undefined).steps).toEqual([]);
});

it("the editor rings the whole drawing (no zoom tool), numbers the rings, and keeps the close-up apart", () => {
  vi.spyOn(guideApi, "photoUrl").mockResolvedValue("blob:x");
  const onChange = vi.fn();
  render(<GuideStepEditor builtin={builtin(step())} draft={doc()} stepIndex={3} onStep={() => undefined} onChange={onChange} onError={() => undefined} busy={false} />);
  expect(screen.getByText("Bộ phận nằm ở đâu trên hình?")).toBeTruthy();
  expect(screen.queryByRole("button", { name: /Phóng to/ })).toBeNull();
  expect(screen.getAllByRole("button", { name: /^[12]tai$/ })).toHaveLength(2);
  expect(screen.getByLabelText("Chọn ảnh nhìn gần")).toBeTruthy();
});

it("the editor offers to move an older draft to the new way instead of drawing on it", () => {
  vi.spyOn(guideApi, "photoUrl").mockResolvedValue("blob:x");
  const onChange = vi.fn();
  const older = doc({ steps: [{ step_index: 3, photo: { photo_id: "gem_cat_03", marks: [ring("tai", 0.2)] } }] });
  render(<GuideStepEditor builtin={builtin(step())} draft={older} stepIndex={3} onStep={() => undefined} onChange={onChange} onError={() => undefined} busy={false} />);
  fireEvent.click(screen.getByRole("button", { name: "Chuyển sang cách mới" }));
  expect(onChange).toHaveBeenCalledWith(expect.objectContaining({ steps: [{ step_index: 3, closeup: { photo_id: "gem_cat_03" } }] }));
});

it("lists the four spoken parts with what each is for, and a small button reads one in the chosen live voice", async () => {
  vi.spyOn(guideApi, "photoUrl").mockResolvedValue("blob:x");
  const say = vi.fn().mockResolvedValue(true);
  const live = { options: [{ voice_id: "vieneu-cloud/duyen-ha-my", label_vi: "Hà My" }], voiceId: "vieneu-cloud/duyen-ha-my", setVoiceId: vi.fn(), say, stop: vi.fn(), busy: false };
  const item = step({ knowledge: { core_vi: "Tai mèo nhọn.", more_vi: "Tai xoay được.", challenge_vi: "Con thấy gì?", answer_vi: "Tai quay về phía tiếng động." } });
  render(<GuideLessonPlayer step={item} live={live} />);
  for (const label of ["Đọc chính", "Đọc thêm", "Thử thách", "Đáp án"]) expect(screen.getByText(label)).toBeTruthy();
  expect(screen.getByText(/bé biết mình nghĩ đúng chưa/)).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Nghe đáp án" }));
  await waitFor(() => expect(say).toHaveBeenCalledWith("Tai quay về phía tiếng động."));
});

it("shows the typed answer to a challenge in the editor, with its purpose and a listen button", () => {
  vi.spyOn(guideApi, "photoUrl").mockResolvedValue("blob:x");
  const say = vi.fn();
  const live = { options: [], voiceId: "vieneu-cloud/hai-dang", setVoiceId: vi.fn(), say, stop: vi.fn(), busy: false };
  const item = step({ knowledge: { core_vi: "a", more_vi: "b", challenge_vi: "c", answer_vi: "Đây là đáp án." } });
  render(<GuideStepEditor builtin={builtin(item)} live={live} draft={doc()} stepIndex={3} onStep={() => undefined} onChange={() => undefined} onError={() => undefined} busy={false} />);
  expect((screen.getByDisplayValue("Đây là đáp án.") as HTMLTextAreaElement).value).toBe("Đây là đáp án.");
  fireEvent.click(screen.getAllByRole("button", { name: "Nghe đáp án" })[0]);
  expect(say).toHaveBeenCalledWith("Đây là đáp án.");
});

it("speak sends the bearer token and the text, and gives back an object URL", async () => {
  (window as unknown as { sketch2lifeAuth: unknown }).sketch2lifeAuth = { getIdToken: async () => "tok" };
  const seen: { auth?: string | null; body?: string } = {};
  vi.stubGlobal("fetch", async (_url: string, init: RequestInit) => {
    seen.auth = (init.headers as Headers).get("Authorization"); seen.body = String(init.body);
    return new Response(new Blob(["RIFF"]), { status: 200 });
  });
  URL.createObjectURL = () => "blob:voice";
  expect(await guideApi.speak("Chào bé.", "vieneu-cloud/hai-dang")).toBe("blob:voice");
  expect(seen.auth).toBe("Bearer tok");
  expect(JSON.parse(seen.body ?? "{}")).toEqual({ text: "Chào bé.", voice_id: "vieneu-cloud/hai-dang" });
  vi.unstubAllGlobals();
});
