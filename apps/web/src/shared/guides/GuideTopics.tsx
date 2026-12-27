import { useState } from "react";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { Button, StatusBadge } from "../ui";
import { guideApi, type NewSubjectMeta, type Topic } from "./guideApi";
import { STATUS_LABELS, subjectName } from "./guideEditorLogic";

interface Props {
  topics: Topic[];
  subjects: NewSubjectMeta[];
  builtin: string[];
  busy: boolean;
  onChanged: () => void;
  onError: (text: string) => void;
  onOpenSubject: (subjectId: string) => void;
}

const errorText = (cause: unknown) => (cause instanceof Error ? cause.message : "Có lỗi xảy ra. Hãy thử lại.");

/** Admin: add, rename and remove topics, and see which subjects sit in each. */
export function GuideTopics({ topics, subjects, builtin, busy, onChanged, onError, onOpenSubject }: Props) {
  const [adding, setAdding] = useState("");
  const [editing, setEditing] = useState<{ id: string; name: string } | null>(null);
  const [working, setWorking] = useState(false);
  const run = async (action: () => Promise<unknown>) => {
    setWorking(true);
    try { await action(); onChanged(); } catch (cause) { onError(errorText(cause)); } finally { setWorking(false); }
  };
  const off = busy || working;
  const names = (topicId: string) => [
    ...builtin.filter((subject) => TOPIC_OF[subject] === topicId).map((subject) => ({ id: subject, label: subjectName(subject), open: false })),
    ...subjects.filter((subject) => subject.topic_id === topicId).map((subject) => ({ id: subject.subject_id, label: subject.name_vi, open: true, status: subject.status })),
  ];

  return (
    <section className="gs-topics" aria-label="Chủ đề và chủ thể">
      <form className="gs-card gs-topic-add" onSubmit={(event) => { event.preventDefault(); const label = adding.trim(); if (label) void run(async () => { await guideApi.addTopic(label); setAdding(""); }); }}>
        <input className="cozy-input" aria-label="Tên chủ đề mới" placeholder="Thêm chủ đề mới" maxLength={60} value={adding} onChange={(event) => setAdding(event.target.value)} />
        <Button type="submit" variant="primary" iconLeft={<Plus size={16} aria-hidden="true" />} disabled={off || !adding.trim()}>Thêm</Button>
      </form>
      <ul className="gs-topic-list">
        {topics.map((topic) => {
          const inside = names(topic.topic_id);
          return (
            <li key={topic.topic_id} className="gs-card gs-topic">
              <header>
                {editing?.id === topic.topic_id ? (
                  <form onSubmit={(event) => { event.preventDefault(); const next = editing.name.trim(); if (next) void run(async () => { await guideApi.renameTopic(topic.topic_id, next); setEditing(null); }); }}>
                    <input className="cozy-input" aria-label="Tên chủ đề" value={editing.name} maxLength={60} onChange={(event) => setEditing({ id: topic.topic_id, name: event.target.value })} />
                    <Button type="submit" size="sm" variant="primary" disabled={off}>Lưu</Button>
                    <Button type="button" size="sm" variant="ghost" onClick={() => setEditing(null)}>Bỏ</Button>
                  </form>
                ) : (
                  <>
                    <h3>{topic.name_vi}</h3>
                    {topic.builtin ? <small className="gs-note">Có sẵn</small> : (
                      <span className="gs-row">
                        <Button size="sm" variant="ghost" aria-label={`Sửa tên ${topic.name_vi}`} iconLeft={<Pencil size={14} aria-hidden="true" />} onClick={() => setEditing({ id: topic.topic_id, name: topic.name_vi })}>Sửa</Button>
                        <Button size="sm" variant="ghost" aria-label={`Xóa ${topic.name_vi}`} iconLeft={<Trash2 size={14} aria-hidden="true" />} disabled={off || inside.length > 0}
                          title={inside.length > 0 ? "Còn chủ thể trong chủ đề này." : undefined}
                          onClick={() => { if (window.confirm(`Xóa chủ đề “${topic.name_vi}”?`)) void run(() => guideApi.removeTopic(topic.topic_id)); }}>Xóa</Button>
                      </span>
                    )}
                  </>
                )}
              </header>
              {inside.length === 0 ? <p className="gs-note">Chưa có chủ thể.</p> : (
                <ul className="gs-chips">
                  {inside.map((item) => (
                    <li key={item.id}>
                      {item.open
                        ? <button type="button" className="gs-chip" onClick={() => onOpenSubject(item.id)}>{item.label}{"status" in item && item.status ? <StatusBadge tone="neutral">{STATUS_LABELS[item.status as keyof typeof STATUS_LABELS]}</StatusBadge> : null}</button>
                        : <span className="gs-chip is-fixed">{item.label}</span>}
                    </li>
                  ))}
                </ul>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}

// The topic of each built-in subject (fixed by the guide packs).
const TOPIC_OF: Record<string, string> = {
  cat: "animals", chicken: "animals", dog: "animals", elephant: "animals", fish: "animals",
  airplane: "transport", bicycle: "transport", boat: "transport", car: "transport", train: "transport",
  chef: "professions", doctor: "professions", firefighter: "professions", police: "professions", teacher: "professions",
};
