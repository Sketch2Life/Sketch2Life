import { act, cleanup, renderHook } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { teacherPresentationApi, type PresentationRevision } from "../../../../shared/api/teacherPresentationApi";
import { canvasOf, CANVAS_FULL_NOTICE, type CanvasElement } from "../canvasTypes";
import { useGuideDrawing } from "../useGuideDrawing";

type Slide = PresentationRevision["slides"][number];
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

const steps = [{ text: "Vẽ đầu", strokes: [[[0, 0], [10, 10]]] }];
const drawing = { subject_id: "cat", name_vi: "mèo", age_group: "3_4", slides: [
  { title: "Cùng vẽ mèo", body_text: "", layout: "DRAW_STEPS", blocks: [{ type: "DRAW_STEPS", steps }], notes: "" },
] } as never;
const shape = (id: string): CanvasElement => ({ id, type: "SHAPE", x: 0, y: 0, w: 10, h: 10, rotation: 0, shape: "RECT", fill: "#000000", stroke: "none", stroke_width: 0, radius: 0 });
const free = (id: string, elements: CanvasElement[] = []): Slide => ({ slide_id: id, position: 1, title: "", body_text: "", media: null, media_state: null, layout: "FREE", blocks: [{ type: "CANVAS", background: "#FFF4CC", elements }] });
const box = { x: 40, y: 50, w: 720, h: 400 };

/** The hook over a deck that lives here; `promise` settles when the test says so. */
function mount(initial: Slide[], options: { selected?: string; busy?: boolean } = {}) {
  let release!: (value: never) => void;
  let fail!: (cause: unknown) => void;
  const fetch = vi.spyOn(teacherPresentationApi, "guideSlides").mockImplementation(() => new Promise((ok, no) => { release = ok; fail = no; }));
  const state = { slides: initial, selected: options.selected ?? initial[0].slide_id, busy: options.busy ?? false, writes: 0 };
  const onError = vi.fn(), onAdded = vi.fn();
  const view = renderHook(() => useGuideDrawing({
    occurrenceId: "occ-1", slides: state.slides, selectedId: state.selected, busy: state.busy,
    setSlides: (next) => { state.writes += 1; state.slides = next(state.slides); },
    selectSlide: (id) => { state.selected = id; }, onError, onAdded,
  }));
  const settle = async (value: unknown = drawing) => { await act(async () => { release(value as never); }); };
  const refuse = async () => { await act(async () => { fail(new Error("offline")); }); };
  const run = async (work: () => void) => { await act(async () => { work(); }); };
  return { view, state, fetch, settle, refuse, run, onError, onAdded };
}
const elements = (slide: Slide) => canvasOf(slide)!.elements;

it("click on an empty free slide fills it with a title and one drawing, keeping its background", async () => {
  const t = mount([free("a")]);
  await t.run(() => t.view.result.current.pick("cat"));
  expect(t.view.result.current.loading).toBe("cat");
  await t.settle();
  expect(t.state.writes).toBe(1);
  expect(t.state.slides).toHaveLength(1);
  expect(t.state.slides[0].title).toBe("Cùng vẽ mèo");
  expect(canvasOf(t.state.slides[0])!.background).toBe("#FFF4CC");
  expect(elements(t.state.slides[0])).toMatchObject([
    { type: "TEXT", text: "Cùng vẽ mèo", x: 64, y: 40, w: 1152, h: 88, font_size: 52 },
    { type: "WIDGET", x: 64, y: 148, w: 1152, h: 540, block: { type: "DRAW_STEPS", steps } },
  ]);
  expect(t.view.result.current.loading).toBeNull();
});

it("click on a slide that has content adds one slide right after it and picks it, however often it is clicked", async () => {
  const t = mount([free("a", [shape("s")]), free("b")]);
  await t.run(() => { t.view.result.current.pick("cat"); t.view.result.current.pick("cat"); });
  await t.run(() => t.view.result.current.pick("cat"));
  await t.settle();
  expect(t.fetch).toHaveBeenCalledTimes(1);
  expect(t.state.slides.map((slide) => slide.slide_id.startsWith("local-"))).toEqual([false, true, false]);
  expect(t.state.selected).toBe(t.state.slides[1].slide_id);
  expect(elements(t.state.slides[0])).toHaveLength(1);
});

it("refuses a 101st slide", async () => {
  const t = mount(Array.from({ length: 100 }, (_, i) => free(`s${i}`, [shape("s")])));
  await t.run(() => t.view.result.current.pick("cat"));
  expect(t.fetch).not.toHaveBeenCalled();
  expect(t.onError).toHaveBeenLastCalledWith(expect.stringContaining("100 slide"));
});

it("a failed load leaves nothing behind, says so, and the next try asks again", async () => {
  const t = mount([free("a")]);
  await t.run(() => t.view.result.current.drop("cat", "a", box));
  expect(t.view.result.current.pending).toEqual({ slideId: "a", box });
  await t.refuse();
  expect(t.state.writes).toBe(0);
  expect(t.view.result.current.pending).toBeNull();
  expect(t.onError).toHaveBeenLastCalledWith("Chưa tải được hình vẽ. Hãy thử lại.");
  await t.run(() => t.view.result.current.pick("cat"));
  await t.settle();
  expect(t.fetch).toHaveBeenCalledTimes(2);
  expect(t.state.writes).toBe(1);
});

it("says so when the subject has no drawing steps", async () => {
  const t = mount([free("a")]);
  await t.run(() => t.view.result.current.pick("cat"));
  await t.settle({ subject_id: "cat", name_vi: "mèo", age_group: "3_4", slides: [{ title: "Ôn lại", body_text: "", layout: "TEXT", blocks: [], notes: "" }] });
  expect(t.state.writes).toBe(0);
  expect(t.onError).toHaveBeenLastCalledWith("Chủ thể này chưa có hình vẽ từng bước.");
});

it("a drop adds one widget at its place over what is there, and a preload is reused", async () => {
  const t = mount([free("a", [shape("s")])]);
  await t.run(() => t.view.result.current.preload("cat"));
  await t.run(() => t.view.result.current.drop("cat", "a", box));
  await t.settle();
  expect(t.fetch).toHaveBeenCalledTimes(1);
  expect(elements(t.state.slides[0])).toMatchObject([{ id: "s", x: 0 }, { type: "WIDGET", ...box }]);
});

it.each([
  ["was deleted", (slides: Slide[]) => slides.filter((slide) => slide.slide_id !== "a")],
  ["is no longer a free slide", (slides: Slide[]) => slides.map((slide) => slide.slide_id === "a" ? { ...slide, layout: "TEXT" as const, blocks: [] } : slide)],
])("writes nothing when the slide %s while loading", async (_case, change) => {
  const t = mount([free("a"), free("b")]);
  await t.run(() => t.view.result.current.drop("cat", "a", box));
  t.state.slides = change(t.state.slides);
  t.view.rerender();
  await t.settle();
  expect(t.state.writes).toBe(0);
});

it("still writes to the slide it was dropped on when another slide is picked meanwhile", async () => {
  const t = mount([free("a"), free("b")]);
  await t.run(() => t.view.result.current.drop("cat", "a", box));
  t.state.selected = "b";
  t.view.rerender();
  await t.settle();
  expect(elements(t.state.slides[0])).toHaveLength(1);
  expect(elements(t.state.slides[1])).toHaveLength(0);
  expect(t.state.selected).toBe("b");
});

it("writes nothing after the editor closed, while the lesson is saving, or onto a full slide", async () => {
  const closed = mount([free("a")]);
  await closed.run(() => closed.view.result.current.pick("cat"));
  closed.view.unmount();
  await closed.settle();
  expect(closed.state.writes).toBe(0);

  const saving = mount([free("a")]);
  await saving.run(() => saving.view.result.current.pick("cat"));
  saving.state.busy = true;
  saving.view.rerender();
  await saving.settle();
  expect(saving.state.writes).toBe(0);
  expect(saving.onError).toHaveBeenLastCalledWith(expect.stringContaining("đang được lưu"));

  const full = mount([free("a", Array.from({ length: 60 }, (_, i) => shape(`s${i}`)))]);
  await full.run(() => full.view.result.current.drop("cat", "a", box));
  await full.settle();
  expect(full.state.writes).toBe(0);
  expect(full.onError).toHaveBeenLastCalledWith(CANVAS_FULL_NOTICE);
});
