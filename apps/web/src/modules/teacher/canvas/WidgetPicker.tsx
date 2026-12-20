import "./canvas-editor.css";
import { useEffect, useState } from "react";
import { teacherPresentationApi, type GuideSlideSubject } from "../../../shared/api/teacherPresentationApi";
import { BLOCK_LABELS } from "../../../shared/slides/slideBlocks";
import { newWidget } from "./canvasModel";
import type { CanvasElement, CanvasWidgetBlock } from "./canvasTypes";

const WIDGET_TYPES = new Set(["DRAW_STEPS", "QUESTIONS", "VOCAB", "CLIP", "PHOTO"]);
const AGES: { value: "3_4" | "5_6"; label: string }[] = [{ value: "3_4", label: "3–4 tuổi" }, { value: "5_6", label: "5–6 tuổi" }];

export interface WidgetPickerProps {
  occurrenceId: string;
  onPick: (element: CanvasElement) => void;
}

interface Option { key: string; slideTitle: string; block: CanvasWidgetBlock }

export function WidgetPicker({ occurrenceId, onPick }: WidgetPickerProps) {
  const [subjects, setSubjects] = useState<GuideSlideSubject[] | null>(null);
  const [age, setAge] = useState<"3_4" | "5_6">("3_4");
  const [subject, setSubject] = useState<string | null>(null);
  const [options, setOptions] = useState<Option[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    Promise.resolve().then(() => teacherPresentationApi.guideSlideSubjects(occurrenceId))
      .then((items) => { if (active) setSubjects(items); })
      .catch(() => { if (active) { setSubjects([]); setError("Chưa tải được học liệu. Hãy thử lại sau."); } });
    return () => { active = false; };
  }, [occurrenceId]);

  const load = (subjectId: string, ageGroup: "3_4" | "5_6") => {
    setSubject(subjectId); setOptions(null); setError(null);
    Promise.resolve().then(() => teacherPresentationApi.guideSlides(occurrenceId, subjectId, ageGroup)).then((set) => {
      const list: Option[] = [];
      set.slides.forEach((slide, s) => slide.blocks.forEach((block, b) => {
        if (WIDGET_TYPES.has(block.type)) list.push({ key: `${s}-${b}`, slideTitle: slide.title, block: block as CanvasWidgetBlock });
      }));
      setOptions(list);
    }).catch(() => { setOptions([]); setError("Chưa tải được học liệu của chủ đề này."); });
  };

  const pick = (option: Option) => {
    try { onPick(newWidget(option.block)); }
    catch (cause) { setError(cause instanceof Error && cause.message === "CANVAS_FULL" ? "Slide đã đủ 60 phần tử." : "Chưa thêm được học liệu."); }
  };

  return (
    <div className="sce-picker" aria-label="Thêm học liệu">
      <div role="group" aria-label="Độ tuổi">
        {AGES.map((item) => (
          <button key={item.value} type="button" aria-pressed={age === item.value} onClick={() => { setAge(item.value); if (subject) load(subject, item.value); }}>{item.label}</button>
        ))}
      </div>
      {!subjects && <p>Đang tải…</p>}
      {subjects && subjects.length === 0 && !error && <p>Chưa có học liệu nào.</p>}
      {subjects && subjects.map((item) => (
        <button key={item.subject_id} type="button" aria-pressed={subject === item.subject_id} onClick={() => load(item.subject_id, age)}>{item.name_vi}</button>
      ))}
      {subject && !options && <p>Đang tải…</p>}
      {options && options.length === 0 && !error && <p>Chủ đề này chưa có phần học liệu để thêm.</p>}
      {options && options.map((option) => (
        <button key={option.key} type="button" onClick={() => pick(option)}>{BLOCK_LABELS[option.block.type]} · {option.slideTitle}</button>
      ))}
      {error && <p role="alert">{error}</p>}
    </div>
  );
}
