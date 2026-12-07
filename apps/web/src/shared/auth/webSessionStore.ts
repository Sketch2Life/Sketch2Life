const KEY = "s2l-web-session-id";
export const SUPERSEDED_EVENT = "s2l-session-superseded";
let pending: string | undefined;
export function dispatchSuperseded(claimedAt?: string) {
  pending = claimedAt ?? pending ?? "";
  window.dispatchEvent(new CustomEvent(SUPERSEDED_EVENT, { detail: { claimedAt } }));
}
export function takeSuperseded() { const value = pending; pending = undefined; return value; }
export function clearWebSession() {
  try { localStorage.removeItem(KEY); sessionStorage.removeItem(KEY); } catch { /* storage unavailable */ }
  pending = undefined;
}
export function createWebSession(remember: boolean) {
  clearWebSession();
  const id = crypto.randomUUID().replaceAll("-", "");
  try { (remember ? localStorage : sessionStorage).setItem(KEY, id); } catch { /* best effort */ }
  return id;
}
export function webSessionHeaders(): Record<string, string> {
  try { const id = sessionStorage.getItem(KEY) ?? localStorage.getItem(KEY); return id ? { "X-Web-Session-Id": id } : {}; } catch { return {}; }
}
