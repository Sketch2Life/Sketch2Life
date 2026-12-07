import type { LessonActivity, LessonContent } from "../../../shared/api/backendApi";
import { teacherAgeBandForMonths, TEACHER_AGE_BANDS } from "./ageBands";
import type { TeacherLessonSuggestionInput } from "./aiWorkflowService";

export const DEFAULT_PLACEMENT = "trên trang vẽ";

const blankActivity: LessonActivity = {
  title: "", objective: "", materials_text: "", preparation_text: "",
  instructions_text: "", observation_notes: "", safety_notes: "", activity_kind: "outdoor",
};

/** Shared constant: the session store compares and persists the value, it never mutates it. */
export const BLANK_LESSON: LessonContent = {
  locale: "vi-VN",
  title: "",
  topic: "",
  target_age_band_ref: "",
  target_age_band_version: 0,
  objectives: [""],
  drawing_subject: "",
  drawing_steps_text: "",
  subject_learning_notes: "",
  script_direction: null,
  script_following_allowed: false,
  activities: [blankActivity],
};

export const blankActivityDraft = (): LessonActivity => ({ ...blankActivity });

export type LessonAiOptions = {
  ageMonths: string;
  activityCount: string;
  activityKind: LessonActivity["activity_kind"];
};

export const DEFAULT_AI_OPTIONS: LessonAiOptions = { ageMonths: "", activityCount: "1", activityKind: "outdoor" };

/** "none": typed by hand. "pending": AI text not yet confirmed. "confirmed": the Teacher reviewed it. */
export type LessonAiReview = "none" | "pending" | "confirmed";

export function middleAgeMonths(bandRef: string): number | null {
  const match = TEACHER_AGE_BANDS.find((band) => band.ref === bandRef)?.ref.match(/^age-(\d+)-(\d+)-/);
  return match ? Math.round((Number(match[1]) + Number(match[2])) / 2) : null;
}

export type LessonAiErrors = Partial<Record<"topic" | "drawingSubject" | "ageBand" | "objectives" | "ageMonths" | "activityCount", string>>;

export function buildSuggestionInput(
  content: LessonContent,
  options: LessonAiOptions,
): { input: TeacherLessonSuggestionInput; errors: null } | { input: null; errors: LessonAiErrors } {
  const errors: LessonAiErrors = {};
  const topic = content.topic.trim();
  const drawingSubject = content.drawing_subject.trim();
  const objectives = content.objectives.flatMap((line) => line.split(";")).map((value) => value.trim()).filter(Boolean);
  const middle = middleAgeMonths(content.target_age_band_ref);
  const age = options.ageMonths.trim() ? Number(options.ageMonths) : middle;
  const count = Number(options.activityCount);
  if (!topic) errors.topic = "Nhập chủ đề.";
  if (!drawingSubject) errors.drawingSubject = "Nhập đối tượng cần vẽ.";
  if (middle === null) errors.ageBand = "Chọn nhóm tuổi.";
  else if (age === null || !Number.isInteger(age) || teacherAgeBandForMonths(age)?.ref !== content.target_age_band_ref) {
    errors.ageMonths = "Tuổi cụ thể phải nằm trong nhóm tuổi đã chọn.";
  }
  if (objectives.length < 1 || objectives.length > 4) errors.objectives = "AI cần từ 1 đến 4 mục tiêu.";
  else if (objectives.some((objective) => [...objective].length > 1000)) errors.objectives = "Mỗi mục tiêu tối đa 1.000 ký tự.";
  if (!Number.isInteger(count) || count < 1 || count > 6) errors.activityCount = "Số hoạt động từ 1–6.";
  if (Object.keys(errors).length > 0 || age === null) return { input: null, errors };
  return {
    errors: null,
    input: {
      topic,
      target_age_months: age,
      objectives,
      drawing_subject: drawingSubject,
      activity_count: count,
      activity_kind: options.activityKind,
      script_following_allowed: false,
      script_direction: null,
    },
  };
}

function splitSteps(value: unknown): string[] {
  if (typeof value !== "string") return [];
  return value
    .split(/\r?\n|\s*;\s*|(?<=\.)\s+(?=\d+[.)])/)
    .map((item) => item.replace(/^\s*(?:\d+[.)]|[-•])\s*/, "").trim())
    .filter(Boolean);
}

function splitNotes(value: unknown): string[] {
  if (typeof value !== "string") return [];
  return value
    .split(/\r?\n|\s*;\s*/)
    .flatMap((line) => line.split(/(?<!\S)(?=\d+[.)]\s+)/))
    .map((item) => item.trim())
    .filter((item) => item && !/^\d+[.)]$/.test(item))
    .map((item) => item.replace(/^(?:\d+[.)]\s+|[-*•‣◦]\s*)/, "").trim())
    .filter(Boolean);
}

const text = (value: unknown): string => (typeof value === "string" ? value : "");

/** Puts a suggestion into the lesson form. What the Teacher already typed as input is kept. */
export function applySuggestion(
  content: LessonContent,
  suggestion: Record<string, unknown>,
  input: TeacherLessonSuggestionInput,
): LessonContent {
  const activities = Array.isArray(suggestion.activities)
    ? (suggestion.activities as Array<Record<string, unknown>>).map((activity): LessonActivity => ({
        title: text(activity.title),
        objective: text(activity.objective),
        materials_text: text(activity.materials_text),
        preparation_text: text(activity.preparation_text),
        instructions_text: text(activity.instructions_text),
        observation_notes: text(activity.observation_notes),
        safety_notes: text(activity.safety_notes),
        activity_kind: (activity.activity_kind as LessonActivity["activity_kind"] | undefined) ?? input.activity_kind,
      }))
    : [];
  return {
    ...content,
    title: content.title.trim() ? content.title : (text(suggestion.title) || input.topic).slice(0, 160),
    drawing_steps_text: splitSteps(suggestion.drawing_steps_text)
      .map((action, index) => `Bước ${index + 1}: ${action} — vị trí: ${DEFAULT_PLACEMENT}`)
      .join("\n"),
    subject_learning_notes: splitNotes(suggestion.subject_learning_notes).join("\n"),
    script_direction: text(suggestion.script_direction) || content.script_direction,
    activities: activities.length > 0 ? activities : content.activities,
  };
}

export function hasGeneratedSections(content: LessonContent): boolean {
  return Boolean(
    content.drawing_steps_text.trim() ||
    content.subject_learning_notes.trim() ||
    content.activities.some((activity) => activity.title.trim() || activity.instructions_text.trim()),
  );
}
