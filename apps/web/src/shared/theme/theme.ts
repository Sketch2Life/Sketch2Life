/** Light / dark / system colour theme, persisted in localStorage and applied as `data-theme`. */
export type ThemeMode = "light" | "dark" | "system";
export type ResolvedTheme = "light" | "dark";

export const THEME_STORAGE_KEY = "s2l-theme-mode";
/** Portals that must always stay light (the Parent portal). */
const LIGHT_ONLY_PORTALS = new Set(["parent"]);
const listeners = new Set<() => void>();

export function isThemeMode(value: unknown): value is ThemeMode {
  return value === "light" || value === "dark" || value === "system";
}

export function readThemeMode(): ThemeMode {
  try {
    const value = window.localStorage.getItem(THEME_STORAGE_KEY);
    return isThemeMode(value) ? value : "system";
  } catch {
    return "system";
  }
}

function systemPrefersDark(): boolean {
  try { return typeof window.matchMedia === "function" && window.matchMedia("(prefers-color-scheme: dark)").matches; } catch { return false; }
}

export function resolveTheme(mode: ThemeMode = readThemeMode()): ResolvedTheme {
  if (LIGHT_ONLY_PORTALS.has(document.documentElement.dataset.portal ?? "")) return "light";
  if (mode === "system") return systemPrefersDark() ? "dark" : "light";
  return mode;
}

/** Writes `data-theme` (and `color-scheme`) on <html>. Safe to call repeatedly. */
export function applyTheme(mode: ThemeMode = readThemeMode()): ResolvedTheme {
  const resolved = resolveTheme(mode);
  const root = document.documentElement;
  root.dataset.theme = resolved;
  root.style.colorScheme = resolved;
  return resolved;
}

export function setThemeMode(mode: ThemeMode): void {
  try { window.localStorage.setItem(THEME_STORAGE_KEY, mode); } catch { /* storage unavailable: keep in-memory behaviour */ }
  applyTheme(mode);
  listeners.forEach((listener) => listener());
}

export function subscribeTheme(listener: () => void): () => void {
  listeners.add(listener);
  return () => { listeners.delete(listener); };
}

/** Applies the stored theme now and follows system changes while the mode is "system". */
export function initTheme(): () => void {
  applyTheme();
  if (typeof window.matchMedia !== "function") return () => undefined;
  const query = window.matchMedia("(prefers-color-scheme: dark)");
  const onChange = () => { if (readThemeMode() === "system") { applyTheme("system"); listeners.forEach((listener) => listener()); } };
  query.addEventListener?.("change", onChange);
  return () => query.removeEventListener?.("change", onChange);
}
