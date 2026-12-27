import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ReactNode } from "react";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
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

import { teacherOccurrenceApi, type Occurrence, type PlanRevision } from "../../../../shared/api/teacherOccurrenceApi";
import { teacherPresentationApi, type LessonPresentation, type PresentationRevision } from "../../../../shared/api/teacherPresentationApi";
import type { CanvasBlock, CanvasElement, CanvasText } from "../../canvas/canvasTypes";
import { clearEditorMemory } from "../../canvas/canvasEditorMemory";
import { SLIDE_CLIPBOARD_KEY } from "../../canvas/slideClipboard";
import { TeacherSlidesPage } from "../TeacherSlidesPage";
import { KID_FORBIDDEN, visibleLabels } from "../../canvas/__tests__/labelScan";

const hash = "a".repeat(64);
const occurrence: Occurrence = { contract: "LessonOccurrenceV1", occurrence_id: "occ-1", class_id: "class-1", title: "Buổi vẽ", scheduled_date: null, state: "APPROVED", revision: 1, responsible_teacher_ref: "teacher-1", lesson_version_ref: null, lesson_version_no: null, approved_plan: { revision_no: 2, plan_hash: hash, approved_at: "2026-11-25T00:00:00Z" }, sample_video: { slot_state: "AVAILABLE", claimed_at: null, run_ref: null }, created_at: "2026-11-25T00:00:00Z" };
const plan: PlanRevision = { contract: "LessonPlanRevisionV1", occurrence_id: "occ-1", plan_revision_id: "plan-rev-2", revision_no: 2, state: "APPROVED", content_hash: hash, document_revision_ref: null, objectives: [], teacher_direction: "", safety_notes: null, lesson_version_ref: null, lesson_version_no: null, activities: [], created_at: "2026-11-25T00:00:00Z", approved_at: "2026-11-25T00:00:00Z", supersedes_revision_no: null };
type Slide = PresentationRevision["slides"][number];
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
const editorRoot = () => document.querySelector('[data-testid="editor-stage"]') as HTMLElement;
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


const editorReady = () => screen.findByTestId("editor-stage", {}, { timeout: 5000 });
/** Ruling: the context bar sits ABOVE the stage on screen, so it is also before it in tab order (reading order = visual order). */
const ids = ["editor-topbar", "editor-leftpanel", "editor-ctxbar", "editor-stage", "editor-filmstrip"];
const order = () => ids.map((id) => ({ id, el: screen.getByTestId(id) }));

describe("Teacher slides page polish", () => {
  it("tab order follows the layout: top bar, panel, context bar, stage, filmstrip; no positive tabindex anywhere", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide()]));
    page();
    await editorReady();
    const sequence = order();
    const probe = Array.from(document.querySelectorAll("[tabindex]")).filter((el) => Number(el.getAttribute("tabindex")) > 0);
    expect(probe).toEqual([]);
    for (let i = 1; i < sequence.length; i += 1) {
      const before = sequence[i - 1], after = sequence[i];
      expect(Boolean(before.el.compareDocumentPosition(after.el) & Node.DOCUMENT_POSITION_FOLLOWING), `${before.id} then ${after.id}`).toBe(true);
    }
  });

  it("/ moves focus to the panel search and opens the panel, but not while typing in a field", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide()]));
    page();
    await editorReady();
    fireEvent.keyDown(editorRoot(), { key: "/" });
    await waitFor(() => expect(document.activeElement).toBe(screen.getByTestId("editor-panel-search")));
    const search = screen.getByTestId("editor-panel-search") as HTMLInputElement;
    search.blur();
    fireEvent.keyDown(screen.getByRole("button", { name: /^Slide \d+:/, current: true }), { key: "F2" });
    const field = screen.getByLabelText("Tên slide") as HTMLInputElement;
    field.focus();
    const handled = fireEvent.keyDown(field, { key: "/" });
    expect(handled, "typing a slash in a field keeps its default").toBe(true);
    expect(document.activeElement).toBe(field);
  });

  it("shows no upsell, share, comment or AI-image wording anywhere on the page in any state", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide()]));
    page();
    await editorReady();
    const scan = (state: string) => expect(visibleLabels(document.body).match(KID_FORBIDDEN)?.[0], state).toBeUndefined();
    scan("nothing selected");
    for (const tab of ["elements", "uploads", "text", "lessons", "guide"]) {
      fireEvent.click(screen.getByTestId(`editor-leftpanel-tab-${tab}`));
      scan(`tab ${tab}`);
    }
    await act(async () => { (registry.props["hit:t1"].onClick as (e: unknown) => void)({ evt: { shiftKey: false } }); });
    scan("an element is selected");
  });

  it("a click-add is announced in the panel's live region", async () => {
    vi.spyOn(teacherPresentationApi, "get").mockResolvedValue(deck([freeSlide()]));
    page();
    await editorReady();
    fireEvent.click(screen.getByTestId("editor-leftpanel-tab-text"));
    fireEvent.click(screen.getByTestId("editor-library-item-text-box"));
    const region = screen.getByTestId("editor-panel-announcement");
    expect(region.getAttribute("aria-live")).toBe("polite");
    expect(region.textContent).toMatch(/^Đã thêm /);
  });
});
