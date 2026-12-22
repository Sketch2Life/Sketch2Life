import { useEffect, useMemo, useRef, useState } from "react";
import { ArrowLeft } from "lucide-react";
import { teacherPresentationApi, type GuideSlideSet, type GuideSlideSubject } from "../../../../shared/api/teacherPresentationApi";
import { usePhotoUrls } from "../../../../shared/guides/usePhotoUrls";
import { blocksToCanvas } from "../blocksToCanvas";
import { HoverPreview } from "../HoverPreview";
import { LessonSnapshot } from "../LessonLibrary";
import { HorizontalShelf } from "./HorizontalShelf";
import { matchesPanelSearch } from "./usePanelSearch";

export type GuideAge = "3_4" | "5_6";
export type GuidePlan = { kind: "checking" } | { kind: "add" } | { kind: "replace"; name: string; count: number };
export interface GuideSets {
  occurrenceId: string;
  subjects: GuideSlideSubject[];
  busy: boolean;
  /** What "the whole set" of this subject would do to the lesson. */
  plan(subjectId: string): GuidePlan;
  addAll(subjectId: string, age: GuideAge): void;
  /** The chosen slides of one set, after the current slide; returns why not, else null. */
  addSlides(slides: GuideSlideSet["slides"]): string | null;
}

/** "Bài vẽ theo chủ thể": one picture per subject; opening one shows its slides, to use all or some. */
export function GuideSetShelf({ sets, query, hidden, onAlone }: { sets: GuideSets; query: string; hidden?: boolean; onAlone(alone: boolean): void }) {
  const urls = usePhotoUrls();
  const [active, setActive] = useState<GuideSlideSubject | null>(null);
  const shown = sets.subjects.filter((subject) => matchesPanelSearch(subject.name_vi, query));
  const ids = sets.subjects.map((subject) => subject.subject_id).join();
  useEffect(() => { for (const subject of sets.subjects) urls.want(`ill_${subject.subject_id}`); }, [ids]); // eslint-disable-line react-hooks/exhaustive-deps
  const open = (subject: GuideSlideSubject | null) => { setActive(subject); onAlone(subject !== null); };
  return (
    <div hidden={hidden}>
      {active ? <GuideSetDetail subject={active} sets={sets} onBack={() => open(null)} /> : shown.length > 0 &&
        <HorizontalShelf title="Bài vẽ theo chủ thể" onAllChange={onAlone}>
          {shown.map((subject) => {
            const src = urls.urlOf(`ill_${subject.subject_id}`) ?? undefined;
            return (
              <HoverPreview key={subject.subject_id} className="ed-shelf__card" preview={() => ({ name: subject.name_vi, hint: "Bấm để xem các slide", shots: [{ src }] })}>
                <button type="button" aria-label={`Bài vẽ ${subject.name_vi}`} onClick={() => open(subject)}>
                  <span className="ed-shelf__picture">{src && <img src={src} alt="" draggable={false} />}</span>
                  <span>{subject.name_vi}</span>
                </button>
              </HoverPreview>
            );
          })}
        </HorizontalShelf>}
    </div>
  );
}

function GuideSetDetail({ subject, sets, onBack }: { subject: GuideSlideSubject; sets: GuideSets; onBack(): void }) {
  const [age, setAge] = useState<GuideAge>("3_4");
  const [loaded, setLoaded] = useState<{ age: GuideAge; set: GuideSlideSet } | null>(null);
  const [failed, setFailed] = useState(false);
  const [retry, setRetry] = useState(0);
  const [selected, setSelected] = useState<number[]>([]);
  const [error, setError] = useState<string | null>(null);
  const back = useRef<HTMLButtonElement>(null);
  useEffect(() => { back.current?.focus({ preventScroll: true }); }, []);
  useEffect(() => {
    let live = true;
    setFailed(false); setLoaded(null); setSelected([]); setError(null);
    Promise.resolve().then(() => teacherPresentationApi.guideSlides(sets.occurrenceId, subject.subject_id, age))
      .then((set) => { if (live) setLoaded({ age, set }); }, () => { if (live) setFailed(true); });
    return () => { live = false; };
  }, [sets.occurrenceId, subject.subject_id, age, retry]);
  const slides = loaded?.age === age ? loaded.set.slides : null;
  const canvases = useMemo(() => slides?.map((slide) => blocksToCanvas(slide)) ?? [], [slides]);
  const plan = sets.plan(subject.subject_id);
  return (
    <section aria-label={`Bài vẽ ${subject.name_vi}`} className="ed-detail">
      <button ref={back} type="button" className="ed-library-back" onClick={onBack}><ArrowLeft size={16} aria-hidden="true" />Quay lại</button>
      <h3>Bài vẽ {subject.name_vi}</h3>
      <label className="ed-detail__age">Tuổi <select value={age} onChange={(event) => setAge(event.target.value as GuideAge)}>
        <option value="3_4">3–4 tuổi</option><option value="5_6">5–6 tuổi</option>
      </select></label>
      {failed && <p role="alert" className="ed-library-error">Chưa tải được. <button type="button" onClick={() => setRetry((value) => value + 1)}>Thử lại</button></p>}
      {!slides && !failed && <p role="status">Đang tải…</p>}
      {error && <div className="ed-float-note"><p role="alert" className="ed-library-error">{error}</p></div>}
      {slides && <>
        <div className="ed-detail__plan">
          {plan.kind === "checking" && <p role="status">Đang kiểm tra bài…</p>}
          {plan.kind === "add" && <p>Thêm {slides.length} slide sau slide đang chọn.</p>}
          {plan.kind === "replace" && <p data-tone="warning" className="ed-detail__replace">Thay bộ vẽ {plan.name} đang có ({plan.count} slide) bằng {slides.length} slide mới. Chỗ đã sửa trong bộ đó sẽ mất.</p>}
        </div>
        <button type="button" className="ed-library-primary" disabled={sets.busy || plan.kind === "checking"} onClick={() => sets.addAll(subject.subject_id, age)}>Dùng cả bài ({slides.length} slide)</button>
        <fieldset className="ed-library-picker">
          <legend>Hoặc chọn từng slide</legend>
          <div className="ed-library-grid">
            {slides.map((slide, index) => (
              <label key={index} className="ed-library-card ed-library-tile">
                <LessonSnapshot slide={canvases[index]} id={`guide:${subject.subject_id}:${age}:${index}`} />
                <span><input type="checkbox" checked={selected.includes(index)} onChange={(event) => setSelected(event.target.checked ? [...selected, index] : selected.filter((value) => value !== index))} /> {slide.title}</span>
              </label>
            ))}
          </div>
        </fieldset>
        {selected.length > 0 && <footer className="ed-library-footer"><button type="button" className="ed-library-primary" disabled={sets.busy}
          onClick={() => { const refusal = sets.addSlides(slides.filter((_, index) => selected.includes(index))); setError(refusal); if (!refusal) setSelected([]); }}>Thêm {selected.length} slide đã chọn</button></footer>}
      </>}
    </section>
  );
}
