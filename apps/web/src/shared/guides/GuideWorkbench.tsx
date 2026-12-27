import { Volume2 } from "lucide-react";
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { CircleAlert, CircleCheck } from "lucide-react";
import { GuideLessonPlayer } from "./GuideLessonPlayer";
import { GuideDrawPreview } from "./GuideDrawPreview";
import { GuideDrawingEditor } from "./GuideDrawingEditor";
import { GuideVoicePanel } from "./GuideVoicePanel";
import { GuideReviewPanel, checkSummary } from "./GuideReviewPanel";
import { GuideStepEditor } from "./GuideStepEditor";
import { useLiveVoice } from "./useLiveVoice";
import type { GuideDoc, Workspace } from "./guideApi";
import { draftProblems } from "./guideEditorLogic";
import { liveLearning } from "./guideLive";

interface Props {
  workspace: Workspace;
  doc: GuideDoc;
  onDoc: (next: GuideDoc) => void;
  onError: (text: string) => void;
  busy: boolean;
  locked?: boolean;
  /** Review only: the reviewer reads, the author's guide cannot change. */
  readOnlyReview?: boolean;
  /** A subject's built-in guide to look at: no checks, the actions sit beside the preview. */
  detail?: boolean;
  header?: ReactNode;
  actions?: ReactNode;
  /** Less used actions, kept in a small menu. */
  more?: ReactNode;
  reviewActions?: ReactNode;
  /** The id of a teacher's guide, so the voice progress is asked for that guide. */
  guideId?: string;
  isAdmin?: boolean;
}

const showChecks = () => {
  const panel = document.getElementById("gs-review") as HTMLDetailsElement | null;
  if (!panel) return;
  panel.open = true; panel.scrollIntoView({ block: "nearest", behavior: "smooth" });
};

/** One guide on screen: a sticky bar, the editor on the left, and on the right what the child gets, which follows every change. */
export function GuideWorkbench({ workspace, doc, onDoc, onError, busy, locked, readOnlyReview, detail, header, actions, more, reviewActions, guideId, isAdmin }: Props) {
  const [stepIndex, setStepIndex] = useState(1);
  const [view, setView] = useState<"popup" | "draw">("popup");
  const [tab, setTab] = useState<"lesson" | "draw" | "voice">("lesson");
  const [readAloudHost, setReadAloudHost] = useState<HTMLDivElement | null>(null);
  const live = useLiveVoice();
  const pick = (next: "lesson" | "draw" | "voice") => { setTab(next); setView(next === "draw" ? "draw" : "popup"); };
  const top = useRef<HTMLDivElement>(null);
  // Opening a guide brings the work area to the top of the screen, past the page title.
  useEffect(() => { top.current?.scrollIntoView?.({ block: "start" }); }, []);
  const problems = draftProblems(doc);
  const learning = useMemo(() => liveLearning(workspace.builtin, doc), [workspace.builtin, doc]);
  const step = learning.steps.find((item) => item.step_index === stepIndex) ?? learning.steps[0];
  const summary = checkSummary(workspace.checks);
  return (
    <div className="gs" ref={top}>
      <section className="gs-card gs-bar" aria-label="Thanh công cụ">
        <div className="gs-bar-name">{header}</div>
        <div className="gs-bar-tools">
          {!detail && (
            <button type="button" className={`gs-check is-${summary.tone}`} onClick={showChecks} title="Xem kiểm tra">
              {summary.tone === "ok" ? <CircleCheck size={15} aria-hidden="true" /> : <CircleAlert size={15} aria-hidden="true" />}{summary.text}
            </button>
          )}
          {actions}
          {more && <details className="gs-more"><summary aria-label="Thêm">⋯</summary><div className="gs-menu">{more}</div></details>}
        </div>
      </section>
      {problems.length > 0 && <ul className="gs-problem gs-problems" role="alert">{problems.map((text) => <li key={text}>{text}</li>)}</ul>}
      <div className={detail ? "gs-split is-detail" : readOnlyReview ? "gs-split is-review" : "gs-split"}>
        {!readOnlyReview && (
          <fieldset className="gs-lock" disabled={locked}>
            <div className="gs-editors">
              <div className="gs-tabs" role="tablist" aria-label="Phần cần sửa">
                <button type="button" role="tab" aria-selected={tab === "lesson"} className={`gs-tab${tab === "lesson" ? " is-on" : ""}`} onClick={() => pick("lesson")}>Từng bước bài học<small>chữ, vị trí, ảnh, video</small></button>
                <button type="button" role="tab" aria-selected={tab === "draw"} className={`gs-tab${tab === "draw" ? " is-on" : ""}`} onClick={() => pick("draw")}>Các bước vẽ<small>chia nét cho bé vẽ theo</small></button>
              </div>
              {tab === "lesson" && <GuideStepEditor builtin={workspace.builtin} live={live} draft={doc} stepIndex={stepIndex} onStep={setStepIndex} onChange={onDoc} onError={onError} busy={busy} />}
              {tab === "draw" && <GuideDrawingEditor doc={doc} onChange={onDoc} onError={onError} busy={busy} />}
              {tab === "lesson" && !detail && (
                <details className="gs-card gs-fold">
                  <summary><h3>Giọng của bài đã lưu</h3></summary>
                  <div className="gs-body"><GuideVoicePanel doc={doc} onChange={onDoc} onError={onError} voice={workspace.voice} guideId={guideId} isAdmin={isAdmin} busy={busy} /></div>
                </details>
              )}
            </div>
          </fieldset>
        )}
        <aside className="gs-side">
          <section className="gs-card gl-panel" aria-label="Bé sẽ thấy">
            <h3 className="gl-head">Bé sẽ thấy <small>xem trước</small></h3>
            <div className="gs-views" role="tablist" aria-label="Chọn phần xem trước">
              <button type="button" role="tab" aria-selected={view === "popup"} className={`gs-view${view === "popup" ? " is-on" : ""}`} onClick={() => setView("popup")}>Pop-up bài học</button>
              <button type="button" role="tab" aria-selected={view === "draw"} className={`gs-view${view === "draw" ? " is-on" : ""}`} onClick={() => setView("draw")}>Nét vẽ từng bước</button>
            </div>
            {view === "popup" && readOnlyReview && (
              <div className="gs-pills">
                {learning.steps.map((item) => (
                  <button key={item.step_index} type="button" title={item.term_vi} aria-label={`Bước ${item.step_index}: ${item.term_vi}`} className={`gs-pill${item.step_index === step?.step_index ? " is-on" : ""}`} onClick={() => setStepIndex(item.step_index)}>{item.step_index}</button>
                ))}
              </div>
            )}
            {view === "popup" && (
              <div className="gs-live" role="radiogroup" aria-label="Giọng nghe thử">
                {live.options.length === 0
                  ? <small>Nghe thử qua API chưa bật: đang dùng giọng của trình duyệt.</small>
                  : <>
                      <span className="gs-live-title"><Volume2 size={14} aria-hidden="true" /> Nghe thử</span>
                      <div className="gs-voices">
                        {live.options.map((option) => (
                          <button key={option.voice_id} type="button" role="radio" aria-checked={live.voiceId === option.voice_id}
                            className={`gs-voice${live.voiceId === option.voice_id ? " is-on" : ""}`} onClick={() => live.setVoiceId(option.voice_id)}>{option.label_vi}</button>
                        ))}
                      </div>
                      {live.busy && <small className="gs-live-busy">Đang đọc…</small>}
                    </>}
              </div>
            )}
            {view === "draw" ? <GuideDrawPreview subject={doc.subject_id} layer={doc.drawing} /> : step ? <GuideLessonPlayer step={step} live={live} compact={detail} readAloudHost={detail ? readAloudHost : undefined} /> : null}
          </section>
          {!detail && <GuideReviewPanel checks={workspace.checks} doc={doc} missing={0}>{reviewActions}</GuideReviewPanel>}
        </aside>
        {detail && (
          <div className="gs-detail-content"><section className="gs-card gs-overview" aria-label="Nội dung các bước">
            <h3>Bước bài học · {learning.steps.length} bước</h3>
            <ol>
              {learning.steps.map((item) => (
                <li key={item.step_index}>
                  <button type="button" aria-current={item.step_index === step?.step_index ? "step" : undefined} className={item.step_index === step?.step_index ? "is-on" : ""} onClick={() => { setView("popup"); setStepIndex(item.step_index); }}>
                    <b>{item.step_index}</b>
                    <span><strong>{item.term_vi}</strong><small>{item.knowledge.core_vi}</small></span>
                  </button>
                </li>
              ))}
            </ol>
          </section>{view === "popup" && <div ref={setReadAloudHost} className="gs-card gs-detail-reading" aria-label="Lời đọc của bước đang chọn" />}</div>
        )}
        {detail && <div className="gs-side gs-detail-actions">{reviewActions}</div>}
      </div>
    </div>
  );
}
