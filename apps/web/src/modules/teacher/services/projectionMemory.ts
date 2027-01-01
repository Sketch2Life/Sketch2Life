// The server has no read of a class projection confirmation, so this tab remembers it for the exact
// video version. It only skips the repeated question: the server still decides who may play.
export interface RememberedConfirmation { confirmed_at: string; plan: { is_current: boolean } }

// Run and video ids stay out of browser storage on the class view, so the key holds a digest.
const digest = (text: string) => [...text].reduce((hash, char) => Math.imul(hash ^ char.charCodeAt(0), 16777619) >>> 0, 2166136261).toString(36);
const key = (occurrenceId: string, runId: string, generationId: string) =>
  `s2l.teacher.projection.${digest(`${occurrenceId}.${runId}.${generationId}`)}`;

export function rememberConfirmation(occurrenceId: string, runId: string, generationId: string, value: RememberedConfirmation): void {
  const kept = { confirmed_at: value.confirmed_at, plan: { is_current: value.plan.is_current } };
  try { window.sessionStorage.setItem(key(occurrenceId, runId, generationId), JSON.stringify(kept)); } catch { /* storage is optional */ }
}

export function recalledConfirmation(occurrenceId: string, runId: string, generationId: string): RememberedConfirmation | null {
  try {
    const value = JSON.parse(window.sessionStorage.getItem(key(occurrenceId, runId, generationId)) ?? "null") as RememberedConfirmation | null;
    return typeof value?.confirmed_at === "string" && typeof value.plan?.is_current === "boolean" ? value : null;
  } catch { return null; }
}

export function forgetConfirmation(occurrenceId: string, runId: string, generationId: string): void {
  try { window.sessionStorage.removeItem(key(occurrenceId, runId, generationId)); } catch { /* storage is optional */ }
}
