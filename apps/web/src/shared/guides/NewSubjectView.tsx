import { useEffect, useState } from "react";
import { Trash2 } from "lucide-react";
import { Button, StatusBadge } from "../ui";
import { guideApi, type NewSubject, type StepText, type Topic } from "./guideApi";
import { STATUS_LABELS } from "./guideEditorLogic";

const SCOPE_LABEL = { SCHOOL: "Cho trường", PLATFORM: "Cho cả nền tảng" } as const;

/** Draws the strokes of the first `upTo` steps in a 0-100 square; the newest step is red. */
export function StrokePreview({ steps, upTo }: { steps: NewSubject["strokes"]; upTo: number }) {
  return (
    <svg className="gs-strokes" viewBox="0 0 100 100" role="img" aria-label={`Các nét của ${upTo} bước đầu`}>
      {steps.slice(0, upTo).map((lines, index) => lines.map((line, at) => (
        <polyline key={`${index}-${at}`} points={line.map(([x, y]) => `${x},${y}`).join(" ")} className={index === upTo - 1 ? "gs-stroke is-new" : "gs-stroke"} />
      )))}
    </svg>
  );
}

interface Props {
  subject: NewSubject;
  topics: Topic[];
  busy: boolean;
  onSave: (change: { name_vi?: string; topic_id?: string }) => void;
  onDelete: () => void;
  onTexts: (steps: StepText[]) => void;
  onSubmit: () => void;
}

/** A subject made from a picture: the picture, the steps it was cut into, its name and topic. */
export function NewSubjectView({ subject, topics, busy, onSave, onDelete, onTexts, onSubmit }: Props) {
  const [name, setName] = useState(subject.name_vi);
  const [topic, setTopic] = useState(subject.topic_id ?? "");
  const [at, setAt] = useState(subject.strokes.length);
  const [picture, setPicture] = useState("");
  const [texts, setTexts] = useState<StepText[]>(subject.texts);
  useEffect(() => { setName(subject.name_vi); setTopic(subject.topic_id ?? ""); setAt(subject.strokes.length); setTexts(subject.texts); }, [subject]);
  useEffect(() => {
    let alive = true;
    guideApi.photoUrl(subject.picture_id).then((url) => { if (alive) setPicture(url); }).catch(() => undefined);
    return () => { alive = false; };
  }, [subject.picture_id]);
  const locked = subject.status === "IN_REVIEW" || subject.status === "APPROVED";
  const textsChanged = JSON.stringify(texts) !== JSON.stringify(subject.texts);
  const textsOk = texts.every((item) => item.label_vi.trim() && item.instruction_vi.trim());
  const change = (index: number, key: keyof StepText, value: string) => setTexts(texts.map((item, at) => (at === index ? { ...item, [key]: value } : item)));
  const changed = name.trim() !== subject.name_vi || (topic !== "" && topic !== subject.topic_id);

  return (
    <div className="gs-split is-detail">
      <section className="gs-card gs-use gs-detail-actions" aria-label="Thông tin chủ thể">
        <div className="gs-use-text">
          <h3>{subject.name_vi} <StatusBadge tone="neutral">{STATUS_LABELS[subject.status]}</StatusBadge></h3>
          <p className="gs-note">{SCOPE_LABEL[subject.scope]}. Ảnh đã được cắt thành {subject.strokes.length} bước vẽ.{subject.topic_name ? ` Chủ đề “${subject.topic_name}” chỉ được tạo khi bài được duyệt.` : ""}</p>
          {subject.status === "REJECTED" && subject.review?.reason && <p className="gs-note" role="status">Bị trả lại: {subject.review.reason}</p>}
        </div>
        <div className="gs-use-buttons">
          <input className="cozy-input" aria-label="Tên chủ thể" value={name} maxLength={60} disabled={locked} onChange={(event) => setName(event.target.value)} />
          <select className="cozy-input" aria-label="Chủ đề" value={topic} disabled={locked} onChange={(event) => setTopic(event.target.value)}>
            {!subject.topic_id && <option value="">{subject.topic_name} (chờ duyệt)</option>}
            {topics.map((item) => <option key={item.topic_id} value={item.topic_id}>{item.name_vi}</option>)}
          </select>
          <Button variant="primary" disabled={busy || locked || !changed || !name.trim()} onClick={() => onSave({ name_vi: name.trim(), ...(topic ? { topic_id: topic } : {}) })}>Lưu</Button>
          <Button variant="ghost" iconLeft={<Trash2 size={16} aria-hidden="true" />} disabled={busy || locked} onClick={onDelete}>Xóa</Button>
          <Button variant="primary" disabled={busy || locked || changed || textsChanged || !subject.texts_done} onClick={onSubmit}>Gửi duyệt</Button>
        </div>
      </section>
      <aside className="gs-side">
        <section className="gs-card gl-panel" aria-label="Ảnh gốc">
          <h3 className="gl-head">Ảnh gốc</h3>
          {picture ? <img className="gs-new-preview" src={picture} alt={`Ảnh của ${subject.name_vi}`} /> : <p className="gs-loading">Đang tải…</p>}
        </section>
      </aside>
      <section className="gs-card gs-overview" aria-label="Các bước vẽ">
        <h3>Các bước vẽ</h3>
        <StrokePreview steps={subject.strokes} upTo={at} />
        <div className="gs-pills">
          {subject.strokes.map((_, index) => (
            <button key={index} type="button" aria-label={`Xem đến bước ${index + 1}`} className={`gs-pill${index + 1 === at ? " is-on" : ""}`} onClick={() => setAt(index + 1)}>{index + 1}</button>
          ))}
        </div>
      </section>
      <section className="gs-card" aria-label="Chữ từng bước">
        <h3>Chữ từng bước</h3>
        <p className="gs-note">Đặt tên phần vẽ và viết một câu hướng dẫn cho mỗi bước.</p>
        <ol className="gs-texts">
          {texts.map((item, index) => (
            <li key={index}>
              <span className="gs-num">{index + 1}</span>
              <input className="cozy-input" aria-label={`Tên phần bước ${index + 1}`} value={item.label_vi} maxLength={40} disabled={locked} onChange={(event) => change(index, "label_vi", event.target.value)} />
              <input className="cozy-input" aria-label={`Hướng dẫn bước ${index + 1}`} value={item.instruction_vi} maxLength={120} disabled={locked} onChange={(event) => change(index, "instruction_vi", event.target.value)} />
            </li>
          ))}
        </ol>
        <div className="gs-new-actions"><Button variant="primary" disabled={busy || locked || !textsChanged || !textsOk} onClick={() => onTexts(texts)}>Lưu chữ</Button></div>
      </section>
    </div>
  );
}
