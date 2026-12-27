import type { ReactNode } from "react";
import { CircleAlert, CircleCheck, Info, OctagonX } from "lucide-react";
import type { Check, GuideDoc } from "./guideApi";
import { changedParts, errorsOf } from "./guideEditorLogic";

const ICON = { error: OctagonX, warn: CircleAlert, info: Info } as const;

/** One short line for the checks: "Đạt hết", or how many errors and notes are left. */
export function checkSummary(checks: Check[]): { text: string; tone: "ok" | "error" | "warn" } {
  const errors = errorsOf(checks).length;
  const notes = checks.length - errors;
  if (checks.length === 0) return { text: "Đạt hết", tone: "ok" };
  const parts = [errors ? `${errors} lỗi` : "", notes ? `${notes} lưu ý` : ""].filter(Boolean).join(" · ");
  return { text: parts, tone: errors ? "error" : "warn" };
}

interface Props { checks: Check[]; doc: GuideDoc; missing: number; children?: ReactNode }

/** The rule checks (one line, opens by itself when something is wrong), what changed, and the actions of the reviewer. */
export function GuideReviewPanel({ checks, doc, missing, children }: Props) {
  const changes = changedParts(doc);
  const summary = checkSummary(checks);
  return (
    <aside className="gr-stack" aria-label="Kiểm tra">
      <details id="gs-review" className="gs-card gs-fold gr-fold" open={checks.length > 0}>
        <summary>
          <h3>Kiểm tra</h3>
          <span className={`gr-sum is-${summary.tone}`}>{summary.tone === "ok" ? <CircleCheck size={15} aria-hidden="true" /> : <CircleAlert size={15} aria-hidden="true" />}{summary.text}</span>
        </summary>
        <div className="gs-body">
          {checks.length === 0 ? <p className="gr-ok"><CircleCheck size={18} aria-hidden="true" />Không có gì cần sửa</p> : (
            <ul className="gr-checks">
              {checks.map((check, index) => {
                const Icon = ICON[check.level];
                return (
                  <li key={`${check.code}-${index}`}>
                    <span className={`gr-icon is-${check.level}`}><Icon size={14} aria-hidden="true" /></span>
                    <span>{check.step_index ? <b>Bước {check.step_index}: </b> : null}{check.message_vi}</span>
                  </li>
                );
              })}
            </ul>
          )}
          {missing > 0 && <p className="gs-note">{missing} câu chưa có giọng đọc.</p>}
          <p className="gs-note gr-changed"><b>Đã sửa:</b> {changes.length === 0 ? "chưa sửa gì." : changes.map((item) => `bước ${item.step} (${item.parts.join(", ")})`).join("; ")}</p>
        </div>
      </details>
      {children}
    </aside>
  );
}
