import { act, cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { BUNDLED_FAMILIES, CANVAS_FONT_FAMILIES, VIETNAMESE_SYSTEM_SERIFS, CANVAS_LINE_HEIGHT, TEXT_PRESETS, firstFamily } from "../canvasFonts";
import { newText } from "../canvasModel";
import { resetFontsLoadedForTests, useFontsReady } from "../useFontsReady";

afterEach(() => { resetFontsLoadedForTests(); cleanup(); vi.unstubAllGlobals(); });

function Probe({ onValue }: { onValue: (n: number) => void }) { onValue(useFontsReady()); return null; }

describe("canvas fonts", () => {
  it("all three font families resolve to a stack whose first family has a Vietnamese face", () => {
    expect(firstFamily(CANVAS_FONT_FAMILIES.SANS)).toBe("Be Vietnam Pro");
    expect(firstFamily(CANVAS_FONT_FAMILIES.ROUNDED)).toBe("Baloo 2");
    expect([...BUNDLED_FAMILIES, ...VIETNAMESE_SYSTEM_SERIFS]).toContain(firstFamily(CANVAS_FONT_FAMILIES.SERIF));
    expect(firstFamily(CANVAS_FONT_FAMILIES.SERIF)).toBe("Noto Serif");
    expect(BUNDLED_FAMILIES).toContain(firstFamily(CANVAS_FONT_FAMILIES.SANS));
    expect(BUNDLED_FAMILIES).toContain(firstFamily(CANVAS_FONT_FAMILIES.ROUNDED));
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
