import { useEffect, useRef, useState } from "react";
import { Alert, Button, ConfirmDialog, FormField, Select } from "../../../shared/ui";
import type { LessonContent } from "../../../shared/api/backendApi";
import { useUnloadWarning } from "../../../shared/hooks/useUnsavedDraftGuard";
import {
  beginAiTask,
  clearAiTaskStatusIfCurrent,
  finishAiTask,
  scheduleAiTaskStatusSeen,
  useAiTaskMark,
} from "../services/aiTaskStatus";
import { useAiWorkflowState } from "../services/aiWorkflowSession";
import { aiWorkflowService, type TeacherLessonSuggestionInput } from "../services/aiWorkflowService";
import {
  applySuggestion,
  BLANK_LESSON,
  buildSuggestionInput,
  DEFAULT_AI_OPTIONS,
  hasGeneratedSections,
  middleAgeMonths,
  type LessonAiErrors,
  type LessonAiOptions,
  type LessonAiReview,
} from "../services/lessonAiDraft";
import "./LessonAiAssist.css";

function useClearSeenSuggestionMark() {
  const mark = useAiTaskMark("suggestion");
  const seenRunId = useRef<number | undefined>(undefined);
  const [visible, setVisible] = useState(() => document.visibilityState === "visible");
  useEffect(() => {
    const update = () => setVisible(document.visibilityState === "visible");
    document.addEventListener("visibilitychange", update);
    return () => document.removeEventListener("visibilitychange", update);
  }, []);
  useEffect(() => {
    if (!visible || !mark || mark.status === "pending") return;
    seenRunId.current = mark.runId;
    return scheduleAiTaskStatusSeen("suggestion", mark.runId);
  }, [visible, mark]);
  useEffect(() => () => {
    if (seenRunId.current !== undefined) clearAiTaskStatusIfCurrent("suggestion", seenRunId.current);
  }, []);
}

/**
 * The AI helper of the new-lesson form. It reads the form's own fields and writes the result back
 * into the session draft, so the request keeps running while the Teacher is on another screen.
 */
export function LessonAiAssist({ content }: { content: LessonContent }) {
  const [, setDraft] = useAiWorkflowState<LessonContent>("lessonDraft", BLANK_LESSON);
  const [options, setOptions] = useAiWorkflowState<LessonAiOptions>("aiOptions", DEFAULT_AI_OPTIONS);
  const [review, setReview] = useAiWorkflowState<LessonAiReview>("aiReview", "none");
  const [busy, setBusy] = useAiWorkflowState("busy", "");
  const [error, setError] = useAiWorkflowState("error", "");
  const [errors, setErrors] = useAiWorkflowState<LessonAiErrors>("aiErrors", {});
  const [confirmInput, setConfirmInput] = useState<TeacherLessonSuggestionInput | null>(null);
  const pending = busy === "suggestion";
  const middle = middleAgeMonths(content.target_age_band_ref);
  useClearSeenSuggestionMark();
  useUnloadWarning(pending);

  const change = (next: Partial<LessonAiOptions>) => {
    setOptions((current) => ({ ...current, ...next }));
    setErrors({});
  };

  const send = async (input: TeacherLessonSuggestionInput) => {
    const runId = beginAiTask("suggestion");
    setBusy("suggestion");
    setError("");
    try {
      const response = await aiWorkflowService.suggestLessonPlan(input);
      const suggestion = response.suggestion;
      if (!suggestion) throw new Error("Chưa nhận được gợi ý giáo án. Hãy thử lại sau.");
      setDraft((current) => applySuggestion(current, suggestion, input));
      setReview("pending");
      finishAiTask("suggestion", runId, "done");
    } catch (cause) {
      finishAiTask("suggestion", runId, "failed");
      setError(cause instanceof Error && cause.message ? cause.message : "Chưa thể tạo gợi ý giáo án. Hãy thử lại sau.");
    } finally {
      setBusy("");
    }
  };

  const request = () => {
    const built = buildSuggestionInput(content, options);
    setError("");
    setErrors(built.errors ?? {});
    if (!built.input) return;
    if (hasGeneratedSections(content)) setConfirmInput(built.input);
    else void send(built.input);
  };

  const formErrors = [errors.topic, errors.drawingSubject, errors.ageBand, errors.objectives].filter(Boolean);

  return (
    <section className="lesson-ai-assist cozy-form-stack" aria-labelledby="lesson-ai-title">
      <div className="lesson-ai-assist-head">
        <h3 id="lesson-ai-title">Soạn nhanh bằng AI</h3>
        <p>Điền chủ đề, nhóm tuổi, đối tượng cần vẽ và mục tiêu ở trên; AI soạn các bước vẽ, kịch bản và hoạt động bên dưới.</p>
      </div>
      <fieldset className="lesson-ai-assist-fields" disabled={pending} onKeyDown={(event) => {
        // Enter here must not submit the surrounding lesson form.
        if (event.key === "Enter" && event.target instanceof HTMLInputElement) { event.preventDefault(); request(); }
      }}>
        <FormField label="Số hoạt động" htmlFor="lesson-ai-count" error={errors.activityCount}>
          <input id="lesson-ai-count" className="cozy-input" type="text" inputMode="numeric" value={options.activityCount} onChange={(event) => change({ activityCount: event.target.value })} />
        </FormField>
        <FormField label="Loại hoạt động gợi ý" htmlFor="lesson-ai-kind">
          <Select id="lesson-ai-kind" aria-label="Loại hoạt động gợi ý" disabled={pending} value={options.activityKind} onChange={(event) => change({ activityKind: event.target.value as LessonAiOptions["activityKind"] })}>
            <option value="outdoor">Ngoài trời</option><option value="indoor">Trong lớp</option><option value="mixed">Kết hợp</option>
          </Select>
        </FormField>
        <FormField label="Tuổi (tháng, tùy chọn)" htmlFor="lesson-ai-age" error={errors.ageMonths}>
          <input id="lesson-ai-age" className="cozy-input" type="text" inputMode="numeric" value={options.ageMonths} placeholder={middle === null ? "Theo nhóm tuổi" : `Mặc định ${middle}`} onChange={(event) => change({ ageMonths: event.target.value })} />
        </FormField>
      </fieldset>
      {formErrors.length > 0 && <Alert tone="danger" role="alert">Chưa gửi được: {formErrors.join(" ")}</Alert>}
      {error && <Alert tone="danger" role="alert">{error}</Alert>}
      {review !== "none" && !pending && (
        <Alert tone="success" role="status">Bản nháp AI đã điền vào form. “trên trang vẽ” là vị trí mặc định, hãy sửa cho đúng từng bước.</Alert>
      )}
      <div className="lesson-ai-assist-actions">
        <span className="s2l-muted-copy" role={pending ? "status" : undefined}>
          {pending ? "Đang soạn, có thể mất vài phút. Bạn có thể sang trang khác rồi quay lại." : "Việc tạo bản nháp có thể mất vài phút."}
        </span>
        <Button type="button" variant="primary" loading={pending} disabled={pending} onClick={request}>
          {pending ? "Đang tạo bản nháp…" : "Gợi ý giáo án bằng AI"}
        </Button>
      </div>
      <ConfirmDialog
        open={confirmInput !== null}
        onOpenChange={(open) => { if (!open) setConfirmInput(null); }}
        title="Thay nội dung đang có bằng gợi ý AI?"
        description="Các bước vẽ, ghi chú kiến thức và hoạt động đang nhập sẽ được thay bằng bản nháp mới."
        confirmLabel="Thay bằng gợi ý AI"
        cancelLabel="Giữ nội dung"
        onConfirm={() => { const input = confirmInput; setConfirmInput(null); if (input) void send(input); }}
      />
    </section>
  );
}
