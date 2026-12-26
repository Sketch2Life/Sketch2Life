/** Label of the School Manager's reason for returning a lesson (FEAT-116 follow-up 2). */
export const LESSON_RETURN_REASON_LABEL = "Lý do Quản lý trường trả về";

/**
 * The reason to show for a lesson version, or "" when there is none to show.
 * The backend sends it to the lesson author only, and only while the version is returned;
 * the state is checked here too, so a stale reason never stays next to a newer state.
 */
export function lessonReturnReason(
  version: { review_state: string; review_decision_reason?: string | null } | null | undefined,
): string {
  if (!version || version.review_state !== "CHANGES_REQUESTED") return "";
  return typeof version.review_decision_reason === "string" ? version.review_decision_reason.trim() : "";
}

/** The reason as the School Manager typed it: line breaks kept, long words wrapped. */
export function LessonReturnReasonText({ reason }: { reason: string }) {
  return <span style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>{reason}</span>;
}
