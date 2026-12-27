import { afterEach, describe, expect, it } from "vitest";
import { CLIPBOARD_MESSAGES, MAX_CLIPBOARD_BYTES, SLIDE_CLIPBOARD_KEY, copySlides, readSlides } from "../slideClipboard";
import type { CanvasBlock } from "../canvasTypes";

const slideA: CanvasBlock = {
  type: "CANVAS", background: "#FFF4CC",
  elements: [
    { id: "t1", type: "TEXT", x: 10, y: 10, w: 400, h: 80, rotation: 0, text: "Vẽ con mèo ấ ệ ữ", font: "ROUNDED", font_size: 40, bold: true, italic: false, align: "left", color: "#1F2937" },
    { id: "s1", type: "SHAPE", shape: "ELLIPSE", x: 500, y: 100, w: 200, h: 200, rotation: 0, fill: "#FFB74D", stroke: "#1F2937", stroke_width: 4, radius: 0 },
  ],
};
const slideB: CanvasBlock = { type: "CANVAS", background: "#DCEEFF", elements: [{ ...slideA.elements[1], id: "s2" }] };
const put = (value: unknown) => window.localStorage.setItem(SLIDE_CLIPBOARD_KEY, typeof value === "string" ? value : JSON.stringify(value));

afterEach(() => window.localStorage.removeItem(SLIDE_CLIPBOARD_KEY));

describe("slide clipboard", () => {
  it("slide clipboard round-trips and remaps ids", () => {
    expect(copySlides([slideA, slideB], ["Mở đầu", "Bước 1"])).toEqual({ ok: true, count: 2 });
    const stored = JSON.parse(window.localStorage.getItem(SLIDE_CLIPBOARD_KEY)!);
    expect(stored).toMatchObject({ v: 1, kind: "sketch2life-slides" });
    expect(stored.slides).toHaveLength(2);
    const read = readSlides();
    if (!read.ok) throw new Error(read.reason);
    expect(read.slides).toHaveLength(2);
    expect(read.titles).toEqual(["Mở đầu", "Bước 1"]);
    expect(read.slides[0].background).toBe("#FFF4CC");
    const text = read.slides[0].elements[0];
    expect(text.type === "TEXT" && text.text).toBe("Vẽ con mèo ấ ệ ữ");
    // Same layout, new ids, and two reads never share ids.
    expect(read.slides[0].elements.map(({ id: _id, ...rest }) => rest)).toEqual(slideA.elements.map(({ id: _id, ...rest }) => rest));
    const ids = read.slides.flatMap((s) => s.elements.map((e) => e.id));
    expect(ids.some((id) => ["t1", "s1", "s2"].includes(id))).toBe(false);
    const again = readSlides();
    if (!again.ok) throw new Error(again.reason);
    const second = again.slides.flatMap((s) => s.elements.map((e) => e.id));
    expect(second.some((id) => ids.includes(id))).toBe(false);
    // The source is never mutated.
    expect(slideA.elements[0].id).toBe("t1");
  });

  it("readSlides refuses corrupt, newer-version and oversize payloads with the reason", () => {
    expect(readSlides()).toEqual({ ok: false, reason: "EMPTY" });
    put("{not json");
    expect(readSlides()).toEqual({ ok: false, reason: "CORRUPT" });
    put({ v: 1, kind: "something-else", slides: [slideA] });
    expect(readSlides()).toEqual({ ok: false, reason: "CORRUPT" });
    put({ v: 1, kind: "sketch2life-slides", slides: [{ ...slideA, elements: [{ id: "x", type: "TEXT" }] }] });
    expect(readSlides()).toEqual({ ok: false, reason: "CORRUPT" });
    put({ v: 1, kind: "sketch2life-slides", slides: [{ ...slideA, background: "red" }] });
    expect(readSlides()).toEqual({ ok: false, reason: "CORRUPT" });
    put({ v: 1, kind: "sketch2life-slides", slides: [] });
    expect(readSlides()).toEqual({ ok: false, reason: "EMPTY" });
    put({ v: 2, kind: "sketch2life-slides", slides: [slideA] });
    expect(readSlides()).toEqual({ ok: false, reason: "NEWER_VERSION" });
    put("x".repeat(MAX_CLIPBOARD_BYTES + 1));
    expect(readSlides()).toEqual({ ok: false, reason: "TOO_LARGE" });
    for (const reason of ["EMPTY", "CORRUPT", "NEWER_VERSION", "TOO_LARGE"] as const) expect(CLIPBOARD_MESSAGES[reason]).toMatch(/slide/i);
  });

  it("copying refuses nothing and too much, leaving the stored slides alone", () => {
    copySlides([slideA]);
    const before = window.localStorage.getItem(SLIDE_CLIPBOARD_KEY);
    expect(copySlides([])).toEqual({ ok: false, reason: "EMPTY" });
    const huge: CanvasBlock = { ...slideA, elements: Array.from({ length: 60 }, (_, i) => ({ ...slideA.elements[0], id: `e${i}`, text: "ư".repeat(600) })) };
    expect(copySlides(Array.from({ length: 8 }, () => huge))).toEqual({ ok: false, reason: "TOO_LARGE" });
    expect(window.localStorage.getItem(SLIDE_CLIPBOARD_KEY)).toBe(before);
  });
});
