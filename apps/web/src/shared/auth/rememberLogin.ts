/**
 * "Remember login" marker. Only the portal role and a timestamp are stored: never a
 * password or token. Firebase keeps the identity itself (local persistence) when the
 * user opts in; this marker lets the portal restore its role view after a restart.
 */
const REMEMBER_KEY = "s2l-web-remember-v1";
export const REMEMBER_MAX_AGE_MS = 30 * 24 * 60 * 60 * 1000;

export type RememberedLogin = { role: "TEACHER" | "MANAGER" | "ADMIN"; savedAt: number };

function storage(): Storage | null {
  try { return typeof window === "undefined" ? null : window.localStorage; } catch { return null; }
}

export function saveRememberedLogin(role: RememberedLogin["role"], now: number = Date.now()): void {
  try { storage()?.setItem(REMEMBER_KEY, JSON.stringify({ role, savedAt: now } satisfies RememberedLogin)); } catch { /* storage unavailable */ }
}

export function clearRememberedLogin(): void {
  try { storage()?.removeItem(REMEMBER_KEY); } catch { /* storage unavailable */ }
}

export function readRememberedLogin(now: number = Date.now()): RememberedLogin | null {
  const store = storage();
  if (!store) return null;
  try {
    const raw = store.getItem(REMEMBER_KEY);
    if (!raw) return null;
    const value = JSON.parse(raw) as Partial<RememberedLogin> | null;
    const valid = (value?.role === "TEACHER" || value?.role === "MANAGER" || value?.role === "ADMIN")
      && typeof value.savedAt === "number" && now - value.savedAt >= 0 && now - value.savedAt <= REMEMBER_MAX_AGE_MS;
    if (!valid) { store.removeItem(REMEMBER_KEY); return null; }
    return value as RememberedLogin;
  } catch {
    try { store.removeItem(REMEMBER_KEY); } catch { /* ignore */ }
    return null;
  }
}
