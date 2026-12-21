import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";

vi.mock("react-konva", () => import("../../canvas/__mocks__/react-konva"));
vi.mock("../../canvas/useCanvasImage", () => ({ useCanvasImage: () => null, preloadCanvasImages: async () => {}, clearCanvasImageCache: () => {} }));

import { teacherOccurrenceApi, type Occurrence, type PlanRevision } from "../../../../shared/api/teacherOccurrenceApi";
import { teacherPresentationApi, type LessonPresentation, type PresentationRevision } from "../../../../shared/api/teacherPresentationApi";
import type { CanvasBlock, CanvasText } from "../../canvas/canvasTypes";
import { TeacherSlidesPage } from "../TeacherSlidesPage";

const hash = "a".repeat(64);
const occurrence: Occurrence = { contract: "LessonOccurrenceV1", occurrence_id: "occ-1", class_id: "class-1", title: "Buổi vẽ", scheduled_date: null, state: "APPROVED", revision: 1, responsible_teacher_ref: "teacher-1", lesson_version_ref: null, lesson_version_no: null, approved_plan: { revision_no: 2, plan_hash: hash, approved_at: "2026-11-25T00:00:00Z" }, sample_video: { slot_state: "AVAILABLE", claimed_at: null, run_ref: null }, created_at: "2026-11-25T00:00:00Z" };
const plan: PlanRevision = { contract: "LessonPlanRevisionV1", occurrence_id: "occ-1", plan_revision_id: "plan-rev-2", revision_no: 2, state: "APPROVED", content_hash: hash, document_revision_ref: null, objectives: [], teacher_direction: "", safety_notes: null, lesson_version_ref: null, lesson_version_no: null, activities: [], created_at: "2026-11-25T00:00:00Z", approved_at: "2026-11-25T00:00:00Z", supersedes_revision_no: null };
type Slide = PresentationRevision["slides"][number];
const blockSlide = (index = 0): Slide => ({ slide_id: `slide-${index + 1}`, position: index + 1, title: index ? `Trang ${index + 1}` : "Con mèo", body_text: "Cùng quan sát", media: null, media_state: null });
const head = (slides: Slide[]): PresentationRevision => ({ contract: "LessonPresentationRevisionV1", revision_no: 1, base_revision_no: null, state: "DRAFT", aspect_ratio: "16:9", source_state: "CURRENT", stale_reasons: [], plan_revision_no: 2, plan_content_hash: hash, content_hash: hash, slides, created_at: "2026-11-25T00:00:00Z", readied_at: null });
const deck = (slides: Slide[]): LessonPresentation => ({ contract: "LessonPresentationV1", presentation_id: "pres-1", occurrence_id: "occ-1", revision: 2, head_revision_no: 1, ready_revision_no: null, source_state: "CURRENT", stale_reasons: [], presentable: false, head: head(slides) });
const many = (count: number) => Array.from({ length: count }, (_, index) => blockSlide(index));
const DRAFT_KEY = "s2l.slides-draft.occ-1";
const FULL = "Bài đã có đủ 100 slide. Hãy xóa bớt trước khi thêm.";

const page = () => render(<MemoryRouter initialEntries={["/teacher/t02-presentation?occurrence=occ-1"]}><TeacherSlidesPage /></MemoryRouter>);
const rail = () => screen.getByRole("complementary", { name: "Danh sách slide" });
/** Slides listed: the page rail, or the full-screen editor's filmstrip once a free slide is opened (Phase 5). */
const railCount = () => rail().querySelectorAll(".tsl-rail-item, .fst-tile").length;
/** "Slide n / m" of the current slide: the page's heading, or the full-screen editor's top bar (Phase 5). */
const position = () => document.querySelector(".esh-slide")?.textContent?.split(" · ")[0] ?? screen.getByRole("heading", { name: /^Slide \d+ \/ \d+$/ }).textContent;
const saveButton = () => screen.getAllByRole("button", { name: "Lưu bản nháp mới" })[0] as HTMLButtonElement;
const ctrlZ = () => fireEvent.keyDown(document.body, { key: "z", ctrlKey: true });

/** Opens "Thêm slide", then the first card "Bài học có sẵn"; the gallery closes and the deck dialog opens. */
async function openDecks() {
  fireEvent.click(within(rail()).getByRole("button", { name: "Thêm slide" }));
  const gallery = await screen.findByRole("dialog", { name: "Thêm slide" });
  fireEvent.click(within(gallery).getByRole("button", { name: "Bài học có sẵn" }));
  const dialog = await screen.findByRole("dialog", { name: "Bài học có sẵn" });
  expect(screen.queryByRole("dialog", { name: "Thêm slide" })).toBeNull();
  return dialog;
}

beforeEach(() => {
  window.localStorage.removeItem(DRAFT_KEY);
  window.sketch2lifeConfig = { organizationId: "org-1" };
  window.sketch2lifeAuth = { getIdToken: vi.fn(async () => "token") } as never;
  vi.spyOn(teacherOccurrenceApi, "get").mockResolvedValue({ data: occurrence, etag: '"1"', notModified: false });
  vi.spyOn(teacherOccurrenceApi, "getPlan").mockResolvedValue({ data: plan, etag: '"2"', notModified: false });
  vi.spyOn(teacherPresentationApi, "guideSlideSubjects").mockResolvedValue([]);
});
afterEach(() => { cleanup(); vi.restoreAllMocks(); window.localStorage.removeItem(DRAFT_KEY); window.sketch2lifeAuth = undefined; window.sketch2lifeConfig = undefined; });

describe("Teacher slides page: ready-made lesson decks", () => {
  it("appends deck A as 8 free slides after the last one, selects the first, and one Ctrl+Z removes all 8", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([blockSlide()]));
    page();
    await screen.findByRole("heading", { name: "Chỉnh sửa bản nháp" });
    const dialog = await openDecks();
    fireEvent.change(within(dialog).getByLabelText("Tên bài vẽ"), { target: { value: "con mèo" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Thêm 8 slide" }));

    expect(screen.queryByRole("dialog", { name: "Bài học có sẵn" })).toBeNull();
    expect(railCount()).toBe(9);
    expect(position()).toBe("Slide 2 / 9");
    expect(screen.getByText("Đã thêm 8 slide")).toBeTruthy();
    expect((await screen.findByLabelText("Tên slide") as HTMLInputElement).value).toBe("Hôm nay chúng ta vẽ con mèo");
    expect(within(rail()).getByRole("button", { name: "Slide 9: Giỏi lắm!" })).toBeTruthy();

    ctrlZ();
    expect(railCount()).toBe(1);
    expect(position()).toBe("Slide 1 / 1");
    expect(saveButton().disabled).toBe(true);
  });

  it("saves the insertion as one ADD_SLIDE per new slide, well inside 50 operations", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([blockSlide()]));
    const createRevision = vi.spyOn(teacherPresentationApi, "createRevision").mockResolvedValue(deck([blockSlide()]));
    page();
    await screen.findByRole("heading", { name: "Chỉnh sửa bản nháp" });
    const dialog = await openDecks();
    fireEvent.change(within(dialog).getByLabelText("Tên bài vẽ"), { target: { value: "con mèo" } });
    fireEvent.keyDown(within(dialog).getByLabelText("Tên bài vẽ"), { key: "Enter" });
    fireEvent.click(saveButton());
    await waitFor(() => expect(createRevision).toHaveBeenCalled());
    const ops = createRevision.mock.calls[0][2].operations;
    expect(ops).toHaveLength(8);
    expect(ops.length).toBeLessThanOrEqual(50);
    for (const op of ops) {
      expect(op.op).toBe("ADD_SLIDE");
      if (op.op !== "ADD_SLIDE") throw new Error("unexpected op");
      expect(op.after_slide_id).toBe("slide-1");
      expect(op.layout).toBe("FREE");
      expect(op.blocks).toHaveLength(1);
      expect(op.blocks?.[0].type).toBe("CANVAS");
      expect(op.title.length).toBeLessThanOrEqual(80);
    }
    const ids = ops.flatMap((op) => (op.op === "ADD_SLIDE" ? (op.blocks?.[0] as CanvasBlock).elements.map((el) => el.id) : []));
    expect(new Set(ids).size).toBe(ids.length);
  });

  it("replace swaps the whole deck after the inline warning, and one Ctrl+Z restores it", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([blockSlide(0), blockSlide(1)]));
    page();
    await screen.findByRole("heading", { name: "Chỉnh sửa bản nháp" });
    const dialog = await openDecks();
    fireEvent.click(within(dialog).getByRole("button", { name: /^Ôn tập vui/ }));
    fireEvent.click(within(dialog).getByRole("radio", { name: "Thay thế bài hiện tại" }));
    expect(within(dialog).getByText("Các slide hiện có sẽ bị thay thế. Bạn có thể hoàn tác.")).toBeTruthy();
    fireEvent.click(within(dialog).getByRole("button", { name: "Thêm 6 slide" }));

    expect(railCount()).toBe(6);
    expect(position()).toBe("Slide 1 / 6");
    expect(screen.queryByLabelText("Tiêu đề slide")).toBeNull();

    ctrlZ();
    expect(railCount()).toBe(2);
    expect((screen.getByLabelText("Tiêu đề slide") as HTMLTextAreaElement).value).toBe("Con mèo");
  });

  it("refuses to append to a 95-slide deck inside the open dialog, keeping the topic, and nothing changes", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck(many(95)));
    page();
    await screen.findByRole("heading", { name: "Chỉnh sửa bản nháp" });
    const dialog = await openDecks();
    fireEvent.change(within(dialog).getByLabelText("Tên bài vẽ"), { target: { value: "con mèo" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Thêm 8 slide" }));
    expect(within(dialog).getByRole("alert").textContent).toBe(FULL);
    expect(screen.getByRole("dialog", { name: "Bài học có sẵn" })).toBe(dialog);
    expect((within(dialog).getByLabelText("Tên bài vẽ") as HTMLInputElement).value).toBe("con mèo");
    expect(railCount()).toBe(95);
    expect(saveButton().disabled).toBe(true);
    expect(screen.queryByText("Đã thêm 8 slide")).toBeNull();
  });

  it("offers no replace over too many saved slides, with the replace note", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck(many(45)));
    page();
    await screen.findByRole("heading", { name: "Chỉnh sửa bản nháp" });
    const dialog = await openDecks();
    expect((within(dialog).getByRole("radio", { name: "Thay thế bài hiện tại" }) as HTMLInputElement).disabled).toBe(true);
    expect(within(dialog).getByText("Bài có quá nhiều slide đã lưu để thay thế một lần. Hãy xóa bớt slide cũ và lưu, hoặc chọn “Cuối bài”.")).toBeTruthy();
    expect(railCount()).toBe(45);
  });

  it("refuses an append whose save would pass 50 operations inside the dialog, with the existing message", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([blockSlide()]));
    const local = Array.from({ length: 43 }, (_, index) => ({ ...blockSlide(index + 1), slide_id: `local-${index}` }));
    window.localStorage.setItem(DRAFT_KEY, JSON.stringify({ baseRevision: 2, headRevisionNo: 1, savedAt: Date.now(), slides: [blockSlide(), ...local] }));
    page();
    fireEvent.click(await screen.findByRole("button", { name: "Khôi phục" }));
    expect(railCount()).toBe(44);
    const dialog = await openDecks();
    fireEvent.click(within(dialog).getByRole("button", { name: "Thêm 8 slide" }));
    expect(within(dialog).getByRole("alert").textContent).toMatch(/tối đa 50 thao tác/);
    expect(railCount()).toBe(44);
  });

  it("replace over unsaved changes is one undo step back to the edited slides", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([blockSlide(0), blockSlide(1)]));
    page();
    await screen.findByRole("heading", { name: "Chỉnh sửa bản nháp" });
    fireEvent.change(screen.getByLabelText("Tiêu đề slide"), { target: { value: "Mèo mướp" } });
    const dialog = await openDecks();
    fireEvent.click(within(dialog).getByRole("radio", { name: "Thay thế bài hiện tại" }));
    fireEvent.click(within(dialog).getByRole("button", { name: "Thêm 8 slide" }));
    expect(railCount()).toBe(8);
    ctrlZ();
    expect(railCount()).toBe(2);
    expect((screen.getByLabelText("Tiêu đề slide") as HTMLTextAreaElement).value).toBe("Mèo mướp");
    expect(saveButton().disabled).toBe(false);
    ctrlZ();
    expect((screen.getByLabelText("Tiêu đề slide") as HTMLTextAreaElement).value).toBe("Con mèo");
  });

  it("an empty topic builds “bài vẽ”", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([blockSlide()]));
    page();
    await screen.findByRole("heading", { name: "Chỉnh sửa bản nháp" });
    const dialog = await openDecks();
    fireEvent.click(within(dialog).getByRole("button", { name: "Thêm 8 slide" }));
    expect((await screen.findByLabelText("Tên slide") as HTMLInputElement).value).toBe("Hôm nay chúng ta vẽ bài vẽ");
    const heading = document.querySelector('[data-konva="Text"][data-text="Hôm nay chúng ta vẽ bài vẽ"]');
    expect(heading).not.toBeNull();
    expect((heading as HTMLElement).getAttribute("data-text")).not.toMatch(/\{topic\}/);
  });

  it("an empty deck offers the three lessons; a card opens the dialog preselected, without the replace choice", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([]));
    page();
    const empty = await screen.findByRole("region", { name: "Bắt đầu với bài học có sẵn" });
    const cards = within(empty).getAllByRole("button");
    expect(cards.map((card) => card.getAttribute("aria-label"))).toEqual(["Vẽ theo từng bước · 8 slide", "Quan sát và gọi tên · 7 slide", "Ôn tập vui · 6 slide"]);
    fireEvent.click(cards[1]);
    const dialog = await screen.findByRole("dialog", { name: "Bài học có sẵn" });
    expect(within(dialog).getByRole("button", { name: /^Quan sát và gọi tên/ }).getAttribute("aria-pressed")).toBe("true");
    expect(within(dialog).queryByRole("radio", { name: "Thay thế bài hiện tại" })).toBeNull();
    fireEvent.click(within(dialog).getByRole("button", { name: "Thêm 7 slide" }));
    expect(railCount()).toBe(7);
    expect(position()).toBe("Slide 1 / 7");
    expect(screen.getByText("Đã thêm 7 slide")).toBeTruthy();
    const first = (await screen.findByLabelText("Tên slide")) as HTMLInputElement;
    expect(first.value).toBe("Quan sát và gọi tên bài vẽ");
    const texts = Array.from(document.querySelectorAll('[data-konva="Text"]')).map((el) => el.getAttribute("data-text") ?? "");
    expect(texts.every((value) => (value as CanvasText["text"]).length <= 600)).toBe(true);
  });
});
