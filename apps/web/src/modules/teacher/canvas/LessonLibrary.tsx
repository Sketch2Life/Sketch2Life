import "./editor-chrome.css";
import { slideCardDragProps } from "./libraryDrag";
import { useEffect, useId, useMemo, useRef, useState } from "react";
import { ArrowLeft } from "lucide-react";
import { canvasRevisionKey, useSlideThumbnail } from "./useSlideThumbnail";
import { deckSlideName } from "./deckInsert";
import { READY_LESSONS } from "./readyLessons";
import { HoverPreview } from "./HoverPreview";
import { HorizontalShelf } from "./panel/HorizontalShelf";
import { matchesPanelSearch } from "./panel/usePanelSearch";
import type { CanvasBlock } from "./canvasTypes";

type Lesson = (typeof READY_LESSONS)[number];
export interface LessonPick { slides: CanvasBlock[]; notes: string[]; afterId: string | null; lessonId: string }
export interface LessonLibraryProps {
  externalQuery?: string;
  afterSlide?: { id: string; number: number };
  onPick: (pick: LessonPick) => string | null;
  disabled?: boolean;
  hidden?: boolean;
  /** The shelf wants the whole panel (all cards, or one lesson opened). */
  onAlone?(alone: boolean): void;
}

export function LessonSnapshot({ slide, id }: { slide: CanvasBlock; id: string }) {
  const url = useSlideThumbnail(slide, "", canvasRevisionKey(id, slide));
  return (
    <div className="ed-library-preview" aria-hidden="true" style={{ backgroundColor: slide.background }}>
      {url && <img data-testid="editor-lesson-thumbnail" className="ed-library-snap" src={url} alt="" />}
    </div>
  );
}

export function LessonLibrary({ afterSlide, onPick, disabled = false, externalQuery = "", hidden, onAlone }: LessonLibraryProps) {
  const [atEnd, setAtEnd] = useState(false);
  const [active, setActive] = useState<Lesson | null>(null);
  const [selected, setSelected] = useState<number[]>([]);
  const [error, setError] = useState<string | null>(null);
  const positionName = useId();
  const back = useRef<HTMLButtonElement>(null);

  const previews = useMemo(() => READY_LESSONS.map((lesson) => ({ lesson, slides: lesson.build() })), []);
  const visible = previews.filter(({ lesson }) => matchesPanelSearch(lesson.title, externalQuery));
  const activeSlides = previews.find(({ lesson }) => active?.id === lesson.id)?.slides;

  useEffect(() => {
    if (active) back.current?.focus({ preventScroll: true });
  }, [active]);

  const open = (lesson: Lesson | null) => {
    setError(null);
    setSelected([]);
    setActive(lesson);
    onAlone?.(lesson !== null);
  };
  const pick = (lesson: Lesson, indices?: number[]) => {
    if (disabled) return;
    // In the order of the lesson, whatever the order of the ticks.
    const wanted = (_: unknown, index: number) => indices === undefined || indices.includes(index);
    setError(onPick({ slides: lesson.build().filter(wanted), notes: lesson.notes.filter(wanted), afterId: atEnd ? null : afterSlide?.id ?? null, lessonId: lesson.id }));
  };

  return (
    <div data-testid="editor-lesson-library" className="ed-library--embedded" hidden={hidden}>
      {error && <div className="ed-float-note"><p className="ed-library-error" role="alert">{error}</p></div>}
      {active && activeSlides ? <section aria-label={active.title} className="ed-detail">
        <button ref={back} type="button" className="ed-library-back" onClick={() => open(null)}><ArrowLeft size={16} aria-hidden="true" />Quay lại</button>
        <h3>{active.title}</h3>
        <p className="ed-library-meta"><span>{active.ageHint}</span> <span>{active.slideCount} slide</span></p>
        <p>{active.summary}</p>
        {afterSlide && <fieldset className="ed-library-placement">
          <legend>Thêm vào</legend>
          <label><input type="radio" name={positionName} checked={!atEnd} onChange={() => setAtEnd(false)} /> Sau slide {afterSlide.number}</label>
          <label><input type="radio" name={positionName} checked={atEnd} onChange={() => setAtEnd(true)} /> Cuối bài</label>
        </fieldset>}
        <button type="button" className="ed-library-primary" disabled={disabled} onClick={() => pick(active)}>Dùng cả bài ({activeSlides.length} slide)</button>
        <fieldset className="ed-library-picker">
          <legend>Chọn slide của bài {active.title}</legend>
          <div className="ed-library-grid">
            {activeSlides.map((slide, index) => (
              <label key={index} className="ed-library-card ed-library-tile">
                <LessonSnapshot slide={slide} id={`${active.id}-${index}`} />
                <span><input type="checkbox" checked={selected.includes(index)} onChange={(event) => setSelected(event.target.checked ? [...selected, index] : selected.filter((value) => value !== index))} /> {index + 1}. {deckSlideName(slide)}</span>
              </label>
            ))}
          </div>
        </fieldset>
        {selected.length > 0 && <footer className="ed-library-footer"><button type="button" className="ed-library-primary" disabled={disabled} onClick={() => pick(active, selected)}>Thêm {selected.length} slide đã chọn</button></footer>}
      </section> : visible.length > 0 && <HorizontalShelf title="Bài mẫu" onAllChange={onAlone}>
        {visible.map(({ lesson, slides }) => (
          <HoverPreview data-testid="editor-lesson-card" className="ed-shelf__card" key={lesson.id} aria-label={lesson.title}
            preview={() => ({
              name: lesson.title, meta: `${lesson.ageHint} · ${lesson.slideCount} slide`, hint: lesson.summary,
              shots: slides.map((canvas, index) => ({ key: `lesson:${lesson.id}:${index}`, canvas })),
            })}
            {...slideCardDragProps(() => ({ kind: "LESSON", pick: { slides: lesson.build(), notes: lesson.notes.slice(), afterId: null, lessonId: lesson.id } }), disabled)}>
            <button type="button" aria-label={`Xem bài: ${lesson.title}`} onClick={() => open(lesson)}>
              <LessonSnapshot slide={slides[0]} id={lesson.id} />
              <span>{lesson.title}</span>
            </button>
          </HoverPreview>
        ))}
      </HorizontalShelf>}
    </div>
  );
}
