import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, createEvent, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";

vi.mock("react-konva", () => import("../../canvas/__mocks__/react-konva"));
vi.mock("../../canvas/useCanvasImage", () => ({ useCanvasImage: () => null, preloadCanvasImages: async () => {}, clearCanvasImageCache: () => {} }));

import { teacherOccurrenceApi, type Occurrence, type PlanRevision } from "../../../../shared/api/teacherOccurrenceApi";
import { teacherPresentationApi, type LessonPresentation, type PresentationRevision } from "../../../../shared/api/teacherPresentationApi";
import type { CanvasText } from "../../canvas/canvasTypes";
import { TeacherSlidesPage } from "../TeacherSlidesPage";

const hash = "a".repeat(64);
const occurrence: Occurrence = { contract: "LessonOccurrenceV1", occurrence_id: "occ-1", class_id: "class-1", title: "Buổi vẽ", scheduled_date: null, state: "APPROVED", revision: 1, responsible_teacher_ref: "teacher-1", lesson_version_ref: null, lesson_version_no: null, approved_plan: { revision_no: 2, plan_hash: hash, approved_at: "2026-11-25T00:00:00Z" }, sample_video: { slot_state: "AVAILABLE", claimed_at: null, run_ref: null }, created_at: "2026-11-25T00:00:00Z" };
const plan: PlanRevision = { contract: "LessonPlanRevisionV1", occurrence_id: "occ-1", plan_revision_id: "plan-rev-2", revision_no: 2, state: "APPROVED", content_hash: hash, document_revision_ref: null, objectives: [], teacher_direction: "", safety_notes: null, lesson_version_ref: null, lesson_version_no: null, activities: [], created_at: "2026-11-25T00:00:00Z", approved_at: "2026-11-25T00:00:00Z", supersedes_revision_no: null };
type Slide = PresentationRevision["slides"][number];
const blockSlide = (index = 0): Slide => ({ slide_id: `slide-${index + 1}`, position: index + 1, title: index ? `Trang ${index + 1}` : "Con mèo", body_text: "Cùng quan sát", media: null, media_state: null });
const head = (slides: Slide[]): PresentationRevision => ({ contract: "LessonPresentationRevisionV1", revision_no: 1, base_revision_no: null, state: "DRAFT", aspect_ratio: "16:9", source_state: "CURRENT", stale_reasons: [], plan_revision_no: 2, plan_content_hash: hash, content_hash: hash, slides, created_at: "2026-11-25T00:00:00Z", readied_at: null });
const deck = (slides: Slide[]): LessonPresentation => ({ contract: "LessonPresentationV1", presentation_id: "pres-1", occurrence_id: "occ-1", revision: 2, head_revision_no: 1, ready_revision_no: null, source_state: "CURRENT", stale_reasons: [], presentable: false, head: head(slides) });
const DRAFT_KEY = "s2l.slides-draft.occ-1";

const page = () => render(<MemoryRouter initialEntries={["/teacher/t02-presentation?occurrence=occ-1"]}><TeacherSlidesPage /></MemoryRouter>);
const rail = () => screen.getByRole("complementary", { name: "Danh sách slide" });
/** Slides listed: the page rail, or the full-screen editor's filmstrip once a free slide is opened (Phase 5). */
const railCount = () => rail().querySelectorAll('[data-testid^="editor-filmstrip-tile-"]').length;
/** "Slide n / m" of the current slide: the page's heading, or the full-screen editor's top bar (Phase 5). */
const position = () => document.querySelector('[data-testid="editor-slide-position"]')?.textContent?.split(" · ")[0] ?? screen.getByRole("heading", { name: /^Slide \d+ \/ \d+$/ }).textContent;
/** The name under the current filmstrip thumbnail. */
const currentName = async () => (await screen.findByRole("button", { name: /^Slide \d+:/, current: true })).getAttribute("aria-label")!.replace(/^Slide \d+: /, "");
const saveButton = () => screen.getAllByRole("button", { name: "Lưu (Ctrl+S)" })[0] as HTMLButtonElement;
const ctrlZ = () => fireEvent.keyDown(document.body, { key: "z", ctrlKey: true });

beforeEach(() => {
  window.localStorage.removeItem(DRAFT_KEY);
  sessionStorage.clear();
  window.sketch2lifeConfig = { organizationId: "org-1" };
  window.sketch2lifeAuth = { getIdToken: vi.fn(async () => "token") } as never;
  vi.spyOn(teacherOccurrenceApi, "get").mockResolvedValue({ data: occurrence, etag: '"1"', notModified: false });
  vi.spyOn(teacherOccurrenceApi, "getPlan").mockResolvedValue({ data: plan, etag: '"2"', notModified: false });
  vi.spyOn(teacherPresentationApi, "guideSlideSubjects").mockResolvedValue([]);
});
afterEach(() => { cleanup(); vi.restoreAllMocks(); window.localStorage.removeItem(DRAFT_KEY); window.sketch2lifeAuth = undefined; window.sketch2lifeConfig = undefined; });

// The media and AI drawing tools are off for teachers; these tests keep them working behind their switch.
beforeEach(() => { vi.stubEnv("VITE_SLIDE_MEDIA_TOOLS", "1"); });

describe("Teacher slides page: ready-made lesson decks", () => {
  /** jsdom has no DragEvent: the library MIME type is put on the data transfer by hand. */
  const dragCardTo = (card: Element, target: Element) => {
    fireEvent.dragStart(card, { dataTransfer: { setData: () => {}, effectAllowed: "" } });
    for (const kind of ["dragOver", "drop"] as const) {
      const event = createEvent[kind](target);
      Object.defineProperty(event, "dataTransfer", { value: { types: ["application/x-sketch2life-library"], dropEffect: "none" } });
      fireEvent(target, event);
    }
  };

  it("a lesson card dropped on a filmstrip tile inserts its slides after that tile and one undo removes them all", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([blockSlide(0), blockSlide(1), blockSlide(2)]));
    page();
    await screen.findByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
    fireEvent.click(screen.getByTestId("editor-leftpanel-tab-lessons"));
    const library = screen.getByTestId("editor-leftpanel");
    const card = within(library).getByRole("listitem", { name: "Vẽ con cá" });
    expect(railCount()).toBe(3);
    dragCardTo(card, screen.getByTestId("editor-filmstrip-tile-slide-1"));
    expect(railCount()).toBe(10);
    // jsdom has no layout, so the pointer is read as the right half: the lesson lands after the first tile.
    const names = Array.from(rail().querySelectorAll('[data-testid^="editor-filmstrip-tile-"]')).map((el) => el.getAttribute("data-testid"));
    expect(names[0]).toBe("editor-filmstrip-tile-slide-1");
    expect(names.slice(1, 8).every((name) => name?.includes("-local-"))).toBe(true);
    expect(names.at(-2)).toBe("editor-filmstrip-tile-slide-2");
    expect(names.at(-1)).toBe("editor-filmstrip-tile-slide-3");
    ctrlZ();
    expect(railCount()).toBe(3);
  });

  it("a layout card dropped between filmstrip tiles adds one slide at that index with one undo", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([blockSlide(0), blockSlide(1), blockSlide(2)]));
    page();
    await screen.findByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
    fireEvent.click(screen.getByTestId("editor-leftpanel-tab-lessons"));
    const card = within(screen.getByTestId("editor-leftpanel")).getByRole("button", { name: /^Hai cột/ });
    expect(card.getAttribute("draggable")).toBe("true");
    dragCardTo(card, screen.getByTestId("editor-filmstrip-tile-slide-2"));
    expect(railCount()).toBe(4);
    const names = Array.from(rail().querySelectorAll('[data-testid^="editor-filmstrip-tile-"]')).map((el) => el.getAttribute("data-testid"));
    expect(names.slice(0, 2)).toEqual(["editor-filmstrip-tile-slide-1", "editor-filmstrip-tile-slide-2"]);
    expect(names[2]).toContain("-local-");
    expect(names[3]).toBe("editor-filmstrip-tile-slide-3");
    ctrlZ();
    expect(railCount()).toBe(3);
  });

  it("inserts a complete library lesson, copies from the filmstrip and undoes each action as a group", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([blockSlide()]));
    page();
    await screen.findByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
    fireEvent.click(screen.getByTestId("editor-leftpanel-tab-lessons"));
    const library = screen.getByTestId("editor-leftpanel");
    fireEvent.click(within(library).getByRole("button", { name: "Xem bài: Vẽ con cá" }));
    fireEvent.click(within(library).getByRole("button", { name: /^Dùng cả bài/ }));
    expect(railCount()).toBe(8);
    const tile = within(rail()).getByRole("button", { name: "Slide 2: Vẽ con cá" });
    fireEvent.keyDown(tile, { key: "c", ctrlKey: true });
    fireEvent.keyDown(tile, { key: "v", ctrlKey: true });
    expect(railCount()).toBe(9);
    expect(within(rail()).getByRole("button", { name: "Slide 3: Vẽ con cá" })).toBeTruthy();
    await waitFor(() => expect(window.localStorage.getItem(DRAFT_KEY)).not.toBeNull(), { timeout: 3000 });
    ctrlZ();
    expect(railCount()).toBe(8);
    ctrlZ();
    expect(railCount()).toBe(1);
    expect(saveButton().disabled).toBe(true);
    expect(window.localStorage.getItem(DRAFT_KEY)).toBeNull();
    window.localStorage.removeItem("sketch2life.slides.clipboard");
  });
  it("an empty topic builds “bài vẽ”", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([]));
    page();
    fireEvent.click(await screen.findByRole("button", { name: "Vẽ theo từng bước · 8 slide" }));
    const dialog = await screen.findByRole("dialog", { name: "Bài học có sẵn" });
    fireEvent.click(within(dialog).getByRole("button", { name: "Thêm 8 slide" }));
    expect(await currentName()).toBe("Hôm nay chúng ta vẽ bài vẽ");
    const heading = document.querySelector('[data-konva="Text"][data-text="Hôm nay chúng ta vẽ bài vẽ"]');
    expect(heading).not.toBeNull();
    expect((heading as HTMLElement).getAttribute("data-text")).not.toMatch(/\{topic\}/);
  });

  it("an empty deck offers the three lessons; a card opens the dialog preselected, without the replace choice", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([]));
    page();
    const empty = await screen.findByRole("region", { name: "Bắt đầu với bài học có sẵn" });
    expect(within(empty).getByRole("button", { name: "Bài mẫu" })).toBeTruthy();
    const cards = within(empty).getAllByRole("button", { name: /· \d+ slide/ });
    expect(cards.map((card) => card.getAttribute("aria-label"))).toEqual(["Vẽ theo từng bước · 8 slide", "Quan sát và gọi tên · 7 slide", "Ôn tập vui · 6 slide"]);
    fireEvent.click(cards[1]);
    const dialog = await screen.findByRole("dialog", { name: "Bài học có sẵn" });
    expect(within(dialog).getByRole("button", { name: /^Quan sát và gọi tên/ }).getAttribute("aria-pressed")).toBe("true");
    expect(within(dialog).queryByRole("radio", { name: "Thay thế bài hiện tại" })).toBeNull();
    fireEvent.click(within(dialog).getByRole("button", { name: "Thêm 7 slide" }));
    expect(railCount()).toBe(7);
    expect(position()).toBe("Slide 1 / 7");
    expect(screen.getByText("Đã thêm 7 slide")).toBeTruthy();
    expect(await currentName()).toBe("Quan sát và gọi tên bài vẽ");
    const texts = Array.from(document.querySelectorAll('[data-konva="Text"]')).map((el) => el.getAttribute("data-text") ?? "");
    expect(texts.every((value) => (value as CanvasText["text"]).length <= 600)).toBe(true);
  });
});
