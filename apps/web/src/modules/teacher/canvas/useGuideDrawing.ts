import { useEffect, useRef, useState } from "react";
import { teacherPresentationApi, type GuideSlideSet, type PresentationRevision } from "../../../shared/api/teacherPresentationApi";
import { newId, newText, type RotatedBox } from "./canvasModel";
import { CANVAS_FULL_NOTICE, MAX_ELEMENTS, canvasOf, type CanvasElement, type CanvasWidget, type CanvasWidgetBlock } from "./canvasTypes";
import { MAX_SLIDES } from "./slideDeckModel";

/*
 * The drawing guide on a slide: one "draw step by step" widget, dropped where the teacher lets it go, or one slide made
 * for it. The strokes are fetched first; nothing is written to the lesson until they are here, so one undo takes the
 * whole thing back and a failed load leaves nothing behind. The full set of guide slides is not added from here.
 * The activity widgets of the same guides (questions, new words, the model video) are added by the same rules.
 */

type Slide = PresentationRevision["slides"][number];
export type DrawingBox = Pick<RotatedBox, "x" | "y" | "w" | "h">;
type DrawSteps = Extract<CanvasWidgetBlock, { type: "DRAW_STEPS" }>;
interface Drawing { name: string; block: DrawSteps }
export type ActivityKind = "QUESTIONS" | "VOCAB" | "CLIP";
export const ACTIVITY_SIZE: Record<ActivityKind, { w: number; h: number }> = { QUESTIONS: { w: 640, h: 600 }, VOCAB: { w: 640, h: 600 }, CLIP: { w: 640, h: 360 } };
const ACTIVITY: Record<ActivityKind, { what: string; title: string; missing: string }> = {
  QUESTIONS: { what: "câu hỏi", title: "Câu hỏi", missing: "Chủ thể này chưa có câu hỏi." },
  VOCAB: { what: "từ mới", title: "Từ mới", missing: "Chủ thể này chưa có từ mới." },
  CLIP: { what: "video ngắn", title: "Video", missing: "Chủ thể này chưa có video ngắn." },
};
interface Words { missing: string; failed: string; saving: string }

/** The size of a dropped widget, and where the title and the widget of a slide made for one drawing sit. */
export const DRAWING_DROP = { w: 720, h: 400 };
const TITLE_BOX = { x: 64, y: 40, w: 1152, h: 88 };
export const DRAWING_SLIDE_BOX: DrawingBox = { x: 64, y: 148, w: 1152, h: 540 };

export const drawingWidget = (block: DrawSteps, box: DrawingBox): CanvasWidget => ({ id: newId(), type: "WIDGET", ...box, rotation: 0, block });

const NO_STEPS = "Chủ thể này chưa có hình vẽ từng bước.";
const FAILED = "Chưa tải được hình vẽ. Hãy thử lại.";
const SAVING = "Bài đang được lưu nên chưa thêm hình vẽ. Hãy thử lại.";
const DRAWING_WORDS: Words = { missing: NO_STEPS, failed: FAILED, saving: SAVING };
const activityWords = (kind: ActivityKind): Words => ({
  missing: ACTIVITY[kind].missing, failed: "Chưa tải được nội dung. Hãy thử lại.", saving: "Bài đang được lưu nên chưa thêm được. Hãy thử lại.",
});

const blockOf = (set: GuideSlideSet, kind: ActivityKind): CanvasWidgetBlock | undefined =>
  set.slides.flatMap((slide) => slide.blocks ?? []).find((item) => item.type === kind) as CanvasWidgetBlock | undefined;

function drawingOf(set: GuideSlideSet): Drawing {
  const block = set.slides.flatMap((slide) => slide.blocks ?? [])
    .find((item): item is DrawSteps => item.type === "DRAW_STEPS" && item.steps.length > 0);
  if (!block) throw new Error(NO_STEPS);
  return { name: set.name_vi, block };
}

const slideContent = ({ name, block }: Drawing): CanvasElement[] => [
  { ...newText(undefined, "heading"), ...TITLE_BOX, text: `Cùng vẽ ${name}`, font_size: 52, bold: true },
  drawingWidget(block, DRAWING_SLIDE_BOX),
];

const withElements = (slide: Slide, elements: CanvasElement[]): Slide => {
  const canvas = canvasOf(slide);
  return canvas
    ? { ...slide, blocks: slide.blocks?.map((block) => (block === canvas ? { ...canvas, elements } : block)) }
    : { ...slide, blocks: [{ type: "CANVAS", background: "#FFFFFF", elements }] };
};
/** A free slide with nothing on it: what is added fills it instead of going beside it. */
export const isEmptyFree = (slide: Slide) => slide.layout === "FREE" && !canvasOf(slide)?.elements.length;

export interface GuideDrawingOptions {
  occurrenceId: string;
  slides: readonly Slide[];
  selectedId: string;
  busy: boolean;
  /** One call is one undo step. */
  setSlides(next: (current: Slide[]) => Slide[]): void;
  selectSlide(slideId: string): void;
  onError(message: string | null): void;
  /** `what` is what was added, for the message; a drawing frame when left out. */
  onAdded(name: string, what?: string): void;
  deckFull?: string;
}

export function useGuideDrawing(options: GuideDrawingOptions) {
  const live = useRef(options);
  live.current = options;
  const cache = useRef(new Map<string, Promise<GuideSlideSet>>());
  const locked = useRef(false);
  const mounted = useRef(true);
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);
  const [loading, setLoading] = useState<string | null>(null);
  /** Where a dropped drawing will appear, while it is on its way. */
  const [pending, setPending] = useState<{ slideId: string; box: DrawingBox } | null>(null);

  const fetchSet = (subjectId: string) => {
    const { occurrenceId } = live.current;
    const key = `${occurrenceId}:${subjectId}`;
    let request = cache.current.get(key);
    if (!request) {
      // The age changes the questions of a guide, never its strokes.
      request = Promise.resolve().then(() => teacherPresentationApi.guideSlides(occurrenceId, subjectId, "3_4"));
      request.catch(() => cache.current.delete(key));
      cache.current.set(key, request);
    }
    return request;
  };

  const fetch = (subjectId: string) => fetchSet(subjectId).then(drawingOf);

  const run = async <Content,>(subjectId: string, load: () => Promise<Content>, words: Words, place: (content: Content) => void) => {
    const { occurrenceId, onError } = live.current;
    locked.current = true;
    onError(null);
    setLoading(subjectId);
    try {
      const content = await load();
      // Closed, or another lesson by now: nothing is written.
      if (!mounted.current || live.current.occurrenceId !== occurrenceId) return;
      if (live.current.busy) { onError(words.saving); return; }
      place(content);
    } catch (cause) {
      if (mounted.current) onError(cause instanceof Error && cause.message === words.missing ? words.missing : words.failed);
    } finally {
      locked.current = false;
      if (mounted.current) { setLoading(null); setPending(null); }
    }
  };

  /** A click: the empty free slide that is shown, or one new slide after the current one. */
  const pick = (subjectId: string) => {
    const { slides, selectedId, busy, onError, deckFull = "" } = live.current;
    const target = slides.find((slide) => slide.slide_id === selectedId);
    if (locked.current || busy || !target) return;
    if (!isEmptyFree(target) && slides.length >= MAX_SLIDES) { onError(deckFull || `Bài đã có đủ ${MAX_SLIDES} slide. Hãy xóa bớt trước khi thêm.`); return; }
    void run(subjectId, () => fetch(subjectId), DRAWING_WORDS, (drawing) => {
      const { slides: now, selectedId: shown, setSlides, selectSlide, onAdded } = live.current;
      const at = now.findIndex((slide) => slide.slide_id === selectedId);
      if (at < 0) return;
      const title = `Cùng vẽ ${drawing.name}`;
      if (isEmptyFree(now[at])) {
        const content = slideContent(drawing);
        setSlides((current) => current.map((slide) => (slide.slide_id === selectedId && isEmptyFree(slide)
          ? { ...withElements(slide, content), title: slide.title || title } : slide)));
      } else {
        if (now.length >= MAX_SLIDES) { live.current.onError(deckFull || `Bài đã có đủ ${MAX_SLIDES} slide. Hãy xóa bớt trước khi thêm.`); return; }
        const slide: Slide = {
          slide_id: `local-${newId()}`, position: now.length + 1, title, body_text: "", media: null, media_state: null,
          layout: "FREE", blocks: [{ type: "CANVAS", background: "#FFFFFF", elements: slideContent(drawing) }],
        };
        setSlides((current) => {
          const after = current.findIndex((item) => item.slide_id === selectedId);
          return after < 0 ? current : [...current.slice(0, after + 1), slide, ...current.slice(after + 1)];
        });
        if (shown === selectedId) selectSlide(slide.slide_id);
      }
      onAdded(drawing.name);
    });
  };

  /** One widget at `box` on that slide, over what is there. `title` names a slide that was blank and unnamed. */
  const place = (slideId: string, box: DrawingBox, block: CanvasWidgetBlock, name: string, what?: string, title?: string) => {
    const { slides, setSlides, onError, onAdded } = live.current;
    const target = slides.find((slide) => slide.slide_id === slideId);
    if (!target || target.layout !== "FREE") return;
    if ((canvasOf(target)?.elements.length ?? 0) >= MAX_ELEMENTS) { onError(CANVAS_FULL_NOTICE); return; }
    const widget: CanvasWidget = { id: newId(), type: "WIDGET", ...box, rotation: 0, block };
    setSlides((current) => current.map((slide) => (slide.slide_id === slideId && slide.layout === "FREE"
      ? { ...withElements(slide, [...(canvasOf(slide)?.elements ?? []), widget]), ...(title && !slide.title && isEmptyFree(slide) ? { title } : {}) } : slide)));
    onAdded(name, what);
  };

  /** A drop: the drawing where it was let go. */
  const drop = (subjectId: string, slideId: string, box: DrawingBox) => {
    if (locked.current || live.current.busy) return;
    setPending({ slideId, box });
    void run(subjectId, () => fetch(subjectId), DRAWING_WORDS, (drawing) => place(slideId, box, drawing.block, drawing.name));
  };

  /** A click or a drop of one activity of a subject. */
  const dropActivity = (kind: ActivityKind, subjectId: string, slideId: string, box: DrawingBox) => {
    if (locked.current || live.current.busy) return;
    setPending({ slideId, box });
    const load = () => fetchSet(subjectId).then((set) => {
      const block = blockOf(set, kind);
      if (!block) throw new Error(ACTIVITY[kind].missing);
      return { name: set.name_vi, block };
    });
    void run(subjectId, load, activityWords(kind), ({ name, block }) => place(slideId, box, block, name, ACTIVITY[kind].what, `${ACTIVITY[kind].title}: ${name}`));
  };

  const hasActivity = (kind: ActivityKind, subjectId: string) => fetchSet(subjectId).then((set) => blockOf(set, kind) !== undefined);

  const preload = (subjectId: string) => { fetch(subjectId).catch(() => undefined); };

  return { loading, pending, pick, drop, preload, dropActivity, hasActivity };
}
