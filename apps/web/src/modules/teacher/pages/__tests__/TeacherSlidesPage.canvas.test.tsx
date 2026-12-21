import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ReactNode } from "react";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";

/** react-konva double: div[data-konva] with data-id/data-text; the props of every node with an id are kept so tests can call its handlers. */
const registry = vi.hoisted(() => ({ props: {} as Record<string, Record<string, unknown>> }));
vi.mock("react-konva", () => {
  const node = (kind: string) => {
    const Node = ({ children, ...props }: Record<string, unknown> & { children?: ReactNode }) => {
      if (typeof props.id === "string") registry.props[props.id] = props;
      return <div data-konva={kind} data-id={props.id as string | undefined} data-text={kind === "Text" ? String(props.text ?? "") : undefined}>{children}</div>;
    };
    return Node;
  };
  return Object.fromEntries(["Stage", "Layer", "Group", "Rect", "Ellipse", "Line", "Arrow", "Star", "RegularPolygon", "Text", "Image", "Transformer"].map((k) => [k, node(k)]));
});

import { BackendApiError } from "../../../../shared/api/backendApi";
import { teacherOccurrenceApi, type Occurrence, type PlanRevision } from "../../../../shared/api/teacherOccurrenceApi";
import { teacherPresentationApi, type LessonPresentation, type PresentationRevision } from "../../../../shared/api/teacherPresentationApi";
import type { CanvasBlock, CanvasElement, CanvasText } from "../../canvas/canvasTypes";
import { clearEditorMemory } from "../../canvas/canvasEditorMemory";
import { TeacherSlidesPage } from "../TeacherSlidesPage";

const hash = "a".repeat(64);
const occurrence: Occurrence = { contract: "LessonOccurrenceV1", occurrence_id: "occ-1", class_id: "class-1", title: "Buổi vẽ", scheduled_date: null, state: "APPROVED", revision: 1, responsible_teacher_ref: "teacher-1", lesson_version_ref: null, lesson_version_no: null, approved_plan: { revision_no: 2, plan_hash: hash, approved_at: "2026-11-25T00:00:00Z" }, sample_video: { slot_state: "AVAILABLE", claimed_at: null, run_ref: null }, created_at: "2026-11-25T00:00:00Z" };
const plan: PlanRevision = { contract: "LessonPlanRevisionV1", occurrence_id: "occ-1", plan_revision_id: "plan-rev-2", revision_no: 2, state: "APPROVED", content_hash: hash, document_revision_ref: null, objectives: [], teacher_direction: "", safety_notes: null, lesson_version_ref: null, lesson_version_no: null, activities: [], created_at: "2026-11-25T00:00:00Z", approved_at: "2026-11-25T00:00:00Z", supersedes_revision_no: null };
type Slide = PresentationRevision["slides"][number];
const blockSlide: Slide = { slide_id: "slide-1", position: 1, title: "Con mèo", body_text: "Cùng quan sát", media: null, media_state: null };
const text = (id: string, extra: Partial<CanvasText> = {}): CanvasText => ({ id, type: "TEXT", x: 100, y: 100, w: 400, h: 80, rotation: 0, text: "Chào cả lớp", font: "SANS", font_size: 40, bold: false, italic: false, align: "left", color: "#1F2937", ...extra });
const canvasWith = (elements: CanvasElement[]): CanvasBlock => ({ type: "CANVAS", background: "#FFFFFF", elements });
const freeSlide = (elements: CanvasElement[] = [text("t1")], extra: Partial<Slide> = {}): Slide => ({ slide_id: "slide-free", position: 2, title: "Trang tự do", body_text: "", media: null, media_state: null, layout: "FREE", blocks: [canvasWith(elements)], notes: "", ...extra });
const head = (slides: Slide[]): PresentationRevision => ({ contract: "LessonPresentationRevisionV1", revision_no: 1, base_revision_no: null, state: "DRAFT", aspect_ratio: "16:9", source_state: "CURRENT", stale_reasons: [], plan_revision_no: 2, plan_content_hash: hash, content_hash: hash, slides, created_at: "2026-11-25T00:00:00Z", readied_at: null });
const deck = (slides: Slide[]): LessonPresentation => ({ contract: "LessonPresentationV1", presentation_id: "pres-1", occurrence_id: "occ-1", revision: 2, head_revision_no: 1, ready_revision_no: null, source_state: "CURRENT", stale_reasons: [], presentable: false, head: head(slides) });
const DRAFT_KEY = "s2l.slides-draft.occ-1";

const page = () => render(<MemoryRouter initialEntries={["/teacher/t02-presentation?occurrence=occ-1"]}><TeacherSlidesPage /></MemoryRouter>);
const hits = () => Array.from(document.querySelectorAll('[data-id^="hit:"]')).map((el) => el.getAttribute("data-id")!.slice(4));
const handler = (id: string, name: string) => registry.props[id]?.[name] as (event: unknown) => void;
const saveButton = () => screen.getAllByRole("button", { name: "Lưu bản nháp mới" })[0] as HTMLButtonElement;
const toolRail = () => screen.queryByRole("toolbar", { name: "Thêm vào slide" });
const chooseRailSlide = (name: RegExp) => fireEvent.click(within(screen.getByRole("complementary", { name: "Danh sách slide" })).getByRole("button", { name }));
const editorRoot = () => document.querySelector(".cvs") as HTMLElement;
/** "Slide n / m" of the current slide: the page's heading, or the full-screen editor's top bar (Phase 5). */
const position = () => document.querySelector(".esh-slide")?.textContent?.split(" · ")[0] ?? screen.getByRole("heading", { name: /^Slide \d+ \/ \d+$/ }).textContent;
/** The n-th slide in the page rail or, in full screen, in the filmstrip. */
const listedSlide = (index: number) => document.querySelectorAll<HTMLElement>(".tsl-rail-item, .fst-tile")[index];

beforeEach(() => {
  registry.props = {};
  clearEditorMemory();
  window.localStorage.removeItem(DRAFT_KEY);
  window.sketch2lifeConfig = { organizationId: "org-1" };
  window.sketch2lifeAuth = { getIdToken: vi.fn(async () => "token") } as never;
  vi.spyOn(teacherOccurrenceApi, "get").mockResolvedValue({ data: occurrence, etag: '"1"', notModified: false });
  vi.spyOn(teacherOccurrenceApi, "getPlan").mockResolvedValue({ data: plan, etag: '"2"', notModified: false });
  vi.spyOn(teacherPresentationApi, "guideSlideSubjects").mockResolvedValue([]);
  // Closing or unmounting the full-screen editor drops its history entry with history.back(); in jsdom that popstate
  // would land in the next test, so Back is a no-op here and the unmount's microtask runs before the stub is removed.
  vi.spyOn(window.history, "back").mockImplementation(() => {});
});
afterEach(async () => { cleanup(); await Promise.resolve(); vi.restoreAllMocks(); vi.useRealTimers(); window.localStorage.removeItem(DRAFT_KEY); window.sketch2lifeAuth = undefined; window.sketch2lifeConfig = undefined; });

describe("Teacher slides page with free-form canvas slides", () => {
  it("adds a free slide from a gallery template, enables save, and saves it as ADD_SLIDE with a CANVAS block", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([blockSlide]));
    const createRevision = vi.spyOn(teacherPresentationApi, "createRevision").mockResolvedValue(deck([blockSlide]));
    page();
    await screen.findByRole("heading", { name: "Chỉnh sửa bản nháp" });
    expect(saveButton().disabled).toBe(true);

    fireEvent.click(screen.getByRole("button", { name: "Thêm slide" }));
    const gallery = await screen.findByRole("dialog", { name: "Thêm slide" });
    fireEvent.click(within(gallery).getByRole("button", { name: "Chọn mẫu Mở đầu" }));

    expect(screen.queryByRole("dialog", { name: "Thêm slide" })).toBeNull();
    expect(await screen.findByRole("toolbar", { name: "Thêm vào slide" })).toBeTruthy();
    const added = hits().length;
    expect(added).toBeGreaterThan(0);
    expect(screen.queryByLabelText("Tiêu đề slide")).toBeNull();
    expect(saveButton().disabled).toBe(false);

    fireEvent.click(saveButton());
    await waitFor(() => expect(createRevision).toHaveBeenCalled());
    const ops = createRevision.mock.calls[0][2].operations;
    expect(ops).toHaveLength(1);
    const add = ops[0];
    expect(add.op).toBe("ADD_SLIDE");
    if (add.op !== "ADD_SLIDE") throw new Error("unexpected op");
    expect(add.after_slide_id).toBe("slide-1");
    expect(add.layout).toBe("FREE");
    expect(add.blocks?.[0].type).toBe("CANVAS");
    expect((add.blocks?.[0] as CanvasBlock).elements.length).toBe(added);
  });

  it("keeps today's block slide when the gallery's classic choice is picked, and Escape closes the gallery", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([blockSlide]));
    page();
    await screen.findByRole("heading", { name: "Chỉnh sửa bản nháp" });
    fireEvent.click(screen.getByRole("button", { name: "Thêm slide" }));
    await screen.findByRole("dialog", { name: "Thêm slide" });
    fireEvent.keyDown(document.activeElement ?? document.body, { key: "Escape" });
    expect(screen.queryByRole("dialog", { name: "Thêm slide" })).toBeNull();
    expect(screen.getByRole("heading", { name: "Slide 1 / 1" })).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Thêm slide" }));
    fireEvent.click(within(await screen.findByRole("dialog", { name: "Thêm slide" })).getByRole("button", { name: "Chọn mẫu Slide chữ cổ điển" }));
    expect(screen.getByRole("heading", { name: "Slide 2 / 2" })).toBeTruthy();
    expect(screen.getByLabelText("Tiêu đề slide")).toBeTruthy();
    expect(toolRail()).toBeNull();
  });

  it("adds a text element with the tool rail and Ctrl+Z on the canvas removes it; Ctrl+Shift+Z brings it back", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide()]));
    page();
    await screen.findByRole("toolbar", { name: "Thêm vào slide" });
    expect(hits()).toEqual(["t1"]);

    fireEvent.click(within(toolRail()!).getByRole("button", { name: "Chữ" }));
    expect(hits()).toHaveLength(2);
    expect(saveButton().disabled).toBe(false);

    fireEvent.keyDown(editorRoot(), { key: "z", ctrlKey: true });
    expect(hits()).toEqual(["t1"]);
    expect(saveButton().disabled).toBe(true);
    fireEvent.keyDown(editorRoot(), { key: "z", ctrlKey: true, shiftKey: true });
    expect(hits()).toHaveLength(2);
  });

  it("while a save is in flight the canvas elements cannot be dragged, resized or rotated", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide()]));
    let finish: (value: LessonPresentation) => void = () => {};
    vi.spyOn(teacherPresentationApi, "createRevision").mockImplementation(() => new Promise((resolve) => { finish = resolve; }));
    page();
    await screen.findByRole("toolbar", { name: "Thêm vào slide" });
    expect(registry.props["hit:t1"].draggable).toBe(true);
    fireEvent.click(within(toolRail()!).getByRole("button", { name: "Chữ" }));
    fireEvent.click(saveButton());
    await waitFor(() => expect(registry.props["hit:t1"].draggable).toBe(false));
    await act(async () => { finish(deck([freeSlide()])); });
  });

  it("saves an edit of a saved free slide as SET_SLIDE_CONTENT with the canvas", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide()]));
    const createRevision = vi.spyOn(teacherPresentationApi, "createRevision").mockResolvedValue(deck([freeSlide()]));
    page();
    await screen.findByRole("toolbar", { name: "Thêm vào slide" });
    fireEvent.click(within(toolRail()!).getByRole("button", { name: "Chữ" }));
    fireEvent.click(saveButton());
    await waitFor(() => expect(createRevision).toHaveBeenCalled());
    const [op] = createRevision.mock.calls[0][2].operations;
    expect(op.op).toBe("SET_SLIDE_CONTENT");
    if (op.op !== "SET_SLIDE_CONTENT") throw new Error("unexpected op");
    expect(op.layout).toBe("FREE");
    expect((op.blocks?.[0] as CanvasBlock).elements.map((el) => el.type)).toEqual(["TEXT", "TEXT"]);
  });

  it("renames a free slide through its title field (the rail shows it)", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide()]));
    page();
    const title = await screen.findByLabelText("Tên slide");
    fireEvent.change(title, { target: { value: "Bức tranh mùa thu" } });
    expect(screen.getByRole("button", { name: "Slide 1: Bức tranh mùa thu" })).toBeTruthy();
  });

  it("shows the right editor for a block slide and a free slide in one deck, through reorder, undo and delete", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([blockSlide, freeSlide()]));
    page();
    await screen.findByRole("heading", { name: "Chỉnh sửa bản nháp" });
    expect(screen.getByLabelText("Tiêu đề slide")).toBeTruthy();
    expect(toolRail()).toBeNull();

    chooseRailSlide(/Slide 2: Trang tự do/);
    expect(await screen.findByRole("toolbar", { name: "Thêm vào slide" })).toBeTruthy();
    expect(screen.queryByLabelText("Tiêu đề slide")).toBeNull();

    // Move the free slide up with Alt+ArrowUp, then undo the move.
    fireEvent.keyDown(screen.getByRole("button", { name: /Slide 2: Trang tự do/ }), { key: "ArrowUp", altKey: true });
    expect(screen.getByRole("button", { name: /Slide 1: Trang tự do/ })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Hoàn tác/ }));
    expect(screen.getByRole("button", { name: /Slide 2: Trang tự do/ })).toBeTruthy();

    // Delete the block slide; the free slide stays and its editor is shown.
    fireEvent.click(screen.getByRole("button", { name: "Thao tác slide 1" }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Xóa — slide 1" }));
    expect(await screen.findByRole("toolbar", { name: "Thêm vào slide" })).toBeTruthy();
    expect(position()).toBe("Slide 1 / 1");
    fireEvent.click(screen.getByRole("button", { name: /Hoàn tác/ }));
    expect(position()).toMatch(/^Slide \d \/ 2$/);
  });

  it("renders the ready revision and the presenter read-only for a free slide: stage, no tool rail", async () => {
    const ready: LessonPresentation = { ...deck([freeSlide()]), ready_revision_no: 1, presentable: true, head: { ...head([freeSlide()]), state: "READY" } };
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(ready);
    page();
    const preview = await screen.findByRole("region", { name: "Xem trước slide" });
    await waitFor(() => expect(preview.querySelector('[data-konva="Stage"]')).not.toBeNull());
    expect(toolRail()).toBeNull();
    expect(hits()).toEqual([]);

    fireEvent.click(screen.getByRole("button", { name: "Trình chiếu" }));
    const presenter = await screen.findByRole("dialog", { name: "Trình chiếu · Bản sẵn sàng" });
    await waitFor(() => expect(presenter.querySelector('[data-konva="Stage"]')).not.toBeNull());
    expect(toolRail()).toBeNull();
    expect(hits()).toEqual([]);
  });

  it("plays a video element in the read-only preview and keeps it inert in the editor", async () => {
    const video: CanvasElement = { id: "v1", type: "VIDEO", x: 0, y: 0, w: 640, h: 360, rotation: 0, url: "https://youtu.be/dQw4w9WgXcQ" };
    const ready: LessonPresentation = { ...deck([freeSlide([video])]), ready_revision_no: 1, presentable: true, head: { ...head([freeSlide([video])]), state: "READY" } };
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(ready);
    page();
    const frame = await screen.findByTitle("Video bài học");
    expect(frame.getAttribute("src")).toBe("https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ");
    expect((frame as HTMLIFrameElement).style.pointerEvents).toBe("auto");

    fireEvent.click(screen.getByRole("button", { name: "Sửa trên bản nháp" }));
    await screen.findByRole("toolbar", { name: "Thêm vào slide" });
    expect((screen.getByTitle("Video bài học") as HTMLIFrameElement).style.pointerEvents).toBe("none");
  });

  it("a text that outgrows its box makes the element taller, in the same undo step as the typing", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide()]));
    page();
    await screen.findByRole("toolbar", { name: "Thêm vào slide" });
    expect(registry.props["hit:t1"].height).toBe(80);
    act(() => handler("hit:t1", "onDblClick")({}));
    const area = await screen.findByLabelText("Nội dung chữ");
    const tall = vi.spyOn(HTMLTextAreaElement.prototype, "scrollHeight", "get").mockReturnValue(5000);
    fireEvent.change(area, { target: { value: "a".repeat(600) } });
    tall.mockRestore();
    const grown = registry.props["hit:t1"].height as number;
    expect(grown).toBeGreaterThan(80);
    expect(grown).toBeLessThanOrEqual(2560);

    fireEvent.pointerDown(editorRoot());
    fireEvent.click(screen.getByRole("button", { name: /Hoàn tác/ }));
    expect(registry.props["hit:t1"].height).toBe(80);
    expect(document.querySelector('[data-konva="Text"][data-text="Chào cả lớp"]')).not.toBeNull();
  });

  it("edits text in the overlay with one undo step, ends editing on a stage pointer-down, and accepts a 600-character word", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide()]));
    page();
    await screen.findByRole("toolbar", { name: "Thêm vào slide" });
    act(() => handler("hit:t1", "onDblClick")({}));
    const area = await screen.findByLabelText("Nội dung chữ");
    fireEvent.change(area, { target: { value: "C" } });
    fireEvent.change(area, { target: { value: "Ch" } });
    const word = "a".repeat(600);
    fireEvent.change(area, { target: { value: word } });
    // Ctrl+Z inside the textarea is left to the browser: the page history does not jump.
    fireEvent.keyDown(area, { key: "z", ctrlKey: true });
    expect((screen.getByLabelText("Nội dung chữ") as HTMLTextAreaElement).value).toBe(word);

    fireEvent.pointerDown(editorRoot());
    expect(screen.queryByLabelText("Nội dung chữ")).toBeNull();
    expect(document.querySelector(`[data-konva="Text"][data-text="${word}"]`)).not.toBeNull();

    fireEvent.click(screen.getByRole("button", { name: /Hoàn tác/ }));
    expect(document.querySelector('[data-konva="Text"][data-text="Chào cả lớp"]')).not.toBeNull();
  });

  it("accepts empty and space-only text without crashing", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide([text("t1", { text: "" }), text("t2", { text: "   " })])]));
    const createRevision = vi.spyOn(teacherPresentationApi, "createRevision").mockResolvedValue(deck([freeSlide()]));
    page();
    await screen.findByRole("toolbar", { name: "Thêm vào slide" });
    act(() => handler("hit:t1", "onDblClick")({}));
    fireEvent.change(await screen.findByLabelText("Nội dung chữ"), { target: { value: " " } });
    fireEvent.keyDown(screen.getByLabelText("Nội dung chữ"), { key: "Escape" });
    expect(screen.queryByLabelText("Nội dung chữ")).toBeNull();
    expect(hits()).toEqual(["t1", "t2"]);
    fireEvent.click(saveButton());
    await waitFor(() => expect(createRevision).toHaveBeenCalled());
  });

  it("refuses the 61st element with a visible message and loses nothing", async () => {
    const sixty = Array.from({ length: 60 }, (_, index) => text(`e${index}`, { x: index * 4 }));
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide(sixty)]));
    page();
    await screen.findByRole("toolbar", { name: "Thêm vào slide" });
    expect((within(toolRail()!).getByRole("button", { name: "Chữ" }) as HTMLButtonElement).disabled).toBe(true);
    expect(screen.getByRole("status", { name: "Thông báo trang tự do" }).textContent).toMatch(/đủ 60 phần tử/);

    act(() => handler("hit:e3", "onClick")({}));
    fireEvent.click(await screen.findByRole("button", { name: "Nhân đôi" }));
    expect(hits()).toHaveLength(60);
    expect(screen.getByRole("status", { name: "Thông báo trang tự do" }).textContent).toMatch(/60 phần tử/);
  });

  it("restores an unsaved free slide from the local draft across block and free slides", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([blockSlide]));
    const draftSlides = [{ ...blockSlide, title: "Mèo con" }, freeSlide([text("t1"), text("t2", { text: "Thêm" })], { slide_id: "local-abc" })];
    window.localStorage.setItem(DRAFT_KEY, JSON.stringify({ baseRevision: 2, headRevisionNo: 1, savedAt: Date.now(), slides: draftSlides }));
    page();
    expect(await screen.findByText(/Có chỉnh sửa chưa lưu/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Khôi phục" }));
    expect((screen.getByLabelText("Tiêu đề slide") as HTMLTextAreaElement).value).toBe("Mèo con");
    chooseRailSlide(/Slide 2: Trang tự do/);
    await screen.findByRole("toolbar", { name: "Thêm vào slide" });
    expect(hits()).toEqual(["t1", "t2"]);
  });

  it("keeps a free slide made in this tab in the local draft", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([blockSlide]));
    vi.useFakeTimers({ shouldAdvanceTime: true });
    page();
    await screen.findByRole("heading", { name: "Chỉnh sửa bản nháp" });
    fireEvent.click(screen.getByRole("button", { name: "Thêm slide" }));
    fireEvent.click(within(await screen.findByRole("dialog", { name: "Thêm slide" })).getByRole("button", { name: "Chọn mẫu Trống" }));
    await act(async () => { vi.advanceTimersByTime(2000); });
    const saved = JSON.parse(window.localStorage.getItem(DRAFT_KEY) ?? "{}") as { slides?: Slide[] };
    expect(saved.slides?.[1]?.layout).toBe("FREE");
    expect(saved.slides?.[1]?.blocks?.[0]?.type).toBe("CANVAS");
  });

  it("discards a local draft whose free slide is broken, with a message, instead of crashing", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([blockSlide]));
    const broken = { ...freeSlide(), slide_id: "local-x", blocks: [{ type: "CANVAS", background: "#FFFFFF", elements: [{ id: "bad", type: "TEXT", x: 0 }] }] };
    window.localStorage.setItem(DRAFT_KEY, JSON.stringify({ baseRevision: 2, headRevisionNo: 1, savedAt: Date.now(), slides: [blockSlide, broken] }));
    page();
    expect(await screen.findByText(/bị lỗi nên đã được bỏ/)).toBeTruthy();
    expect(screen.queryByText(/Có chỉnh sửa chưa lưu/)).toBeNull();
    expect(window.localStorage.getItem(DRAFT_KEY)).toBeNull();
  });

  it("blocks saving with a message when the deck would pass the 1 MiB limit", async () => {
    const heavy = (index: number) => freeSlide(Array.from({ length: 50 }, (_, at) => text(`s${index}e${at}`, { text: "x".repeat(600) })), { slide_id: `slide-${index}`, position: index + 1, title: `Trang ${index + 1}` });
    const slides = Array.from({ length: 36 }, (_, index) => heavy(index));
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck(slides));
    page();
    await screen.findByRole("toolbar", { name: "Thêm vào slide" });
    fireEvent.click(within(toolRail()!).getByRole("button", { name: "Chữ" }));
    expect(await screen.findByText(/vượt quá giới hạn 1 MiB/)).toBeTruthy();
    expect(saveButton().disabled).toBe(true);
  });
  it.each([
    ["the domain cap", new BackendApiError("x", "INVALID_REQUEST", 400, undefined, [{ field: "operations", code: "OUT_OF_RANGE" }])],
    ["the request-body cap", new BackendApiError("x", "MEDIA_TOO_LARGE", 413)],
  ])("shows the deck-too-large message when the server refuses a save for size (%s)", async (_name, refusal) => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide()]));
    vi.spyOn(teacherPresentationApi, "createRevision").mockRejectedValue(refusal);
    page();
    await screen.findByRole("toolbar", { name: "Thêm vào slide" });
    fireEvent.click(within(toolRail()!).getByRole("button", { name: "Chữ" }));
    fireEvent.click(saveButton());
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toMatch(/vượt quá giới hạn 1 MiB/);
    expect(alert.textContent).not.toMatch(/Ảnh/);
  });

  it("undoes interleaved canvas and block-slide edits in order", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([blockSlide, freeSlide()]));
    page();
    await screen.findByRole("heading", { name: "Chỉnh sửa bản nháp" });
    fireEvent.change(screen.getByLabelText("Tiêu đề slide"), { target: { value: "Mèo mướp" } });
    chooseRailSlide(/Slide 2: Trang tự do/);
    await screen.findByRole("toolbar", { name: "Thêm vào slide" });
    fireEvent.click(within(toolRail()!).getByRole("button", { name: "Chữ" }));
    expect(hits()).toHaveLength(2);

    const undo = screen.getByRole("button", { name: /Hoàn tác/ });
    fireEvent.click(undo);
    expect(hits()).toEqual(["t1"]);
    fireEvent.click(listedSlide(0));
    expect((screen.getByLabelText("Tiêu đề slide") as HTMLTextAreaElement).value).toBe("Mèo mướp");
    fireEvent.click(undo);
    expect((screen.getByLabelText("Tiêu đề slide") as HTMLTextAreaElement).value).toBe("Con mèo");
    fireEvent.click(screen.getByRole("button", { name: /Làm lại/ }));
    fireEvent.click(screen.getByRole("button", { name: /Làm lại/ }));
    chooseRailSlide(/Slide 2: Trang tự do/);
    await screen.findByRole("toolbar", { name: "Thêm vào slide" });
    expect(hits()).toHaveLength(2);
  });

  it("leaves Ctrl+Z in the slide-name field to the browser, and Ctrl+Z on the canvas undoes the rename", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide()]));
    page();
    const name = await screen.findByLabelText("Tên slide");
    fireEvent.change(name, { target: { value: "Mùa thu" } });
    const event = new KeyboardEvent("keydown", { key: "z", ctrlKey: true, bubbles: true, cancelable: true });
    name.dispatchEvent(event);
    expect(event.defaultPrevented).toBe(false);
    expect((screen.getByLabelText("Tên slide") as HTMLInputElement).value).toBe("Mùa thu");

    fireEvent.keyDown(editorRoot(), { key: "z", ctrlKey: true });
    expect((screen.getByLabelText("Tên slide") as HTMLInputElement).value).toBe("Trang tự do");
  });
});

describe("Teacher slides page: free editing with many elements (Task 20)", () => {
  const click = (id: string, shiftKey = false) => act(() => handler(`hit:${id}`, "onClick")({ evt: { shiftKey } }));
  const elementsOf = () => Array.from(editorRoot().querySelectorAll('[data-konva="Group"]')).map((el) => el.getAttribute("data-id"));
  const groupProps = (id: string) => registry.props[id] as { x: number; y: number; width: number; height: number };

  it("copies on one free slide and pastes on another: same size, moved 16; a block slide refuses the paste with a notice", async () => {
    const second = freeSlide([text("u1", { x: 600, y: 400 })], { slide_id: "slide-free-2", position: 3, title: "Trang hai" });
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide([text("t1", { w: 300, h: 90 })]), blockSlide, second].map((s, i) => ({ ...s, position: i + 1 }))));
    page();
    await screen.findByRole("toolbar", { name: "Thêm vào slide" });
    click("t1");
    fireEvent.keyDown(editorRoot(), { key: "c", ctrlKey: true });

    chooseRailSlide(/Slide 3: Trang hai/);
    await waitFor(() => expect(hits()).toEqual(["u1"]));
    fireEvent.keyDown(editorRoot(), { key: "v", ctrlKey: true });
    expect(hits()).toHaveLength(2);
    const pasted = hits()[1];
    expect(groupProps(pasted)).toMatchObject({ width: 300, height: 90, x: 116 + 150, y: 116 + 45 });

    fireEvent.click(listedSlide(1));
    const blockEditor = await waitFor(() => document.querySelector(".sce") as HTMLElement);
    fireEvent.keyDown(blockEditor, { key: "v", ctrlKey: true });
    const refusal = await screen.findByText("Hãy chọn một slide tự do để dán.");
    // A refusal is a warning (status role, butter tone; in full screen the warning banner), never the green success notice.
    const alert = refusal.closest('[role="status"]') as HTMLElement;
    expect(alert.className).toMatch(/bg-butter-soft|esh-msg--warning/);
    expect(alert.className).not.toMatch(/bg-mint-soft|esh-msg--success/);
    expect(document.querySelector(".cvs")).toBeNull();
    expect(screen.getByLabelText("Tiêu đề slide")).toBeTruthy();
  });

  it("Delete of three selected elements is one undo; a burst of arrow nudges is one undo", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide([text("t1"), text("t2", { x: 300 }), text("t3", { x: 600 })])]));
    page();
    await screen.findByRole("toolbar", { name: "Thêm vào slide" });
    click("t1"); click("t2", true); click("t3", true);
    expect(screen.getByRole("toolbar", { name: "Chỉnh 3 phần tử đang chọn" })).toBeTruthy();

    fireEvent.keyDown(editorRoot(), { key: "ArrowRight" });
    fireEvent.keyDown(editorRoot(), { key: "ArrowRight" });
    fireEvent.keyDown(editorRoot(), { key: "ArrowRight", shiftKey: true });
    expect(groupProps("t1").x).toBe(100 + 12 + 200);
    fireEvent.keyDown(editorRoot(), { key: "Delete" });
    expect(elementsOf()).toEqual([]);

    fireEvent.click(screen.getByRole("button", { name: /Hoàn tác/ }));
    expect(elementsOf()).toEqual(["t1", "t2", "t3"]);
    expect(groupProps("t3").x).toBe(600 + 12 + 200);
    fireEvent.click(screen.getByRole("button", { name: /Hoàn tác/ }));
    expect(groupProps("t1").x).toBe(300);
    expect(groupProps("t3").x).toBe(800);
  });

  it("locks an element for this session only: padlock with its tooltip, no drag, still deletable", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide([text("t1"), text("t2", { x: 600 })])]));
    page();
    await screen.findByRole("toolbar", { name: "Thêm vào slide" });
    click("t1");
    fireEvent.click(screen.getByRole("button", { name: "Khóa" }));
    expect(document.querySelector('[data-lock-badge="t1"]')?.getAttribute("title")).toBe("Khóa trong lần chỉnh sửa này");
    expect(registry.props["hit:t1"].draggable).toBe(false);
    expect(saveButton().disabled).toBe(true); // a lock is not a slide edit
    fireEvent.keyDown(editorRoot(), { key: "Delete" });
    expect(hits()).toEqual(["t2"]);
  });

  it("aligns two selected elements from the bar in one undo step, and lists the shortcuts", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide([text("t1"), text("t2", { x: 600, y: 300 })])]));
    page();
    await screen.findByRole("toolbar", { name: "Thêm vào slide" });
    click("t1"); click("t2", true);
    fireEvent.click(screen.getByRole("button", { name: "Căn mép trên" }));
    expect(groupProps("t2").y).toBe(100 + 40);
    fireEvent.click(screen.getByRole("button", { name: /Hoàn tác/ }));
    expect(groupProps("t2").y).toBe(300 + 40);
    fireEvent.click(screen.getByRole("button", { name: "Phím tắt" }));
    const list = screen.getByRole("dialog", { name: "Phím tắt" });
    const rows = within(list).getAllByRole("row");
    expect(rows.length).toBeGreaterThan(5);
    expect(rows.length).toBeLessThanOrEqual(10);
    expect(document.activeElement).toBe(list);
    fireEvent.keyDown(list, { key: "Escape" });
    expect(screen.queryByRole("dialog", { name: "Phím tắt" })).toBeNull();
    expect(document.activeElement).toBe(screen.getByRole("button", { name: "Phím tắt" }));
    // Escape on the toggle closes it too; so does a pointerdown anywhere outside.
    fireEvent.click(screen.getByRole("button", { name: "Phím tắt" }));
    fireEvent.keyDown(screen.getByRole("button", { name: "Phím tắt" }), { key: "Escape" });
    expect(screen.queryByRole("dialog", { name: "Phím tắt" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Phím tắt" }));
    fireEvent.pointerDown(document.body);
    expect(screen.queryByRole("dialog", { name: "Phím tắt" })).toBeNull();
  });
  it("Áp dụng màu này cho mọi slide sets every free slide's background in one undo step; block slides stay (Task 21)", async () => {
    const second = freeSlide([text("u1")], { slide_id: "slide-free-2", position: 3, title: "Trang hai" });
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([blockSlide, freeSlide(), second]));
    const createRevision = vi.spyOn(teacherPresentationApi, "createRevision").mockResolvedValue(deck([blockSlide, freeSlide(), second]));
    page();
    await screen.findByRole("heading", { name: "Chỉnh sửa bản nháp" });
    chooseRailSlide(/Slide 2: Trang tự do/);
    await screen.findByRole("toolbar", { name: "Thêm vào slide" });

    // A pick changes only the current slide (one step).
    fireEvent.click(screen.getByRole("button", { name: "Màu nền slide" }));
    fireEvent.click(screen.getByLabelText("Màu nền slide tím"));
    fireEvent.keyDown(document.body, { key: "Escape" });
    // The explicit button copies it to the other free slide: ONE more step.
    fireEvent.click(screen.getByRole("button", { name: "Áp dụng màu này cho mọi slide" }));
    expect(screen.getByRole("status", { name: "Thông báo trang tự do" }).textContent).toBe("Đã áp dụng cho 1 slide. Hoàn tác để quay lại.");
    fireEvent.click(screen.getByRole("button", { name: /Hoàn tác/ }));
    fireEvent.click(saveButton());
    await waitFor(() => expect(createRevision).toHaveBeenCalledTimes(1));
    const ops = createRevision.mock.calls[0][2].operations;
    expect(ops.map((op: { slide_id?: string }) => op.slide_id)).toEqual(["slide-free"]);
  });

  it("one Hoàn tác takes back a whole apply-to-all; Làm lại brings it back for every free slide (Task 21)", async () => {
    const second = freeSlide([text("u1")], { slide_id: "slide-free-2", position: 3, title: "Trang hai" });
    const third = freeSlide([text("v1")], { slide_id: "slide-free-3", position: 4, title: "Trang ba" });
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([blockSlide, freeSlide(), second, third]));
    const createRevision = vi.spyOn(teacherPresentationApi, "createRevision").mockResolvedValue(deck([blockSlide, freeSlide(), second, third]));
    page();
    await screen.findByRole("heading", { name: "Chỉnh sửa bản nháp" });
    chooseRailSlide(/Slide 2: Trang tự do/);
    await screen.findByRole("toolbar", { name: "Thêm vào slide" });
    fireEvent.click(screen.getByRole("button", { name: "Màu nền slide" }));
    fireEvent.click(screen.getByLabelText("Màu nền slide vàng"));
    fireEvent.keyDown(document.body, { key: "Escape" });
    fireEvent.click(screen.getByRole("button", { name: "Áp dụng màu này cho mọi slide" }));
    expect(screen.getByRole("status", { name: "Thông báo trang tự do" }).textContent).toBe("Đã áp dụng cho 2 slide. Hoàn tác để quay lại.");
    fireEvent.click(screen.getByRole("button", { name: /Hoàn tác/ })); // the apply-to-all
    fireEvent.click(screen.getByRole("button", { name: /Hoàn tác/ })); // the pick
    expect(saveButton().disabled).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: /Làm lại/ }));
    fireEvent.click(screen.getByRole("button", { name: /Làm lại/ }));
    fireEvent.click(saveButton());
    await waitFor(() => expect(createRevision).toHaveBeenCalled());
    const ops = createRevision.mock.calls[0][2].operations;
    expect(ops).toHaveLength(3);
    for (const op of ops) {
      if (op.op !== "SET_SLIDE_CONTENT") throw new Error(`unexpected ${op.op}`);
      expect((op.blocks?.[0] as CanvasBlock).background).toBe("#FACC15");
    }
    expect(ops.map((op: { slide_id?: string }) => op.slide_id).sort()).toEqual(["slide-free", "slide-free-2", "slide-free-3"]);
  });

  it("the editor rail's Bài có sẵn opens the lesson-deck dialog (Task 21)", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide()]));
    page();
    await screen.findByRole("toolbar", { name: "Thêm vào slide" });
    fireEvent.click(within(toolRail()!).getByRole("button", { name: "Bài có sẵn" }));
    expect(await screen.findByRole("dialog", { name: "Bài học có sẵn" })).toBeTruthy();
  });
});

describe("Teacher slides page: full-screen editor with the bottom filmstrip (Phase 5 Task 24)", () => {
  const shell = () => screen.getByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
  const queryShell = () => screen.queryByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
  const strip = () => within(shell()).getByRole("complementary", { name: "Danh sách slide" });
  const tile = (name: RegExp) => within(strip()).getByRole("button", { name });
  /** The FREE slide editor is lazy-loaded. */
  const editorReady = () => screen.findByRole("toolbar", { name: "Thêm vào slide" }, { timeout: 5000 });
  const second = () => freeSlide([text("u1")], { slide_id: "slide-free-2", position: 3, title: "Trang hai" });

  it("page: opening a FREE slide shows the shell with the filmstrip at the bottom, Save still works and one undo reverts the last edit", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([blockSlide, freeSlide()]));
    const createRevision = vi.spyOn(teacherPresentationApi, "createRevision").mockResolvedValue(deck([blockSlide, freeSlide()]));
    page();
    await screen.findByRole("heading", { name: "Chỉnh sửa bản nháp" });
    expect(queryShell()).toBeNull();
    chooseRailSlide(/Slide 2: Trang tự do/);

    const root = await screen.findByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
    expect(root.parentElement).toBe(document.body);
    expect(document.body.style.overflow).toBe("hidden");
    expect(root.querySelector(".esh-strip")?.contains(strip())).toBe(true);
    expect(within(strip()).getAllByRole("button", { name: /^Slide \d+:/ }).map((el) => el.getAttribute("aria-label"))).toEqual(["Slide 1: Con mèo", "Slide 2: Trang tự do"]);
    expect(tile(/Slide 2/).getAttribute("aria-current")).toBe("true");
    expect(within(root).getByText("Buổi vẽ")).toBeTruthy();
    // The editor lives in the shell only: one tool rail, one stage.
    // The slide editor is lazy-loaded: wait for it.
    expect(await within(root).findByRole("toolbar", { name: "Thêm vào slide" }, { timeout: 5000 })).toBeTruthy();
    expect(document.querySelectorAll(".cvs")).toHaveLength(1);

    fireEvent.click(within(toolRail()!).getByRole("button", { name: "Chữ" }));
    fireEvent.click(within(toolRail()!).getByRole("button", { name: "Chữ" }));
    expect(hits()).toHaveLength(3);
    expect(within(root).getByText("Chưa lưu")).toBeTruthy();
    fireEvent.click(within(root).getByRole("button", { name: /Hoàn tác/ }));
    expect(hits()).toHaveLength(2);

    fireEvent.click(within(root).getByRole("button", { name: "Lưu bản nháp mới" }));
    await waitFor(() => expect(createRevision).toHaveBeenCalledTimes(1));
    const [op] = createRevision.mock.calls[0][2].operations;
    if (op.op !== "SET_SLIDE_CONTENT") throw new Error(`unexpected ${op.op}`);
    expect((op.blocks?.[0] as CanvasBlock).elements).toHaveLength(2);
    // Still full screen after the save, on the same slide.
    await waitFor(() => expect(tile(/Slide 2/).getAttribute("aria-current")).toBe("true"));
  });

  it("a FREE first slide opens full screen; a block slide picked in the filmstrip shows the block editor there", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide(), { ...blockSlide, position: 2 }]));
    page();
    await screen.findByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
    fireEvent.click(tile(/Slide 2: Con mèo/));
    expect(queryShell()).not.toBeNull();
    expect(within(shell()).getByLabelText("Tiêu đề slide")).toBeTruthy();
    expect(document.querySelector(".cvs")).toBeNull();
    fireEvent.change(within(shell()).getByLabelText("Tiêu đề slide"), { target: { value: "Mèo mướp" } });
    fireEvent.click(within(shell()).getByRole("button", { name: /Hoàn tác/ }));
    expect((within(shell()).getByLabelText("Tiêu đề slide") as HTMLTextAreaElement).value).toBe("Con mèo");
  });

  it("closing returns to the page (asking first when there are unsaved edits) and the button reopens it", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide()]));
    page();
    await screen.findByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
    await editorReady();
    fireEvent.click(within(toolRail()!).getByRole("button", { name: "Chữ" }));
    fireEvent.click(within(shell()).getByRole("button", { name: "Đóng toàn màn hình" }));
    const ask = screen.getByRole("alertdialog", { name: "Đóng trình soạn toàn màn hình?" });
    fireEvent.click(within(ask).getByRole("button", { name: "Đóng, chưa lưu" }));
    expect(queryShell()).toBeNull();
    expect(document.body.style.overflow).not.toBe("hidden");
    // Nothing lost: the page still has the edit and can save it; the in-page editor shows the slide.
    expect(hits()).toHaveLength(2);
    expect(saveButton().disabled).toBe(false);
    expect(screen.getByRole("complementary", { name: "Danh sách slide" }).classList.contains("tsl-rail")).toBe(true);

    fireEvent.click(screen.getByRole("button", { name: "Chỉnh sửa toàn màn hình" }));
    expect(await screen.findByRole("dialog", { name: "Trình soạn slide toàn màn hình" })).toBeTruthy();
    expect(hits()).toHaveLength(2);
  });

  it("deleting the selected slide from the filmstrip selects its neighbour; duplicate selects the copy", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide(), blockSlide, second()].map((s, i) => ({ ...s, position: i + 1 }))));
    page();
    await screen.findByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
    fireEvent.click(tile(/Slide 2: Con mèo/));
    fireEvent.contextMenu(tile(/Slide 2: Con mèo/));
    fireEvent.click(screen.getByRole("menuitem", { name: "Xóa — slide 2" }));
    expect(within(strip()).getAllByRole("button", { name: /^Slide \d+:/ })).toHaveLength(2);
    expect(tile(/Slide 2: Trang hai/).getAttribute("aria-current")).toBe("true");

    fireEvent.click(within(strip()).getByRole("button", { name: "Thao tác slide 1" }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Nhân đôi — slide 1" }));
    expect(within(strip()).getAllByRole("button", { name: /^Slide \d+:/ })).toHaveLength(3);
    expect(tile(/Slide 2: Trang tự do/).getAttribute("aria-current")).toBe("true");
  });

  it("the filmstrip + puts the new slide right after the selected one", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide(), second()].map((s, i) => ({ ...s, position: i + 1 }))));
    page();
    await screen.findByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
    fireEvent.click(within(strip()).getByRole("button", { name: "Thêm slide" }));
    fireEvent.click(within(await screen.findByRole("dialog", { name: "Thêm slide" })).getByRole("button", { name: "Chọn mẫu Trống" }));
    const names = within(strip()).getAllByRole("button", { name: /^Slide \d+:/ }).map((el) => el.getAttribute("aria-label"));
    expect(names).toEqual(["Slide 1: Trang tự do", "Slide 2: Trang tự do", "Slide 3: Trang hai"]);
    expect(within(strip()).getAllByRole("button", { name: /^Slide \d+:/ })[1].getAttribute("aria-current")).toBe("true");
  });

  it("each page tool in the top bar leaves full screen and opens that tab on the page", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide(), { ...blockSlide, position: 2 }]));
    page();
    const tools: [string, string][] = [["Ghi chú và thứ tự slide", "content"], ["Hình ảnh của slide", "media"], ["Dựng từ hướng dẫn vẽ", "guide"], ["SVG minh họa AI", "svg"]];
    for (const [label, id] of tools) {
      await screen.findByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
      fireEvent.click(within(shell()).getByRole("button", { name: "Ghi chú, ảnh, hướng dẫn vẽ…" }));
      fireEvent.click(screen.getByRole("menuitem", { name: label }));
      expect(queryShell()).toBeNull();
      const tab = document.getElementById(`tsl-tab-${id}`)!;
      expect(tab.getAttribute("aria-selected")).toBe("true");
      expect(document.activeElement).toBe(tab);
      fireEvent.click(screen.getByRole("button", { name: "Chỉnh sửa toàn màn hình" }));
    }
    // Also on a block slide, and with unsaved edits it asks first.
    await screen.findByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
    fireEvent.click(tile(/Slide 2: Con mèo/));
    fireEvent.change(within(shell()).getByLabelText("Tiêu đề slide"), { target: { value: "Mèo mướp" } });
    fireEvent.click(within(shell()).getByRole("button", { name: "Ghi chú, ảnh, hướng dẫn vẽ…" }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Hình ảnh của slide" }));
    fireEvent.click(within(screen.getByRole("alertdialog")).getByRole("button", { name: "Đóng, chưa lưu" }));
    expect(queryShell()).toBeNull();
    expect(document.getElementById("tsl-tab-media")!.getAttribute("aria-selected")).toBe("true");
  });

  it("the block slide's Thêm hình minh họa leaves full screen to the media tab and drops the editor's history entry", async () => {
    const back = vi.mocked(window.history.back);
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide(), { ...blockSlide, position: 2 }]));
    page();
    await screen.findByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
    expect((window.history.state as Record<string, unknown>).s2lSlideEditor).toBe(true);
    fireEvent.click(tile(/Slide 2: Con mèo/));
    fireEvent.click(within(shell()).getByRole("button", { name: /hình minh họa/ }));
    expect(queryShell()).toBeNull();
    expect(document.getElementById("tsl-tab-media")!.getAttribute("aria-selected")).toBe("true");
    await waitFor(() => expect(back).toHaveBeenCalledTimes(1));
  });

  it("in full screen a success notice goes away after a few seconds, and every notice has a dismiss ✕", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide()]));
    vi.spyOn(teacherPresentationApi, "createRevision").mockResolvedValue(deck([freeSlide()]));
    page();
    await screen.findByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
    await editorReady();
    fireEvent.click(within(toolRail()!).getByRole("button", { name: "Chữ" }));
    fireEvent.click(within(shell()).getByRole("button", { name: "Lưu bản nháp mới" }));
    const notice = await within(shell()).findByText("Đã tạo bản nháp mới.");
    expect(notice.closest(".esh-msg")?.querySelector("button[aria-label='Đóng thông báo']")).toBeTruthy();
    await act(async () => { await Promise.resolve(); });
    act(() => { vi.advanceTimersByTime(3000); });
    expect(within(shell()).getByText("Đã tạo bản nháp mới.")).toBeTruthy();
    act(() => { vi.advanceTimersByTime(1100); });
    expect(within(shell()).queryByText("Đã tạo bản nháp mới.")).toBeNull();

    // Dismissed by hand before the timer.
    fireEvent.click(within(toolRail()!).getByRole("button", { name: "Chữ" }));
    fireEvent.click(within(shell()).getByRole("button", { name: "Lưu bản nháp mới" }));
    await within(shell()).findByText("Đã tạo bản nháp mới.");
    const dismiss = within(shell().querySelector(".esh-msgs") as HTMLElement).getByRole("button", { name: "Đóng thông báo" });
    fireEvent.click(dismiss);
    expect(within(shell()).queryByText("Đã tạo bản nháp mới.")).toBeNull();
  });

  it("Escape deselects first, then asks before leaving with unsaved edits", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide()]));
    page();
    await screen.findByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
    await editorReady();
    fireEvent.click(within(toolRail()!).getByRole("button", { name: "Chữ" }));
    expect(screen.getByRole("toolbar", { name: "Chỉnh phần tử đang chọn" })).toBeTruthy();
    fireEvent.keyDown(editorRoot(), { key: "Escape" });
    expect(screen.queryByRole("alertdialog")).toBeNull();
    fireEvent.keyDown(editorRoot(), { key: "Escape" });
    expect(screen.getByRole("alertdialog", { name: "Đóng trình soạn toàn màn hình?" })).toBeTruthy();
  });
});
