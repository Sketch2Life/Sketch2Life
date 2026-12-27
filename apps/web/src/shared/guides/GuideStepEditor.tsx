import { useEffect, useMemo, useRef, useState, type CSSProperties, type PointerEvent } from "react";
import { ArrowDown, ArrowUp, ChevronLeft, ChevronRight, Trash2, Plus, Upload, Volume2 } from "lucide-react";
import { Button, FormField } from "../ui";
import type { Box, GuideDoc, Learning, LearningStep, Mark, TextKey, VideoLink } from "./guideApi";
import { guideApi } from "./guideApi";
import {
  MAX_MARKS, MAX_NOTE, MAX_VIDEOS, TEXT_LIMITS, boxFromDrag, isUsableBox, isWholeDrawing, markProblem, moveToCloseup, pointInPhoto,
  resetStep, setCloseup, setMarks, setPhoto, setText, setVideos, spokenOrder, videoProblem,
} from "./guideEditorLogic";
import { RING_COLORS, RING_NAMES, RING_ORDER, ringColor } from "./guideRings";
import { usePhotoUrls } from "./usePhotoUrls";
import { SECTIONS } from "./guideSections";
import type { LiveVoice } from "./useLiveVoice";

const TEXT_FIELDS: { key: TextKey; label: string; long?: boolean; purpose?: string }[] = [
  { key: "term_vi", label: "Tên bộ phận", purpose: "Hiện to trên bài học cho bé." },
  { key: "callout_vi", label: "Chú thích ngắn", purpose: "Một dòng dưới tên bộ phận." },
  ...SECTIONS.map(({ key, label, purpose }) => ({ key, label, long: true, purpose })),
];

const asPercent = (box: Box) => ({ left: `${box.x * 100}%`, top: `${box.y * 100}%`, width: `${box.w * 100}%`, height: `${box.h * 100}%` });
const errorText = (cause: unknown) => (cause instanceof Error ? cause.message : "Có lỗi xảy ra. Hãy thử lại.");
const builtinText = (step: LearningStep, key: TextKey) => (key === "term_vi" || key === "callout_vi" ? step[key] : (step.knowledge[key] ?? ""));

interface Props {
  builtin: Learning;
  live?: LiveVoice;
  draft: GuideDoc;
  stepIndex: number;
  onStep: (index: number) => void;
  onChange: (next: GuideDoc) => void;
  onError: (text: string) => void;
  busy: boolean;
}

/** One drawing step of a guide: the whole drawing with the circles that say where the part is, the close-up, the texts and the linked videos. */
export function GuideStepEditor({ builtin, live, draft, stepIndex, onStep, onChange, onError, busy }: Props) {
  const [selected, setSelected] = useState<number | null>(null);
  const [working, setWorking] = useState(false);
  const [focusName, setFocusName] = useState(false);
  const nameRef = useRef<HTMLInputElement>(null);
  const { urlOf, want } = usePhotoUrls();

  const step = builtin.steps.find((item) => item.step_index === stepIndex);
  const draftStep = draft.steps.find((item) => item.step_index === stepIndex);
  const wholeId = `ill_${draft.subject_id}`;
  const legacy = draftStep?.photo && !isWholeDrawing(draftStep.photo.photo_id) ? draftStep.photo : undefined;
  const marks: Mark[] = draftStep?.photo && !legacy ? draftStep.photo.marks : step?.photo && isWholeDrawing(step.photo.photo_id) ? step.photo.marks : [];
  const videos: VideoLink[] = draftStep?.videos ?? [];
  const closeupId = draftStep?.closeup?.photo_id ?? step?.closeup?.photo_id ?? null;
  const ringsEdited = !!draftStep?.photo && !legacy;
  const usesUpload = !!closeupId && closeupId.startsWith("up_");

  useEffect(() => { want(wholeId); want(closeupId); }, [wholeId, closeupId, want]);
  useEffect(() => { if (focusName && nameRef.current) { nameRef.current.focus(); nameRef.current.select(); setFocusName(false); } }, [focusName, selected]);

  const writeMarks = (nextMarks: Mark[]) => onChange(setMarks(draft, stepIndex, wholeId, nextMarks));

  // Drawing: press, drag, release. A ring is added only if it is big enough to see.
  const stage = useRef<HTMLDivElement>(null);
  const [drag, setDrag] = useState<{ from: { x: number; y: number }; to: { x: number; y: number } } | null>(null);
  const at = (event: PointerEvent) => pointInPhoto(event.clientX, event.clientY, stage.current!.getBoundingClientRect());
  const onDown = (event: PointerEvent<HTMLDivElement>) => {
    event.currentTarget.setPointerCapture(event.pointerId);
    const point = at(event); setDrag({ from: point, to: point });
  };
  const onMove = (event: PointerEvent<HTMLDivElement>) => { if (drag) setDrag({ ...drag, to: at(event) }); };
  const onUp = () => {
    if (!drag) return;
    const box = boxFromDrag(drag.from, drag.to); setDrag(null);
    if (!isUsableBox(box)) return;
    if (marks.length >= MAX_MARKS) { onError(`Tối đa ${MAX_MARKS} vòng cho một hình.`); return; }
    writeMarks([...marks, { ...box, label: `Vòng ${marks.length + 1}`, note: "" }]);
    setSelected(marks.length); setFocusName(true);
  };

  const patchMark = (index: number, patch: Partial<Mark>) => writeMarks(marks.map((mark, i) => (i === index ? { ...mark, ...patch } : mark)));
  const removeMark = (index: number) => { writeMarks(marks.filter((_, i) => i !== index)); setSelected(null); };
  const moveMark = (index: number, by: -1 | 1) => {
    const target = index + by;
    if (target < 0 || target >= marks.length) return;
    const next = [...marks]; [next[index], next[target]] = [next[target], next[index]];
    writeMarks(next); setSelected(target);
  };
  const patchVideo = (index: number, patch: Partial<VideoLink>) => onChange(setVideos(draft, stepIndex, videos.map((video, i) => (i === index ? { ...video, ...patch } : video))));

  const sendPhoto = async (file: File | undefined) => {
    if (!file) return;
    setWorking(true);
    try {
      const done = await guideApi.upload(file);
      onChange(setCloseup({ ...draft, uploads: { ...draft.uploads, [done.photo_id]: done.meta } }, stepIndex, done.photo_id));
    } catch (cause) { onError(errorText(cause)); }
    finally { setWorking(false); }
  };

  const spoken = useMemo(() => spokenOrder(marks), [marks]);
  const wholeSrc = urlOf(wholeId);
  const closeupSrc = urlOf(closeupId);
  if (!step) return null;

  const pick = (index: number) => { onStep(index); setSelected(null); };
  const stepNos = builtin.steps.map((item) => item.step_index);
  const at0 = stepNos.indexOf(stepIndex);
  const edited = (index: number) => draft.steps.some((entry) => entry.step_index === index);
  const chosen = selected !== null ? marks[selected] : undefined;
  const chosenProblem = chosen ? markProblem(chosen) : null;

  return (
    <>
      <nav className="gs-stepper" aria-label="Các bước vẽ">
        <div className="gs-stepper-now">
          <Button size="sm" variant="ghost" aria-label="Bước trước" disabled={at0 <= 0} onClick={() => pick(stepNos[at0 - 1])}><ChevronLeft size={18} aria-hidden="true" /></Button>
          <div className="gs-stepper-title" aria-live="polite">
            <small>Bước {at0 + 1}/{stepNos.length}</small>
            <strong>{step.term_vi}</strong>
          </div>
          <Button size="sm" variant="ghost" aria-label="Bước sau" disabled={at0 >= stepNos.length - 1} onClick={() => pick(stepNos[at0 + 1])}><ChevronRight size={18} aria-hidden="true" /></Button>
        </div>
        <div className="gs-pills">
          {builtin.steps.map((item) => (
            <button key={item.step_index} type="button" title={item.term_vi} aria-label={`Bước ${item.step_index}: ${item.term_vi}${edited(item.step_index) ? " (đã sửa)" : ""}`}
              aria-current={item.step_index === stepIndex ? "step" : undefined}
              className={`gs-pill${item.step_index === stepIndex ? " is-on" : ""}${edited(item.step_index) ? " is-edited" : ""}`} onClick={() => pick(item.step_index)}>{item.step_index}</button>
          ))}
        </div>
      </nav>

      <div className="gs-editor">
            <section className="gs-card gs-hero gs-where" aria-label="Vị trí trên hình gốc">
          <header>
            <h3>Bộ phận nằm ở đâu trên hình?</h3>
            {ringsEdited && <Button size="sm" variant="ghost" onClick={() => { onChange(setPhoto(draft, stepIndex, undefined)); setSelected(null); }}>Về vòng mặc định</Button>}
          </header>
          <div className="gs-body">
            {legacy ? (
              <div className="gs-legacy">
                <p>Bước này dùng cách cũ: vòng khoanh nằm trên ảnh của bộ phận. Cách mới khoanh trên hình gốc để bé thấy bộ phận ở đâu, còn ảnh này thành ảnh nhìn gần.</p>
                <div><Button variant="primary" onClick={() => onChange(moveToCloseup(draft, stepIndex))}>Chuyển sang cách mới</Button></div>
              </div>
            ) : (
              <>
                <p className="gs-note">Kéo trên hình để thêm một vòng quanh bộ phận. Bé thấy các vòng này trên hình gốc nhỏ bên cạnh ảnh nhìn gần.</p>
                <div className="gs-stage" ref={stage} style={{ aspectRatio: "1", "--aspect": 1 } as CSSProperties} onPointerDown={onDown} onPointerMove={onMove} onPointerUp={onUp}>
                  {wholeSrc ? <img src={wholeSrc} alt="" draggable={false} /> : <p className="gs-loading">Đang tải…</p>}
                  {marks.map((mark, index) => (
                    <div key={index} className={`gs-box gs-ring${selected === index ? " is-selected" : ""}`} style={{ ...asPercent(mark), borderColor: ringColor(mark, marks), borderRadius: "50%", ...(selected === index ? { boxShadow: `0 0 0 3px ${ringColor(mark, marks)}55` } : {}) }}
                      onPointerDown={(event) => { event.stopPropagation(); setSelected(index); }}>
                      <span style={{ background: ringColor(mark, marks), color: "#fff" }}>{selected === index ? `${index + 1}. ${mark.label}` : index + 1}</span>
                    </div>
                  ))}
                  {drag && <div className="gs-box gs-ring gs-drawing" style={{ ...asPercent(boxFromDrag(drag.from, drag.to)), borderRadius: "50%" }} />}
                </div>

                <div className="gs-marks" role="group" aria-label={`Các vòng (${marks.length}/${MAX_MARKS})`}>
                  {marks.map((mark, index) => (
                    <button key={index} type="button" aria-pressed={selected === index} className={`gs-mchip${selected === index ? " is-on" : ""}${markProblem(mark) ? " has-problem" : ""}`} onClick={() => setSelected(selected === index ? null : index)}>
                      <b>{index + 1}</b>{mark.label || "Chưa đặt tên"}
                    </button>
                  ))}
                  {marks.length === 0 && <span className="gs-note">Chưa có vòng. Kéo trên hình để khoanh bộ phận.</span>}
                  {marks.length > 0 && !chosen && <span className="gs-note">Chọn một vòng để sửa tên, màu và lời đọc.</span>}
                </div>

                {chosen && selected !== null && (
                  <div className="gs-part is-selected gs-inline">
                    <div className="gs-part-head">
                      <FormField label={`Tên vòng ${selected + 1}`}><input ref={nameRef} className="cozy-input" value={chosen.label} maxLength={40} onChange={(event) => patchMark(selected, { label: event.target.value })} /></FormField>
                      <div className="gs-row">
                        <Button size="sm" variant="ghost" aria-label={`Đọc ${selected + 1} sớm hơn`} disabled={selected === 0} onClick={() => moveMark(selected, -1)}><ArrowUp size={16} aria-hidden="true" /></Button>
                        <Button size="sm" variant="ghost" aria-label={`Đọc ${selected + 1} muộn hơn`} disabled={selected === marks.length - 1} onClick={() => moveMark(selected, 1)}><ArrowDown size={16} aria-hidden="true" /></Button>
                        <Button size="sm" variant="ghost" aria-label={`Xóa ${selected + 1}`} onClick={() => removeMark(selected)}><Trash2 size={16} aria-hidden="true" /></Button>
                      </div>
                    </div>
                    <div className="gs-colors" role="radiogroup" aria-label="Màu vòng">
                      {RING_ORDER.map((name) => (
                        <button key={name} type="button" role="radio" aria-checked={ringColor(chosen, marks) === RING_COLORS[name]} title={RING_NAMES[name]} aria-label={RING_NAMES[name]}
                          className={`gs-swatch${ringColor(chosen, marks) === RING_COLORS[name] ? " is-on" : ""}`} style={{ background: RING_COLORS[name] }}
                          onClick={() => patchMark(selected, { color: name })} />
                      ))}
                    </div>
                    <FormField label={<>Lời đọc <small>{chosen.note.length}/{MAX_NOTE}</small></>}>
                      <textarea className="cozy-textarea" value={chosen.note} maxLength={MAX_NOTE} rows={2} placeholder="Bỏ trống thì chỉ sáng lên, không đọc riêng." onChange={(event) => patchMark(selected, { note: event.target.value })} />
                    </FormField>
                    {chosenProblem && <p className="gs-problem" role="alert">{chosenProblem}</p>}
                  </div>
                )}
                {spoken.length > 1 ? <p className="gs-note">Thứ tự đọc: {spoken.join(" → ")}.</p> : null}
              </>
            )}
          </div>
        </section>

      <section className="gs-card" aria-label="Chữ">
            <header>
              <h3>Chữ</h3>
              <Button size="sm" variant="ghost" onClick={() => onChange(resetStep(draft, stepIndex))} disabled={!draftStep}>Bỏ sửa bước này</Button>
            </header>
            <div className="gs-body gs-texts">
              {TEXT_FIELDS.map(({ key, label, long, purpose }) => {
                const value = draftStep?.texts?.[key] ?? builtinText(step, key);
                const change = (text: string) => onChange(setText(draft, stepIndex, key, text, builtinText(step, key)));
                return (
                  <FormField key={key} className={long ? "gs-wide" : undefined} label={<>{label} <small>{value.length}/{TEXT_LIMITS[key]}</small></>} help={purpose}
                    labelAction={long && live?.voiceId ? <button type="button" className="gp-say" aria-label={`Nghe ${label.toLowerCase()}`} onClick={() => void live.say(value)}><Volume2 size={14} aria-hidden="true" /> Nghe</button> : undefined}>
                    {long
                      ? <textarea className="cozy-textarea" value={value} maxLength={TEXT_LIMITS[key]} rows={2} onChange={(event) => change(event.target.value)} />
                      : <input className="cozy-input" value={value} maxLength={TEXT_LIMITS[key]} onChange={(event) => change(event.target.value)} />}
                  </FormField>
                );
              })}
            </div>
          </section>

        <div className="gs-form">
          <section className="gs-card" aria-label="Ảnh nhìn gần">
            <header>
              <h3>Ảnh nhìn gần</h3>
              {usesUpload && <Button size="sm" variant="ghost" onClick={() => onChange(setCloseup(draft, stepIndex, undefined))}>Dùng lại ảnh mẫu</Button>}
            </header>
            <div className="gs-body">
              <div className="gs-closeup">
                <div className="gs-closeup-pic">{closeupSrc ? <img src={closeupSrc} alt="Ảnh nhìn gần của bước này" draggable={false} /> : <p className="gs-loading">{closeupId ? "Đang tải…" : "Chưa có ảnh."}</p>}</div>
                <div className="gs-closeup-side">
                  <p className="gs-note">Bé thấy ảnh này to, không có vòng. Có thể thay bằng ảnh của bạn.</p>
                  <label className={`gs-upload${busy || working ? " is-off" : ""}`}>
                    <Upload size={15} aria-hidden="true" /> {working ? "Đang tải…" : usesUpload ? "Đổi ảnh khác" : "Dùng ảnh của bạn"}
                    <input type="file" aria-label="Chọn ảnh nhìn gần" accept="image/jpeg,image/png" disabled={busy || working}
                      onChange={(event) => { void sendPhoto(event.target.files?.[0]); event.target.value = ""; }} />
                  </label>
                  <p className="gs-note">JPEG hoặc PNG, tối đa 2 MB.</p>
                </div>
              </div>
            </div>
          </section>


          <details className="gs-card gs-fold" open={videos.length > 0}>
            <summary><h3>Video ({videos.length}/{MAX_VIDEOS})</h3></summary>
            <div className="gs-body">
              {videos.length === 0 && <p className="gs-note">Chưa có video.</p>}
              {videos.map((video, index) => {
                const problem = videoProblem(video);
                return (
                  <div key={index} className="gs-part">
                    <FormField label="Liên kết YouTube hoặc Vimeo"><input className="cozy-input" value={video.url} inputMode="url" aria-invalid={problem ? true : undefined} onChange={(event) => patchVideo(index, { url: event.target.value })} /></FormField>
                    <FormField label="Tên hiển thị"><input className="cozy-input" value={video.label_vi} maxLength={30} onChange={(event) => patchVideo(index, { label_vi: event.target.value })} /></FormField>
                    <div className="gs-times">
                      <FormField label="Từ giây"><input className="cozy-input" type="number" min={0} value={video.start} onChange={(event) => patchVideo(index, { start: Number(event.target.value) })} /></FormField>
                      <FormField label="Đến giây"><input className="cozy-input" type="number" min={1} value={video.end} onChange={(event) => patchVideo(index, { end: Number(event.target.value) })} /></FormField>
                      <Button variant="ghost" aria-label="Xóa video" onClick={() => onChange(setVideos(draft, stepIndex, videos.filter((_, i) => i !== index)))}><Trash2 size={16} aria-hidden="true" /></Button>
                    </div>
                    {problem && <p className="gs-problem" role="alert">{problem}</p>}
                  </div>
                );
              })}
              {videos.length < MAX_VIDEOS && <div><Button iconLeft={<Plus size={16} aria-hidden="true" />} onClick={() => onChange(setVideos(draft, stepIndex, [...videos, { url: "", label_vi: "", start: 0, end: 10 }]))}>Thêm video</Button></div>}
              <p className="gs-note">Tối đa 15 giây mỗi đoạn.</p>
            </div>
          </details>
        </div>
      </div>
    </>
  );
}
