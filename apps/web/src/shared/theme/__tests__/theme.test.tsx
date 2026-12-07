import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { applyTheme, initTheme, readThemeMode, resolveTheme, setThemeMode, THEME_STORAGE_KEY } from "../theme";
import { ThemeToggle } from "../ThemeToggle";

function mockSystem(dark: boolean) {
  const listeners = new Set<() => void>();
  const query = { matches: dark, addEventListener: (_: string, cb: () => void) => listeners.add(cb), removeEventListener: (_: string, cb: () => void) => listeners.delete(cb) };
  vi.stubGlobal("matchMedia", vi.fn(() => query));
  return { flip: (value: boolean) => { query.matches = value; listeners.forEach((cb) => cb()); } };
}

beforeEach(() => { localStorage.clear(); delete document.documentElement.dataset.theme; delete document.documentElement.dataset.portal; });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe("theme module", () => {
  it("defaults to system and follows prefers-color-scheme", () => {
    mockSystem(true);
    expect(readThemeMode()).toBe("system");
    expect(applyTheme()).toBe("dark");
    expect(document.documentElement.dataset.theme).toBe("dark");
  });

  it("resolves light when the system is light", () => {
    mockSystem(false);
    expect(applyTheme()).toBe("light");
    expect(document.documentElement.dataset.theme).toBe("light");
  });

  it("persists an explicit choice and ignores garbage", () => {
    mockSystem(false);
    setThemeMode("dark");
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe("dark");
    expect(readThemeMode()).toBe("dark");
    expect(document.documentElement.dataset.theme).toBe("dark");
    localStorage.setItem(THEME_STORAGE_KEY, "purple");
    expect(readThemeMode()).toBe("system");
  });

  it("follows system changes only while the mode is system", () => {
    const system = mockSystem(false);
    const stop = initTheme();
    expect(document.documentElement.dataset.theme).toBe("light");
    system.flip(true);
    expect(document.documentElement.dataset.theme).toBe("dark");
    setThemeMode("light");
    system.flip(false); system.flip(true);
    expect(document.documentElement.dataset.theme).toBe("light");
    stop();
  });

  it("forced light stays light, natively too, under a dark OS preference", () => {
    mockSystem(true);
    setThemeMode("light");
    expect(document.documentElement.dataset.theme).toBe("light");
    expect(document.documentElement.style.colorScheme).toBe("light");
    expect(initTheme()).toBeTypeOf("function");
    expect(document.documentElement.dataset.theme).toBe("light");
  });

  it("no stylesheet or markup keys colours on prefers-color-scheme; data-theme is the only switch", () => {
    const sources = import.meta.glob("../../../**/*.{css,ts,tsx}", { query: "?raw", import: "default", eager: true }) as Record<string, string>;
    const hits = Object.entries(sources)
      .filter(([file, text]) => !/__tests__|\/theme\//.test(file) && /@media[^{]*prefers-color-scheme/.test(text))
      .map(([file]) => file);
    expect(hits).toEqual([]);
  });

  it("keeps the Parent portal light whatever the mode", () => {
    mockSystem(true);
    document.documentElement.dataset.portal = "parent";
    setThemeMode("dark");
    expect(resolveTheme("dark")).toBe("light");
    expect(document.documentElement.dataset.theme).toBe("light");
  });
});

describe("ThemeToggle", () => {
  it("switches mode and reports the pressed option", () => {
    mockSystem(false);
    render(<ThemeToggle />);
    expect(screen.getByRole("button", { name: "Theo hệ thống" }).getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(screen.getByRole("button", { name: "Tối" }));
    expect(screen.getByRole("button", { name: "Tối" }).getAttribute("aria-pressed")).toBe("true");
    expect(document.documentElement.dataset.theme).toBe("dark");
  });
});
