import { act, cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { BUNDLED_FAMILIES } from "../canvasFontFaces";
import { CANVAS_FONT_FAMILIES, CANVAS_LINE_HEIGHT, TEXT_PRESETS, firstFamily } from "../canvasFonts";
import { newText } from "../canvasModel";
import { useFontsReady } from "../useFontsReady";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

function Probe({ onValue }: { onValue: (n: number) => void }) { onValue(useFontsReady()); return null; }

describe("canvas fonts", () => {
  it("all three font families resolve to a stack whose first family has a Vietnamese face", () => {
    const vietnameseSerif = ["Noto Serif", "Georgia"];
    expect(firstFamily(CANVAS_FONT_FAMILIES.SANS)).toBe("Be Vietnam Pro");
    expect(firstFamily(CANVAS_FONT_FAMILIES.ROUNDED)).toBe("Baloo 2");
    expect([...BUNDLED_FAMILIES, ...vietnameseSerif]).toContain(firstFamily(CANVAS_FONT_FAMILIES.SERIF));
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

  it("useFontsReady bumps once after the families load, and tolerates a missing document.fonts", async () => {
    const load = vi.fn((_font: string, _text?: string) => Promise.resolve([]));
    Object.defineProperty(document, "fonts", { configurable: true, value: { load } });
    const seen: number[] = [];
    await act(async () => { render(<Probe onValue={(n) => seen.push(n)} />); });
    expect(load).toHaveBeenCalledWith('700 32px "Baloo 2"', expect.stringContaining("Ấ"));
    expect(seen[0]).toBe(0);
    expect(seen[seen.length - 1]).toBe(1);
    expect(seen.filter((n) => n === 1).length).toBeGreaterThan(0);
    cleanup();
    Object.defineProperty(document, "fonts", { configurable: true, value: undefined });
    const none: number[] = [];
    await act(async () => { render(<Probe onValue={(n) => none.push(n)} />); });
    expect(none.every((n) => n === 0)).toBe(true);
  });
});
