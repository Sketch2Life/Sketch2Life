import { useCallback, useEffect, useState } from "react";
import { Check, X } from "lucide-react";
import { Alert, Button, EmptyState } from "../ui";
import { guideApi, type NewSubject } from "./guideApi";
import { StrokePreview } from "./NewSubjectView";

const SCOPE = { SCHOOL: "Dùng cho trường", PLATFORM: "Dùng cho cả nền tảng" } as const;
const errorText = (cause: unknown) => (cause instanceof Error ? cause.message : "Có lỗi xảy ra. Hãy thử lại.");

/** The new subjects this person may approve. Approving makes a typed topic real; refusing sends it back with a reason. */
export function GuideSubjectReview({ onDecided }: { onDecided?: () => void }) {
  const [queue, setQueue] = useState<NewSubject[] | null>(null);
  const [message, setMessage] = useState<{ tone: "success" | "danger"; text: string } | null>(null);
  const [reasons, setReasons] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const load = useCallback(() => { guideApi.subjectQueue().then(setQueue).catch((cause) => { setQueue([]); setMessage({ tone: "danger", text: errorText(cause) }); }); }, []);
  useEffect(load, [load]);

  const decide = async (subject: NewSubject, approve: boolean) => {
    const reason = (reasons[subject.subject_id] ?? "").trim();
    if (!approve && !reason) { setMessage({ tone: "danger", text: "Hãy ghi lý do từ chối." }); return; }
    setBusy(true); setMessage(null);
    try {
      if (approve) await guideApi.approveNewSubject(subject.subject_id); else await guideApi.rejectNewSubject(subject.subject_id, reason);
      setMessage({ tone: "success", text: approve ? `Đã duyệt “${subject.name_vi}”.` : `Đã trả lại “${subject.name_vi}”.` });
      load(); onDecided?.();
    } catch (cause) { setMessage({ tone: "danger", text: errorText(cause) }); } finally { setBusy(false); }
  };

  return (
    <section className="gs-review" aria-label="Chủ thể mới chờ duyệt">
      {message && <Alert tone={message.tone}>{message.text}</Alert>}
      {queue === null && <p className="gs-loading">Đang tải…</p>}
      {queue?.length === 0 && <EmptyState title="Không có chủ thể nào chờ duyệt" description="Khi giáo viên gửi một chủ thể mới, nó sẽ hiện ở đây." />}
      <ul className="gs-review-list">
        {queue?.map((subject) => (
          <li key={subject.subject_id} className="gs-card gs-review-item">
            <StrokePreview steps={subject.strokes} upTo={subject.strokes.length} />
            <div className="gs-review-body">
              <h3>{subject.name_vi}</h3>
              <p className="gs-note">{SCOPE[subject.scope]}. {subject.topic_name ? `Chủ đề mới “${subject.topic_name}” sẽ được tạo khi duyệt.` : "Chủ đề có sẵn."}</p>
              <ol className="gs-review-steps">
                {subject.texts.map((text, index) => <li key={index}><strong>{text.label_vi}.</strong> {text.instruction_vi}</li>)}
              </ol>
              <input className="cozy-input" aria-label={`Lý do từ chối ${subject.name_vi}`} placeholder="Lý do (bắt buộc khi từ chối)" maxLength={300}
                value={reasons[subject.subject_id] ?? ""} onChange={(event) => setReasons({ ...reasons, [subject.subject_id]: event.target.value })} />
              <div className="gs-review-actions">
                <Button variant="ghost" iconLeft={<X size={16} aria-hidden="true" />} disabled={busy} onClick={() => decide(subject, false)}>Từ chối</Button>
                <Button variant="primary" iconLeft={<Check size={16} aria-hidden="true" />} disabled={busy} onClick={() => decide(subject, true)}>Duyệt</Button>
              </div>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
