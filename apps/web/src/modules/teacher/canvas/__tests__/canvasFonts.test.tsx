/// <reference types="node" />
import { readFileSync } from "node:fs";
import { act, cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { CANVAS_LINE_HEIGHT, FONT_CATALOG, FONT_STACK, TEXT_PRESETS, firstFamily, fontOf, fontSpecs, matchesFontName } from "../canvasFonts";
import { FONT_FAMILIES, type CanvasText } from "../canvasTypes";
import { newText } from "../canvasModel";
import { resetFontsLoadedForTests, useFontsReady, whenFontsLoaded } from "../useFontsReady";

afterEach(() => { resetFontsLoadedForTests(); cleanup(); vi.unstubAllGlobals(); });

const BALOO_BOLD = ['700 32px "Baloo 2"'];
function Probe({ onValue, specs = BALOO_BOLD }: { onValue: (n: number) => void; specs?: string[] }) { onValue(useFontsReady(specs)); return null; }

describe("canvas fonts", () => {
  it("the catalog holds exactly the 18 contract ids, each under its own name with a fallback stack", () => {
    expect(Object.keys(FONT_CATALOG).sort()).toEqual([...FONT_FAMILIES].sort());
    expect(new Set(Object.values(FONT_CATALOG).map((f) => f.name)).size).toBe(18);
    for (const f of Object.values(FONT_CATALOG)) {
      expect(firstFamily(f.stack)).toBe(f.name);
      expect(f.stack.endsWith(FONT_STACK[f.fallback].split(",").at(-1)!)).toBe(true);
    }
    expect(FONT_CATALOG.LORA).toMatchObject({ name: "Lora", fallback: "SERIF" });
    expect(FONT_CATALOG.PACIFICO.fallback).toBe("ROUNDED");
  });

  it("every catalog font ships Vietnamese and latin faces (regular, and bold/italic where the package has them)", () => {
    const css = readFileSync("src/modules/teacher/canvas/canvasFontFaces.ts", "utf8");
    for (const f of Object.values(FONT_CATALOG)) {
      const pkg = f.name.toLowerCase().replace(/ /g, "-");
      for (const file of ["400", "700", "400-italic", "700-italic"]) {
        for (const subset of ["latin", "vietnamese"]) {
          const exists = (() => { try { readFileSync(`node_modules/@fontsource/${pkg}/${subset}-${file}.css`); return true; } catch { return false; } })();
          expect([pkg, subset, file, css.includes(`@fontsource/${pkg}/${subset}-${file}.css`)]).toEqual([pkg, subset, file, exists]);
        }
      }
    }
  });

  it("an element without font_family draws the face derived from its old font; SERIF is the bundled Noto Serif", () => {
    expect(fontOf({ font: "SANS" })).toBe("BE_VIETNAM_PRO");
    expect(fontOf({ font: "ROUNDED" })).toBe("BALOO_2");
    expect(fontOf({ font: "SERIF" })).toBe("NOTO_SERIF");
    expect(fontOf({ font: "SERIF", font_family: "LORA" })).toBe("LORA");
    expect(FONT_CATALOG.NOTO_SERIF.stack).toBe(FONT_STACK.SERIF);
    expect(FONT_CATALOG.BE_VIETNAM_PRO.stack).toBe(FONT_STACK.SANS);
    expect(FONT_CATALOG.BALOO_2.stack).toBe(FONT_STACK.ROUNDED);
  });

  it("lists one load per face a slide uses: family, weight and italic", () => {
    const t = (patch: Partial<CanvasText>) => ({ ...newText(), ...patch });
    expect(fontSpecs([t({ font_family: "LORA", italic: true }), t({ font_family: "LORA", bold: true }), t({ font_family: "LORA", bold: true })]))
      .toEqual(['700 32px "Lora"', 'italic 400 32px "Lora"'].sort());
    expect(fontSpecs([])).toEqual([]);
    expect(fontSpecs([{ id: "v", type: "VIDEO", x: 0, y: 0, w: 1, h: 1, rotation: 0, url: "u" }])).toEqual(['400 32px "Be Vietnam Pro"']);
  });

  it("font name search ignores case and diacritics", () => {
    expect(matchesFontName("Playfair Display", "  PLÂY ")).toBe(true);
    expect(matchesFontName("Dancing Script", "đan")).toBe(true);
    expect(matchesFontName("Lora", "mali")).toBe(false);
  });

  it("loads only the asked faces, with sample text from both the latin and the Vietnamese subset", async () => {
    const load = vi.fn((_font: string, _text?: string) => Promise.resolve([]));
    Object.defineProperty(document, "fonts", { configurable: true, value: { load } });
    await whenFontsLoaded(['400 32px "Mali"']);
    expect(load.mock.calls).toEqual([['400 32px "Mali"', expect.any(String)]]);
    expect(load.mock.calls[0][1]).toMatch(/[A-Za-z]/);
    expect(load.mock.calls[0][1]).toContain("Ẵ");
  });

  it("never hangs: it gives up after 2 s and survives a failed load", async () => {
    vi.useFakeTimers();
    Object.defineProperty(document, "fonts", { configurable: true, value: { load: vi.fn(() => new Promise(() => {})) } });
    let done = false;
    void whenFontsLoaded(['400 32px "Itim"']).then(() => { done = true; });
    await vi.advanceTimersByTimeAsync(1999);
    expect(done).toBe(false);
    await vi.advanceTimersByTimeAsync(1);
    expect(done).toBe(true);
    vi.useRealTimers();
    resetFontsLoadedForTests();
    const load = vi.fn(() => Promise.reject(new Error("offline")));
    Object.defineProperty(document, "fonts", { configurable: true, value: { load } });
    await whenFontsLoaded(['400 32px "Itim"']);
    await whenFontsLoaded(['400 32px "Itim"']);
    expect(load).toHaveBeenCalledTimes(2); // a failed face is tried again
  });

  it("a font added to the slide is loaded and counted", async () => {
    const load = vi.fn((_font: string, _text?: string) => Promise.resolve([]));
    Object.defineProperty(document, "fonts", { configurable: true, value: { load } });
    const seen: number[] = [];
    const view = await act(async () => render(<Probe onValue={(n) => seen.push(n)} />));
    await act(async () => view.rerender(<Probe specs={[...BALOO_BOLD, '400 32px "Lora"']} onValue={(n) => seen.push(n)} />));
    expect(load.mock.calls.map((c) => c[0])).toEqual([...BALOO_BOLD, '400 32px "Lora"']);
    expect(seen.at(-1)).toBe(2);
  });

  it("the shared line height is 1.25 (the phone uses the same number)", () => {
    expect(CANVAS_LINE_HEIGHT).toBe(1.25);
  });

  it("the presets create text with the stated size and weight", () => {
    expect(TEXT_PRESETS).toEqual({ heading: { font_size: 64, bold: true }, subheading: { font_size: 40, bold: true }, body: { font_size: 28, bold: false } });
    for (const key of ["heading", "subheading", "body"] as const) {
      const t = newText(undefined, key);
      expect(t.font_size).toBe(TEXT_PRESETS[key].font_size);
      expect(t.bold).toBe(TEXT_PRESETS[key].bold);
      expect(t.h).toBeGreaterThanOrEqual(Math.ceil(t.font_size * CANVAS_LINE_HEIGHT));
    }
  });

  it("useFontsReady counts exactly one bump after the families load", async () => {
    const load = vi.fn((_font: string, _text?: string) => Promise.resolve([]));
    Object.defineProperty(document, "fonts", { configurable: true, value: { load } });
    const seen: number[] = [];
    await act(async () => { render(<Probe onValue={(n) => seen.push(n)} />); });
    expect(load).toHaveBeenCalledWith('700 32px "Baloo 2"', expect.stringContaining("Ấ"));
    expect(seen[0]).toBe(0);
    expect(seen.at(-1)).toBe(1);
    expect(new Set(seen)).toEqual(new Set([0, 1]));
    expect(seen.filter((n) => n === 1).length).toBe(1); // one render with the bumped value
  });

  it("an already-loaded mount starts ready: no new load, no bump, no extra render", async () => {
    const load = vi.fn((_font: string, _text?: string) => Promise.resolve([]));
    Object.defineProperty(document, "fonts", { configurable: true, value: { load } });
    await act(async () => { render(<Probe onValue={() => {}} />); });
    cleanup();
    load.mockClear();
    const seen: number[] = [];
    await act(async () => { render(<Probe onValue={(n) => seen.push(n)} />); });
    expect(load).not.toHaveBeenCalled();
    expect(seen).toEqual([0]);
  });

  it("tolerates a missing document.fonts", async () => {
    Object.defineProperty(document, "fonts", { configurable: true, value: undefined });
    const none: number[] = [];
    await act(async () => { render(<Probe onValue={(n) => none.push(n)} />); });
    expect(none).toEqual([0]);
  });
});
