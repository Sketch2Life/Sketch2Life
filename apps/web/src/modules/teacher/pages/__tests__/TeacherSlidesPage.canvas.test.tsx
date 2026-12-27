import { afterEach, beforeEach, describe, expect, it, vi, beforeAll } from "vitest";
import type { ReactNode } from "react";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";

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
vi.mock("../../canvas/ImagePicker", async (importOriginal) => ({
  ...await importOriginal<typeof import("../../canvas/ImagePicker")>(),
  readAspect: vi.fn(async () => 1),
}));
vi.mock("../../canvas/useCanvasImage", async (importOriginal) => ({
  ...await importOriginal<typeof import("../../canvas/useCanvasImage")>(),
  useCanvasImage: () => null,
}));

import { BackendApiError } from "../../../../shared/api/backendApi";
import { teacherOccurrenceApi, type Occurrence, type PlanRevision } from "../../../../shared/api/teacherOccurrenceApi";
import { teacherPresentationApi, type LessonPresentation, type PresentationRevision } from "../../../../shared/api/teacherPresentationApi";
import type { CanvasBlock, CanvasElement, CanvasText } from "../../canvas/canvasTypes";
import { clearEditorMemory } from "../../canvas/canvasEditorMemory";
import { SLIDE_CLIPBOARD_KEY } from "../../canvas/slideClipboard";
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

const page = (occurrenceId = "occ-1") => render(
  <MemoryRouter initialEntries={[`/teacher/t02-presentation?occurrence=${occurrenceId}`]}>
    <Routes>
      <Route path="/teacher/t02-presentation" element={<TeacherSlidesPage />} />
      <Route path="/teacher/t04-session-sketch-deck" element={<h1>Danh sách buổi dạy</h1>} />
    </Routes>
  </MemoryRouter>,
);
const hits = () => Array.from(document.querySelectorAll('[data-id^="hit:"]')).map((el) => el.getAttribute("data-id")!.slice(4));
const handler = (id: string, name: string) => registry.props[id]?.[name] as (event: unknown) => void;
const saveButton = () => screen.getAllByRole("button", { name: "Lưu (Ctrl+S)" })[0] as HTMLButtonElement;
const addText = () => {
  fireEvent.click(screen.getByTestId("editor-leftpanel-tab-text"));
  fireEvent.click(screen.getByTestId("editor-library-item-text-box"));
};
const chooseRailSlide = (name: RegExp) => fireEvent.click(within(screen.getByRole("complementary", { name: "Danh sách slide" })).getByRole("button", { name }));
// The editor is loaded lazily. Load it once up front: on a slow runner the first import
// takes longer than a findBy wait.
beforeAll(async () => {
  await import("../../canvas/CanvasSlideEditor");
}, 60_000);

const editorRoot = () => document.querySelector('[data-testid="editor-stage"]') as HTMLElement;
/** "Slide n / m" of the current slide: the page's heading, or the full-screen editor's top bar (Phase 5). */
const position = () => document.querySelector('[data-testid="editor-slide-position"]')?.textContent?.split(" · ")[0] ?? screen.getByRole("heading", { name: /^Slide \d+ \/ \d+$/ }).textContent;
/** F2 on the current filmstrip tile opens its name field. */
const openName = async () => {
  fireEvent.keyDown(await screen.findByRole("button", { name: /^Slide \d+:/, current: true }), { key: "F2" });
  return screen.getByLabelText("Tên slide") as HTMLInputElement;
};
const rename = async (value: string) => {
  const field = await openName();
  fireEvent.change(field, { target: { value } });
  fireEvent.keyDown(field, { key: "Enter" });
};
/** The n-th slide in the page rail or, in full screen, in the filmstrip. */
const listedSlide = (index: number) => document.querySelectorAll<HTMLElement>('[data-testid^="editor-filmstrip-tile-"]')[index];

beforeEach(() => {
  sessionStorage.clear();
  registry.props = {};
  clearEditorMemory();
  window.localStorage.removeItem(DRAFT_KEY);
  window.localStorage.removeItem(SLIDE_CLIPBOARD_KEY);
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

// The media and AI drawing tools are off for teachers; these tests keep them working behind their switch.
beforeEach(() => { vi.stubEnv("VITE_SLIDE_MEDIA_TOOLS", "1"); });

describe("Teacher slides page with free-form canvas slides", () => {
  it("adds a free slide from a gallery template, enables save, and saves it as ADD_SLIDE with a CANVAS block", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([blockSlide]));
    const createRevision = vi.spyOn(teacherPresentationApi, "createRevision").mockResolvedValue(deck([blockSlide]));
    page();
    await screen.findByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
    expect(saveButton().disabled).toBe(true);

    fireEvent.click(screen.getByTestId("editor-leftpanel-tab-lessons"));
    fireEvent.click(await screen.findByRole("button", { name: "Mở đầu" }));

    expect(screen.queryByRole("dialog", { name: "Thêm slide" })).toBeNull();
    expect(await screen.findByTestId("editor-stage")).toBeTruthy();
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

  it("opening and folding the lesson tab adds nothing, and the classic text slide is no longer offered", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([blockSlide]));
    page();
    await screen.findByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
    fireEvent.click(screen.getByTestId("editor-leftpanel-tab-lessons"));
    fireEvent.click(screen.getByRole("button", { name: "Thu gọn bảng thêm" }));
    expect(screen.queryByRole("dialog", { name: "Thêm slide" })).toBeNull();
    expect(position()).toBe("Slide 1 / 1");

    fireEvent.click(screen.getByTestId("editor-leftpanel-tab-lessons"));
    await screen.findByRole("button", { name: "Mở đầu" });
    expect(screen.queryByRole("button", { name: "Slide chữ cổ điển" })).toBeNull();
    expect(screen.queryByText("Bộ slide theo chủ đề")).toBeNull();
  });

  it("adds a text element with the tool rail and Ctrl+Z on the canvas removes it; Ctrl+Shift+Z brings it back", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide()]));
    page();
    await screen.findByTestId("editor-stage");
    expect(hits()).toEqual(["t1"]);

    addText();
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
    await screen.findByTestId("editor-stage");
    expect(registry.props["hit:t1"].draggable).toBe(true);
    addText();
    fireEvent.click(saveButton());
    await waitFor(() => expect(registry.props["hit:t1"].draggable).toBe(false));
    await act(async () => { finish(deck([freeSlide()])); });
  });

  it("saves an edit of a saved free slide as SET_SLIDE_CONTENT with the canvas", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide()]));
    const createRevision = vi.spyOn(teacherPresentationApi, "createRevision").mockResolvedValue(deck([freeSlide()]));
    page();
    await screen.findByTestId("editor-stage");
    addText();
    fireEvent.click(saveButton());
    await waitFor(() => expect(createRevision).toHaveBeenCalled());
    const [op] = createRevision.mock.calls[0][2].operations;
    expect(op.op).toBe("SET_SLIDE_CONTENT");
    if (op.op !== "SET_SLIDE_CONTENT") throw new Error("unexpected op");
    expect(op.layout).toBe("FREE");
    expect((op.blocks?.[0] as CanvasBlock).elements.map((el) => el.type)).toEqual(["TEXT", "TEXT"]);
  });

  it("renames a slide from the name under its thumbnail, as one undo step", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide()]));
    page();
    await rename("Bức tranh mùa thu");
    expect(screen.getByRole("button", { name: "Slide 1: Bức tranh mùa thu" })).toBeTruthy();
    fireEvent.keyDown(editorRoot(), { key: "z", ctrlKey: true });
    expect(screen.getByRole("button", { name: "Slide 1: Trang tự do" })).toBeTruthy();
  });

  it("shows the right editor for a block slide and a free slide in one deck, through reorder, undo and delete", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([blockSlide, freeSlide()]));
    page();
    await screen.findByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
    expect(screen.getByLabelText("Tiêu đề slide")).toBeTruthy();
    expect(screen.queryByTestId("editor-stage")).toBeNull();

    chooseRailSlide(/Slide 2: Trang tự do/);
    expect(await screen.findByTestId("editor-stage")).toBeTruthy();
    expect(screen.queryByLabelText("Tiêu đề slide")).toBeNull();

    // Move the free slide up with Alt+ArrowUp, then undo the move.
    fireEvent.keyDown(screen.getByRole("button", { name: /Slide 2: Trang tự do/ }), { key: "ArrowUp", altKey: true });
    expect(screen.getByRole("button", { name: /Slide 1: Trang tự do/ })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Hoàn tác/ }));
    expect(screen.getByRole("button", { name: /Slide 2: Trang tự do/ })).toBeTruthy();

    // Delete the block slide; the free slide stays and its editor is shown.
    fireEvent.click(screen.getByRole("button", { name: "Thao tác slide 1" }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Xóa — slide 1" }));
    expect(await screen.findByTestId("editor-stage")).toBeTruthy();
    expect(position()).toBe("Slide 1 / 1");
    fireEvent.click(screen.getByRole("button", { name: /Hoàn tác/ }));
    expect(position()).toMatch(/^Slide \d \/ 2$/);
  });

  it("renders the ready revision and the presenter read-only for a free slide: stage, no tool rail", async () => {
    const ready: LessonPresentation = { ...deck([freeSlide()]), ready_revision_no: 1, presentable: true, head: { ...head([freeSlide()]), state: "READY" } };
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(ready);
    page();
    await screen.findByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
    fireEvent.click(screen.getByRole("button", { name: "Thêm" }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Ghi chú và bản dạy" }));
    fireEvent.click(screen.getByRole("button", { name: "Xem bản sẵn sàng" }));
    const presenter = await screen.findByRole("dialog", { name: "Trình chiếu · Bản sẵn sàng" });
    await waitFor(() => expect(presenter.querySelector('[data-konva="Stage"]')).not.toBeNull());
    expect(screen.queryByTestId("editor-stage")).toBeNull();
    expect(hits()).toEqual([]);
  });

  it("plays a video element in the read-only preview and keeps it inert in the editor", async () => {
    const video: CanvasElement = { id: "v1", type: "VIDEO", x: 0, y: 0, w: 640, h: 360, rotation: 0, url: "https://youtu.be/dQw4w9WgXcQ" };
    const ready: LessonPresentation = { ...deck([freeSlide([video])]), ready_revision_no: 1, presentable: true, head: { ...head([freeSlide([video])]), state: "READY" } };
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(ready);
    page();
    expect((await screen.findByTitle("Video bài học") as HTMLIFrameElement).style.pointerEvents).toBe("none");
    fireEvent.click(screen.getByRole("button", { name: "Trình chiếu" }));
    const frame = await screen.findByTitle("Video bài học");
    expect(frame.getAttribute("src")).toBe("https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ");
    expect((frame as HTMLIFrameElement).style.pointerEvents).toBe("auto");

    fireEvent.click(screen.getByRole("button", { name: "Thoát" }));
    await screen.findByTestId("editor-stage");
    expect((screen.getByTitle("Video bài học") as HTMLIFrameElement).style.pointerEvents).toBe("none");
  });

  it("a text that outgrows its box makes the element taller, in the same undo step as the typing", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide()]));
    page();
    await screen.findByTestId("editor-stage");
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
    await screen.findByTestId("editor-stage");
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
    await screen.findByTestId("editor-stage");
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
    await screen.findByTestId("editor-stage");
    fireEvent.click(screen.getByTestId("editor-leftpanel-tab-text"));
    expect((screen.getByTestId("editor-library-item-text-box") as HTMLButtonElement).disabled).toBe(true);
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
    await screen.findByTestId("editor-stage");
    expect(hits()).toEqual(["t1", "t2"]);
  });

  it("keeps a free slide made in this tab in the local draft", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([blockSlide]));
    vi.useFakeTimers({ shouldAdvanceTime: true });
    page();
    await screen.findByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
    fireEvent.click(screen.getByTestId("editor-leftpanel-tab-lessons"));
    fireEvent.click(await screen.findByRole("button", { name: "Trống" }));
    await act(async () => { vi.advanceTimersByTime(2000); });
    const saved = JSON.parse(window.localStorage.getItem(DRAFT_KEY) ?? "{}") as { slides?: Slide[] };
    expect(saved.slides?.[1]?.layout).toBe("FREE");
    expect(saved.slides?.[1]?.blocks?.[0]?.type).toBe("CANVAS");
  });

  it("keeps the studio, panel, focus and selected slide through a reload", async () => {
    const slides = [blockSlide, freeSlide()];
    const get = vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck(slides));
    page();
    await screen.findByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
    chooseRailSlide(/Slide 2: Trang tự do/);
    await screen.findByTestId("editor-stage");
    fireEvent.click(screen.getByTestId("editor-leftpanel-tab-lessons"));
    fireEvent.click(screen.getByRole("button", { name: "Thêm" }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Ghi chú và bản dạy" }));
    const studio = screen.getByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
    const tab = await within(studio).findByRole("tab", { name: "Ghi chú và bản dạy" });
    const reload = within(studio).getByRole("button", { name: "Tải lại" });
    let finish!: (value: LessonPresentation) => void;
    get.mockReturnValueOnce(new Promise((resolve) => { finish = resolve; }));
    tab.focus();
    fireEvent.click(reload);
    await waitFor(() => expect(get).toHaveBeenCalledTimes(2));
    expect(screen.getByRole("dialog", { name: "Trình soạn slide toàn màn hình" })).toBe(studio);
    expect(document.activeElement).toBe(tab);
    await act(async () => finish(deck(slides)));
    expect(screen.getByRole("dialog", { name: "Trình soạn slide toàn màn hình" })).toBe(studio);
    expect(document.activeElement).toBe(tab);
    expect(screen.getByTestId("editor-leftpanel-tab-lessons").getAttribute("aria-selected")).toBe("true");
    expect(position()).toBe("Slide 2 / 2");
  });

  it("stores an edit immediately when a stale save reloads and lets the teacher recover it", async () => {
    const saved = deck([freeSlide()]);
    const fresh = { ...saved, revision: 3, head_revision_no: 2, head: { ...saved.head, revision_no: 2 } };
    const get = vi.spyOn(teacherPresentationApi, "get").mockResolvedValueOnce(saved).mockResolvedValue(fresh);
    vi.spyOn(teacherPresentationApi, "createRevision").mockRejectedValueOnce(new BackendApiError("Stale", "STALE_REVISION", 409));
    page();
    await screen.findByTestId("editor-stage");
    fireEvent.keyDown(editorRoot(), { key: "t" });
    expect(hits()).toHaveLength(2);
    fireEvent.click(saveButton());
    await waitFor(() => expect(get).toHaveBeenCalledTimes(2));
    const restore = await screen.findByRole("button", { name: "Khôi phục" });
    expect(hits()).toEqual(["t1"]);
    const local = JSON.parse(window.localStorage.getItem(DRAFT_KEY) ?? "{}");
    expect(local.baseRevision).toBe(2);
    expect(local.slides[0].blocks[0].elements).toHaveLength(2);
    expect(screen.getByText(/Máy chủ đã có phiên bản mới/)).toBeTruthy();
    fireEvent.click(restore);
    expect(hits()).toHaveLength(2);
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
    await screen.findByTestId("editor-stage");
    addText();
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
    await screen.findByTestId("editor-stage");
    addText();
    fireEvent.click(saveButton());
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toMatch(/vượt quá giới hạn 1 MiB/);
    expect(alert.textContent).not.toMatch(/Ảnh/);
  });

  it("undoes interleaved canvas and block-slide edits in order", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([blockSlide, freeSlide()]));
    page();
    await screen.findByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
    fireEvent.change(screen.getByLabelText("Tiêu đề slide"), { target: { value: "Mèo mướp" } });
    chooseRailSlide(/Slide 2: Trang tự do/);
    await screen.findByTestId("editor-stage");
    addText();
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
    await screen.findByTestId("editor-stage");
    expect(hits()).toHaveLength(2);
  });

  it("leaves Ctrl+Z in the slide-name field to the browser, and Ctrl+Z on the canvas undoes the rename", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide()]));
    page();
    const name = await openName();
    fireEvent.change(name, { target: { value: "Mùa thu" } });
    const event = new KeyboardEvent("keydown", { key: "z", ctrlKey: true, bubbles: true, cancelable: true });
    name.dispatchEvent(event);
    expect(event.defaultPrevented).toBe(false);
    expect((screen.getByLabelText("Tên slide") as HTMLInputElement).value).toBe("Mùa thu");
    fireEvent.keyDown(name, { key: "Enter" });
    expect(screen.getByRole("button", { name: "Slide 1: Mùa thu" })).toBeTruthy();

    fireEvent.keyDown(editorRoot(), { key: "z", ctrlKey: true });
    expect(screen.getByRole("button", { name: "Slide 1: Trang tự do" })).toBeTruthy();
  });
});

describe("Teacher slides page: free editing with many elements (Task 20)", () => {
  const click = (id: string, shiftKey = false) => act(() => handler(`hit:${id}`, "onClick")({ evt: { shiftKey } }));
  const elementsOf = () => Array.from(editorRoot().querySelectorAll('[data-konva="Group"]')).map((el) => el.getAttribute("data-id"));
  const groupProps = (id: string) => registry.props[id] as { x: number; y: number; width: number; height: number };

  it("copies on one free slide and pastes on another: same size and coordinates; a block slide refuses the paste with a notice", async () => {
    const second = freeSlide([text("u1", { x: 600, y: 400 })], { slide_id: "slide-free-2", position: 3, title: "Trang hai" });
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide([text("t1", { w: 300, h: 90 })]), blockSlide, second].map((s, i) => ({ ...s, position: i + 1 }))));
    page();
    await screen.findByTestId("editor-stage");
    click("t1");
    const formats = new Map<string, string>();
    const clipboardData = {
      setData: (type: string, value: string) => formats.set(type, value),
      getData: (type: string) => formats.get(type) ?? "",
      files: [],
    };
    fireEvent.copy(editorRoot(), { clipboardData });

    chooseRailSlide(/Slide 3: Trang hai/);
    await waitFor(() => expect(hits()).toEqual(["u1"]));
    fireEvent.paste(editorRoot(), { clipboardData });
    expect(hits()).toHaveLength(2);
    const pasted = hits()[1];
    expect(groupProps(pasted)).toMatchObject({ width: 300, height: 90, x: 100 + 150, y: 100 + 45 });

    fireEvent.click(listedSlide(1));
    const blockEditor = await waitFor(() => document.querySelector('[data-testid="slide-canvas-editor"]') as HTMLElement);
    fireEvent.keyDown(blockEditor, { key: "v", ctrlKey: true });
    const refusal = await screen.findByText("Hãy chọn một slide tự do để dán.");
    // A refusal is a warning (status role, butter tone; in full screen the warning banner), never the green success notice.
    const alert = refusal.closest('[role="status"]') as HTMLElement;
    expect(alert.getAttribute("data-tone")).toBe("warning");
    expect(document.querySelector('[data-testid="editor-stage"]')).toBeNull();
    expect(screen.getByLabelText("Tiêu đề slide")).toBeTruthy();
  });

  it("Delete of three selected elements is one undo; a burst of arrow nudges is one undo", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide([text("t1"), text("t2", { x: 300 }), text("t3", { x: 600 })])]));
    page();
    await screen.findByTestId("editor-stage");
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
    await screen.findByTestId("editor-stage");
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
    await screen.findByTestId("editor-stage");
    click("t1"); click("t2", true);
    fireEvent.click(screen.getByRole("button", { name: "Căn phần tử" })); // texts: aligning sits behind one button
    fireEvent.click(screen.getByRole("button", { name: "Căn mép trên" }));
    expect(groupProps("t2").y).toBe(100 + 40);
    fireEvent.pointerDown(document.body); // the press that closes the align panel (click alone does not send it)
    fireEvent.click(screen.getByRole("button", { name: /Hoàn tác/ }));
    expect(groupProps("t2").y).toBe(300 + 40);
    fireEvent.click(screen.getByRole("button", { name: "Phím tắt" }));
    const list = screen.getByRole("dialog", { name: "Phím tắt" });
    const search = within(list).getByRole("searchbox", { name: "Tìm phím tắt" });
    expect(within(list).getAllByRole("row").length).toBeGreaterThan(5);
    expect(document.activeElement).toBe(search);
    fireEvent.change(search, { target: { value: "Lưu bản nháp" } });
    expect(within(list).getAllByRole("row")).toHaveLength(1);
    fireEvent.keyDown(search, { key: "Escape" });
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
    await screen.findByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
    chooseRailSlide(/Slide 2: Trang tự do/);
    await screen.findByTestId("editor-stage");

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
    expect(ops.map((op) => "slide_id" in op ? op.slide_id : undefined)).toEqual(["slide-free"]);
  });

  it("one Hoàn tác takes back a whole apply-to-all; Làm lại brings it back for every free slide (Task 21)", async () => {
    const second = freeSlide([text("u1")], { slide_id: "slide-free-2", position: 3, title: "Trang hai" });
    const third = freeSlide([text("v1")], { slide_id: "slide-free-3", position: 4, title: "Trang ba" });
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([blockSlide, freeSlide(), second, third]));
    const createRevision = vi.spyOn(teacherPresentationApi, "createRevision").mockResolvedValue(deck([blockSlide, freeSlide(), second, third]));
    page();
    await screen.findByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
    chooseRailSlide(/Slide 2: Trang tự do/);
    await screen.findByTestId("editor-stage");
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
    expect(ops.map((op) => "slide_id" in op ? op.slide_id : undefined).sort()).toEqual(["slide-free", "slide-free-2", "slide-free-3"]);
  });

});

describe("Teacher slides page: full-screen editor with the bottom filmstrip (Phase 5 Task 24)", () => {
  const shell = () => screen.getByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
  const queryShell = () => screen.queryByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
  const strip = () => within(shell()).getByRole("complementary", { name: "Danh sách slide" });
  const tile = (name: RegExp) => within(strip()).getByRole("button", { name });
  /** The FREE slide editor is lazy-loaded. */
  const editorReady = () => screen.findByTestId("editor-stage", {}, { timeout: 5000 });
  const second = () => freeSlide([text("u1")], { slide_id: "slide-free-2", position: 3, title: "Trang hai" });

  it("page: opening a FREE slide shows the shell with the filmstrip at the bottom, Save still works and one undo reverts the last edit", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([blockSlide, freeSlide()]));
    const createRevision = vi.spyOn(teacherPresentationApi, "createRevision").mockResolvedValue(deck([blockSlide, freeSlide()]));
    page();
    await screen.findByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
    expect(queryShell()).not.toBeNull();
    expect(screen.getByLabelText("Tiêu đề slide")).toBeTruthy();
    chooseRailSlide(/Slide 2: Trang tự do/);

    const root = await screen.findByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
    expect(root.parentElement).toBe(document.body);
    expect(document.body.style.overflow).toBe("hidden");
    expect(root.querySelector('[data-testid="editor-filmstrip-slot"]')?.contains(strip())).toBe(true);
    expect(within(strip()).getAllByRole("button", { name: /^Slide \d+:/ }).map((el) => el.getAttribute("aria-label"))).toEqual(["Slide 1: Con mèo", "Slide 2: Trang tự do"]);
    expect(tile(/Slide 2/).getAttribute("aria-current")).toBe("true");
    expect(within(root).getByText("Buổi vẽ")).toBeTruthy();
    // The editor lives in the shell only: one tool rail, one stage.
    // The slide editor is lazy-loaded: wait for it.
    expect(await within(root).findByTestId("editor-stage", {}, { timeout: 5000 })).toBeTruthy();
    expect(document.querySelectorAll('[data-testid="editor-stage"]')).toHaveLength(1);

    addText();
    addText();
    expect(hits()).toHaveLength(3);
    expect(within(root).getByText("Chưa lưu")).toBeTruthy();
    fireEvent.click(within(root).getByRole("button", { name: /Hoàn tác/ }));
    expect(hits()).toHaveLength(2);

    fireEvent.click(within(root).getByRole("button", { name: "Lưu (Ctrl+S)" }));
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
    expect(document.querySelector('[data-testid="editor-stage"]')).toBeNull();
    fireEvent.change(within(shell()).getByLabelText("Tiêu đề slide"), { target: { value: "Mèo mướp" } });
    fireEvent.click(within(shell()).getByRole("button", { name: /Hoàn tác/ }));
    expect((within(shell()).getByLabelText("Tiêu đề slide") as HTMLTextAreaElement).value).toBe("Con mèo");
  });

  it("asks before leaving the studio when there are unsaved edits and returns to the session list", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide()]));
    page();
    await editorReady();
    addText();
    fireEvent.click(within(shell()).getByRole("button", { name: "Về buổi dạy" }));
    const ask = screen.getByRole("alertdialog", { name: "Về danh sách buổi dạy?" });
    fireEvent.click(within(ask).getByRole("button", { name: "Ở lại" }));
    expect(hits()).toHaveLength(2);
    expect(saveButton().disabled).toBe(false);
    fireEvent.click(within(shell()).getByRole("button", { name: "Về buổi dạy" }));
    fireEvent.click(within(screen.getByRole("alertdialog")).getByRole("button", { name: "Đóng, chưa lưu" }));
    act(() => window.dispatchEvent(new PopStateEvent("popstate")));
    await waitFor(() => expect(queryShell()).toBeNull());
    expect(window.localStorage.getItem(DRAFT_KEY)).not.toBeNull();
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
    const names = within(strip()).getAllByRole("button", { name: /^Slide \d+:/ }).map((el) => el.getAttribute("aria-label"));
    expect(names).toEqual(["Slide 1: Trang tự do", "Slide 2: Trang tự do", "Slide 3: Trang hai"]);
    expect(within(strip()).getAllByRole("button", { name: /^Slide \d+:/ })[1].getAttribute("aria-current")).toBe("true");
  });

  it("opens every tool inside the studio and keeps pending edits while switching panels", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide(), { ...blockSlide, position: 2 }]));
    page();
    await screen.findByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
    fireEvent.click(tile(/Slide 2: Con mèo/));
    fireEvent.change(within(shell()).getByLabelText("Tiêu đề slide"), { target: { value: "Mèo mướp" } });
    for (const label of ["Ghi chú và bản dạy", "Hình ảnh", "Tạo hình bằng AI"]) {
      fireEvent.click(within(shell()).getByRole("button", { name: "Thêm" }));
      fireEvent.click(screen.getByRole("menuitem", { name: label }));
      const tab = within(shell()).getByRole("tab", { name: label });
      expect(tab.getAttribute("aria-selected")).toBe("true");
      expect(screen.queryByRole("alertdialog")).toBeNull();
      expect((within(shell()).getByLabelText("Tiêu đề slide") as HTMLTextAreaElement).value).toBe("Mèo mướp");
    }
    fireEvent.click(within(shell()).getByRole("button", { name: "Đóng bảng công cụ" }));
    expect(screen.queryByTestId("editor-inspector")).toBeNull();
    fireEvent.click(within(shell()).getByRole("button", { name: /hình minh họa/ }));
    expect(within(shell()).getByRole("tab", { name: "Hình ảnh" }).getAttribute("aria-selected")).toBe("true");
  });

  it("in full screen a success notice goes away after a few seconds, and every notice has a dismiss ✕", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide()]));
    vi.spyOn(teacherPresentationApi, "createRevision").mockResolvedValue(deck([freeSlide()]));
    page();
    await screen.findByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
    await editorReady();
    addText();
    fireEvent.click(within(shell()).getByRole("button", { name: "Lưu (Ctrl+S)" }));
    const notice = await within(shell()).findByText("Đã tạo bản nháp mới.");
    expect(notice.closest("[data-tone]")?.querySelector("button[aria-label='Đóng thông báo']")).toBeTruthy();
    await act(async () => { await Promise.resolve(); });
    act(() => { vi.advanceTimersByTime(4000); });
    expect(within(shell()).getByText("Đã tạo bản nháp mới.")).toBeTruthy();
    act(() => { vi.advanceTimersByTime(1100); });
    expect(within(shell()).queryByText("Đã tạo bản nháp mới.")).toBeNull();

    // Dismissed by hand before the timer.
    addText();
    fireEvent.click(within(shell()).getByRole("button", { name: "Lưu (Ctrl+S)" }));
    await within(shell()).findByText("Đã tạo bản nháp mới.");
    const dismiss = within(shell().querySelector('[data-testid="editor-messages"]') as HTMLElement).getByRole("button", { name: "Đóng thông báo" });
    fireEvent.click(dismiss);
    expect(within(shell()).queryByText("Đã tạo bản nháp mới.")).toBeNull();
  });

  it("pastes one uploaded image and reverts the entire paste in one undo", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide()]));
    const upload = vi.spyOn(teacherPresentationApi, "uploadImage").mockResolvedValue("upl_pasted");
    page();
    await editorReady();
    fireEvent.paste(editorRoot(), { clipboardData: { files: [new File(["image"], "clipboard", { type: "image/png" })], getData: () => "" } });
    await waitFor(() => expect(hits()).toHaveLength(2));
    expect(upload).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({ name: "anh-da-dan.png" }), "occ-1", expect.objectContaining({ create: expect.any(String), complete: expect.any(String) }), expect.any(Function));
    expect(screen.getByRole("button", { name: "Thay ảnh" })).toBeTruthy();
    fireEvent.click(within(shell()).getByRole("button", { name: /Hoàn tác/ }));
    expect(hits()).toEqual(["t1"]);
    expect(saveButton().disabled).toBe(true);
  });

  it("finishes an image paste on the original slide after switching slides", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide(), second()]));
    let finish!: (asset: string) => void;
    const upload = vi.spyOn(teacherPresentationApi, "uploadImage").mockReturnValue(new Promise((resolve) => { finish = resolve; }));
    page();
    await editorReady();
    fireEvent.paste(editorRoot(), { clipboardData: { files: [new File(["image"], "clipboard", { type: "image/png" })], getData: () => "" } });
    await waitFor(() => expect(upload).toHaveBeenCalledTimes(1));
    fireEvent.click(tile(/Slide 2: Trang hai/));
    const other = hits();
    await act(async () => finish("upl_pasted"));
    expect(hits()).toEqual(other);
    fireEvent.click(tile(/Slide 1: Trang tự do/));
    expect(hits()).toHaveLength(2);
    fireEvent.click(within(shell()).getByRole("button", { name: /Hoàn tác/ }));
    expect(hits()).toEqual(["t1"]);
  });

  it("shows the guide once in the panel and keeps it out of the inspector", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide()]));
    page();
    await editorReady();
    fireEvent.click(screen.getByTestId("editor-leftpanel-tab-guide"));
    const panel = screen.getByRole("tabpanel", { name: "H\u01b0\u1edbng d\u1eabn v\u1ebd" });
    expect(within(panel).getByText("Bài này chưa có hướng dẫn vẽ.")).toBeTruthy();
    expect(screen.queryByTestId("editor-rail-picker")).toBeNull();
    expect(screen.queryByTestId("editor-inspector")).toBeNull();
  });

  it("shows none of the retired labels anywhere on the page, with nothing selected or an element selected", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide()]));
    page();
    await editorReady();
    const forbidden = ["Kho slide", "Bài có sẵn", "Hướng dẫn SVG", "Thư viện"];
    const visible = () => [document.body.textContent ?? "", ...Array.from(document.body.querySelectorAll("[aria-label],[title]")).flatMap((el) => [el.getAttribute("aria-label") ?? "", el.getAttribute("title") ?? ""])].join("\n");
    const expectClean = (state: string) => { for (const word of forbidden) expect(visible(), `"${word}" while ${state}`).not.toContain(word); };
    expectClean("nothing is selected");
    for (const tab of ["elements", "uploads", "text", "lessons", "guide"]) {
      fireEvent.click(screen.getByTestId(`editor-leftpanel-tab-${tab}`));
      expectClean(`tab ${tab} is open`);
    }
    await act(async () => { (registry.props["hit:t1"].onClick as (e: unknown) => void)({ evt: { shiftKey: false } }); });
    expectClean("an element is selected");
  });

  it("prevents the browser's Ctrl+L when the editor has no selected element", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide()]));
    page();
    await editorReady();
    expect(fireEvent.keyDown(editorRoot(), { key: "l", ctrlKey: true })).toBe(false);
  });

  it("uses the canvas title when the filmstrip clipboard has an empty title", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide([text("t1")], { title: "" })]));
    page();
    const tile = await screen.findByRole("button", { name: "Slide 1: Trang tự do" });
    fireEvent.keyDown(tile, { key: "c", ctrlKey: true });
    fireEvent.keyDown(tile, { key: "v", ctrlKey: true });
    expect(await screen.findByRole("button", { name: "Slide 2: Chào cả lớp" })).toBeTruthy();
  });

  it("keeps teacher-only notes when saving a single slide from a ready lesson", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide()]));
    const save = vi.spyOn(teacherPresentationApi, "createRevision").mockResolvedValue(deck([freeSlide()]));
    page();
    await editorReady();
    fireEvent.click(screen.getByTestId("editor-leftpanel-tab-lessons"));
    fireEvent.click(await screen.findByRole("button", { name: "Xem bài: Vẽ con mèo" }));
    fireEvent.click(await screen.findByRole("checkbox", { name: /^3\./ }));
    fireEvent.click(screen.getByRole("button", { name: /Thêm 1 slide/ }));
    fireEvent.click(saveButton());
    await waitFor(() => expect(save).toHaveBeenCalledTimes(1));
    expect(save.mock.calls[0][2].operations[0]).toMatchObject({ op: "ADD_SLIDE", notes: expect.stringMatching(/ngón tay/) });
  });

  it.each([100, 49])("refuses a ready lesson when the current deck has %i slides or pending adds", async (count) => {
    const saved = count === 100
      ? Array.from({ length: count }, (_, index) => ({ ...blockSlide, slide_id: `saved-${index}`, position: index + 1 }))
      : [blockSlide];
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck(saved));
    if (count === 49) {
      const slides = [...saved, ...Array.from({ length: count }, (_, index) => ({ ...blockSlide, slide_id: `local-${index}`, position: index + 2 }))];
      window.localStorage.setItem(DRAFT_KEY, JSON.stringify({ baseRevision: 2, headRevisionNo: 1, savedAt: Date.now(), slides }));
    }
    page();
    if (count === 49) fireEvent.click(await screen.findByRole("button", { name: "Khôi phục" }));
    fireEvent.click(await screen.findByTestId("editor-leftpanel-tab-lessons"));
    const library = screen.getByTestId("editor-leftpanel");
    fireEvent.click(await within(library).findByRole("button", { name: "Xem bài: Vẽ con mèo" }));
    fireEvent.click(within(library).getByRole("button", { name: /^Dùng cả bài/ }));
    expect(within(library).getByRole("alert").textContent).toMatch(count === 100 ? /đủ 100 slide/ : /tối đa 50 thao tác/);
    expect(position()).toMatch(count === 100 ? /\/ 100$/ : /\/ 50$/);
  });

  it.each([false, true])("keeps the filmstrip clipboard through remount, uploaded image=%s", async (uploaded) => {
    const image: CanvasElement = { id: "upload", type: "IMAGE", x: 20, y: 20, w: 200, h: 100, rotation: 0, asset_ref: "upl_saved", alt_text: "Ảnh mẫu" };
    const source = freeSlide(uploaded ? [text("source-text"), image] : [text("source-text")], { title: "Trang nguồn" });
    const dest = freeSlide([text("dest-text")], { title: "Trang đích" });
    vi.spyOn(teacherPresentationApi, "get").mockImplementation(async (id) => id === "occ-1" ? deck([source]) : { ...deck([dest]), occurrence_id: id });
    const from = page();
    fireEvent.keyDown(await screen.findByRole("button", { name: "Slide 1: Trang nguồn" }), { key: "c", ctrlKey: true });
    expect(window.localStorage.getItem(SLIDE_CLIPBOARD_KEY)).not.toBeNull();
    from.unmount();

    const to = page("occ-2");
    fireEvent.keyDown(await screen.findByRole("button", { name: "Slide 1: Trang đích" }), { key: "v", ctrlKey: true });
    if (uploaded) {
      expect(screen.getByText(/Ảnh tải lên chỉ dùng được trong buổi dạy gốc/)).toBeTruthy();
      expect(position()).toBe("Slide 1 / 1");
      to.unmount();
      page();
      fireEvent.keyDown(await screen.findByRole("button", { name: "Slide 1: Trang nguồn" }), { key: "v", ctrlKey: true });
      expect(await screen.findByRole("button", { name: "Slide 2: Trang nguồn" })).toBeTruthy();
      await waitFor(() => expect(hits()).toHaveLength(2));
    } else {
      expect(await screen.findByRole("button", { name: "Slide 2: Trang nguồn" })).toBeTruthy();
      await waitFor(() => expect(hits()).toHaveLength(1));
      expect(hits()).not.toEqual(["source-text"]);
    }
  });

  it("Escape deselects, leaves hand mode, then asks before leaving with unsaved edits", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide()]));
    page();
    await screen.findByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
    await editorReady();
    addText();
    fireEvent.keyDown(editorRoot(), { key: "h" });
    const hand = screen.getByRole("button", { name: "Công cụ bàn tay (H)" });
    expect(screen.getByRole("toolbar", { name: "Chỉnh phần tử đang chọn" })).toBeTruthy();
    fireEvent.keyDown(editorRoot(), { key: "Escape" });
    expect(screen.queryByRole("toolbar", { name: "Chỉnh phần tử đang chọn" })).toBeNull();
    expect(hand.getAttribute("aria-pressed")).toBe("true");
    expect(screen.queryByRole("alertdialog")).toBeNull();
    fireEvent.keyDown(editorRoot(), { key: "Escape" });
    expect(hand.getAttribute("aria-pressed")).toBe("false");
    expect(screen.queryByRole("alertdialog")).toBeNull();
    fireEvent.keyDown(editorRoot(), { key: "Escape" });
    expect(screen.getByRole("alertdialog", { name: "Về danh sách buổi dạy?" })).toBeTruthy();
  });
});

describe("Teacher slides page: the optional canvas options (FEAT-121 T2)", () => {
  const nulls = { opacity: null, font_family: null, underline: null, strike: null, uppercase: null, letter_spacing: null, line_height: null, effect: null, effect_color: null };
  const withNulls = () => freeSlide([{ ...text("t1"), ...nulls } as unknown as CanvasElement]);
  const reordered = () => freeSlide([Object.fromEntries(Object.entries(text("t1")).reverse()) as unknown as CanvasElement]);
  const storeDraft = (slides: Slide[]) => window.localStorage.setItem(DRAFT_KEY, JSON.stringify({ baseRevision: 2, headRevisionNo: 1, savedAt: Date.now(), slides }));

  it.each([
    ["the server writes null, the draft omits", withNulls, reordered],
    ["the server omits, the draft writes null", () => freeSlide(), withNulls],
    ["only the key order differs", () => freeSlide(), reordered],
  ])("an old lesson opens as saved with no operations when %s", async (_, server, local) => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([server()]));
    storeDraft([local()]);
    page();
    await screen.findByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
    expect(screen.queryByRole("button", { name: "Khôi phục" })).toBeNull();
    expect(saveButton().disabled).toBe(true);
    expect(screen.getByText("Đã lưu")).toBeTruthy();
  });

  it("a real difference in a new option is a change, and it is saved without null fields", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([withNulls()]));
    const createRevision = vi.spyOn(teacherPresentationApi, "createRevision").mockResolvedValue(deck([withNulls()]));
    storeDraft([freeSlide([text("t1", { underline: true })])]);
    page();
    fireEvent.click(await screen.findByRole("button", { name: "Khôi phục" }));
    fireEvent.click(saveButton());
    await waitFor(() => expect(createRevision).toHaveBeenCalled());
    const op = createRevision.mock.calls[0][2].operations.find((item) => item.op === "SET_SLIDE_CONTENT") as { blocks: CanvasBlock[] };
    expect(op.blocks[0].elements[0]).toEqual(text("t1", { underline: true }));
  });
});

it("text added by a click is ready to type over, and a layout fills the blank free slide it is clicked on", async () => {
  vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide([], { slide_id: "slide-free", position: 1, title: "" })]));
  page();
  await screen.findByRole("dialog", { name: "Trình soạn slide toàn màn hình" });
  const tiles = () => within(screen.getByRole("complementary", { name: "Danh sách slide" })).getAllByRole("button", { name: /^Slide \d+:/ });
  fireEvent.click(screen.getByTestId("editor-leftpanel-tab-lessons"));
  fireEvent.click(await screen.findByRole("button", { name: "Mở đầu" }));
  expect(tiles()).toHaveLength(1);
  await waitFor(() => expect(hits().length).toBeGreaterThan(0));
  const before = hits().length;
  addText();
  const area = await screen.findByLabelText("Nội dung chữ") as HTMLTextAreaElement;
  await waitFor(() => expect(document.activeElement).toBe(area));
  expect(area.value.length).toBeGreaterThan(0);
  expect([area.selectionStart, area.selectionEnd]).toEqual([0, area.value.length]);
  expect(hits()).toHaveLength(before + 1);
});
