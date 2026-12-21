import { describe, expect, it } from "vitest";
import { cleanTopic, DECK_THEMES, LESSON_DECKS, lineCount } from "../canvasDecks";
import { MAX_ELEMENTS, isCanvasElement } from "../canvasTypes";
import type { CanvasBlock, CanvasElement } from "../canvasTypes";

const DIACRITICS = "con mèo ấ ệ ữ ở Ợ Ắ Ằ Ẳ Ẵ Ặ";
const longest = "x".repeat(40);

const build = (deckIndex: number, topic: string, themeIndex = 0): CanvasBlock[] =>
  LESSON_DECKS[deckIndex].build({ topic, themeId: DECK_THEMES[themeIndex].id });
const texts = (slides: CanvasBlock[]) =>
  slides.flatMap((s) => s.elements.filter((e): e is Extract<CanvasElement, { type: "TEXT" }> => e.type === "TEXT"));

const luminance = (hex: string) => {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
const contrast = (a: string, b: string) => {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
};

describe("lesson decks", () => {
  it("all decks have the stated slide counts", () => {
    expect(LESSON_DECKS.map((d) => d.name)).toEqual(["Vẽ theo từng bước", "Quan sát và gọi tên", "Ôn tập vui"]);
    expect(LESSON_DECKS.map((d) => d.slideCount)).toEqual([8, 7, 6]);
    LESSON_DECKS.forEach((d, i) => expect(build(i, "con mèo")).toHaveLength(d.slideCount));
  });

  it("every element validates for every deck and theme", () => {
    LESSON_DECKS.forEach((_, di) => DECK_THEMES.forEach((_t, ti) => {
      build(di, DIACRITICS, ti).forEach((slide) => {
        expect(slide.type).toBe("CANVAS");
        expect(slide.background).toMatch(/^#[0-9A-F]{6}$/i);
        expect(slide.elements.length).toBeLessThanOrEqual(MAX_ELEMENTS);
        slide.elements.forEach((el) => {
          expect(isCanvasElement(el)).toBe(true);
          expect(el.x).toBeGreaterThanOrEqual(0);
          expect(el.y).toBeGreaterThanOrEqual(0);
          expect(el.x + el.w).toBeLessThanOrEqual(1280);
          expect(el.y + el.h).toBeLessThanOrEqual(720);
          if (el.type === "TEXT") {
            expect(el.font_size).toBeGreaterThanOrEqual(24);
            expect(el.font_size).toBeLessThanOrEqual(200);
            expect(el.text.length).toBeLessThanOrEqual(600);
            expect(el.color).toMatch(/^#[0-9A-F]{6}$/i);
          }
        });
      });
    }));
  });

  it("topic fills titles, step titles and questions with diacritics intact", () => {
    const a = texts(build(0, "con mèo")).map((t) => t.text);
    expect(a).toContain("Hôm nay chúng ta vẽ con mèo");
    expect(a).toContain("Con mèo của con rất đẹp");
    expect(a).toContain("Bước 1");
    expect(a.some((t) => t.includes("Vẽ hình lớn nhất của con mèo trước"))).toBe(true);
    expect(a.filter((t) => t === "Bấm để chọn ảnh").length).toBeGreaterThan(8);
    expect(texts(build(1, "con mèo")).some((t) => t.text.includes("con mèo") && t.text.includes("?"))).toBe(true);
    expect(texts(build(2, "con mèo")).map((t) => t.text)).toContain("Ôn tập: con mèo");
    expect(texts(build(2, "con mèo")).map((t) => t.text)).toContain("Con hãy vẽ con mèo");
    expect(texts(build(0, DIACRITICS)).some((t) => t.text.includes(DIACRITICS))).toBe(true);
  });

  it("cleanTopic trims collapses strips and truncates, empty becomes the default", () => {
    expect(cleanTopic("  con \n  mèo\t ")).toBe("con mèo");
    expect(cleanTopic("a\u0000b\u0007c")).toBe("abc");
    expect(cleanTopic("<b>mèo</b>")).toBe("bmèo/b");
    expect(cleanTopic("x".repeat(60))).toHaveLength(40);
    expect(cleanTopic("")).toBe("bài vẽ");
    expect(cleanTopic("   ")).toBe("bài vẽ");
    expect(cleanTopic("<>")).toBe("bài vẽ");
  });

  it("topic containing {topic} or tags leaves no token or markup", () => {
    for (const raw of ["{topic}", "{Topic} <script>alert(1)</script>", "<img src=x onerror=1>", "", "a ${x} {{topic}}"]) {
      LESSON_DECKS.forEach((_, di) => {
        const all = texts(build(di, raw)).map((t) => t.text).join("\n");
        expect(all).not.toMatch(/\{topic\}/i);
        expect(all).not.toMatch(/[<>]/);
      });
    }
    // Insertion only, no template evaluation: a "$" sequence is plain text, braces are dropped by cleanTopic.
    expect(texts(build(0, "a ${x}")).some((t) => t.text.includes("a $x"))).toBe(true);
    expect(cleanTopic("{topic} {{Topic}}")).toBe("topic Topic");
  });

  it("no text overflows its box by the estimate", () => {
    for (const topic of ["con mèo", longest, "bài vẽ", DIACRITICS.repeat(2).slice(0, 40)]) {
      LESSON_DECKS.forEach((_, di) => DECK_THEMES.forEach((_t, ti) => {
        texts(build(di, topic, ti)).forEach((t) => {
          expect(lineCount(t.text, t.font_size, t.w) * t.font_size * 1.3, `${t.text} @${t.font_size}`).toBeLessThanOrEqual(t.h);
        });
      }));
    }
  });

  it("ink contrast is at least 4.5 on every theme", () => {
    expect(DECK_THEMES).toHaveLength(5);
    DECK_THEMES.forEach((t) => {
      [t.bg, t.surface, t.primary, t.accent, t.ink].forEach((c) => expect(c).toMatch(/^#[0-9A-F]{6}$/i));
      expect(contrast(t.ink, t.bg)).toBeGreaterThanOrEqual(4.5);
      expect(contrast(t.ink, t.surface)).toBeGreaterThanOrEqual(4.5);
      expect(contrast(t.ink, t.primary)).toBeGreaterThanOrEqual(4.5);
    });
  });

  it("ids are unique within a slide and fresh on every build", () => {
    LESSON_DECKS.forEach((_, di) => {
      const first = build(di, "con mèo");
      const second = build(di, "con mèo");
      first.forEach((s) => expect(new Set(s.elements.map((e) => e.id)).size).toBe(s.elements.length));
      const ids = new Set(first.flatMap((s) => s.elements.map((e) => e.id)));
      second.forEach((s) => s.elements.forEach((e) => expect(ids.has(e.id)).toBe(false)));
    });
  });

  it("a normal topic keeps the nominal sizes, shrinking is only a long-topic fallback", () => {
    const a = build(0, "con mèo");
    expect(texts([a[0]])[0].font_size).toBe(72);
    expect(texts([a[0]])[1].font_size).toBeGreaterThanOrEqual(28);
    LESSON_DECKS.forEach((_, di) => build(di, "con mèo").forEach((s) => texts([s]).forEach((t) => {
      if (t.text === "Bấm để chọn ảnh") return expect(t.font_size).toBe(24);
      expect(t.font_size, t.text).toBeGreaterThanOrEqual(28);
      if (t.y <= 48 && t.bold) expect(t.font_size, t.text).toBeGreaterThanOrEqual(64);
    })));
  });

  it("copy is topic-neutral: no animal body parts outside the fixed parts slides (the safety slide talks about the child's own eyes)", () => {
    const parts = /đầu|mắt|mũi|đuôi|chân|thân/i;
    const sunflower = "hoa hướng dương";
    const a = build(0, sunflower);
    a.forEach((s, i) => { if (i !== 2) texts([s]).forEach((t) => expect(t.text, t.text).not.toMatch(parts)); });
    texts([a[3]]).forEach((t) => expect(t.text).not.toMatch(/làm đầu/));
    expect(texts([a[3]]).some((t) => t.text.includes("Vẽ hình lớn nhất của hoa hướng dương trước"))).toBe(true);
    build(1, sunflower).forEach((s, i) => { if (i !== 3 && i !== 6) texts([s]).forEach((t) => expect(t.text, t.text).not.toMatch(parts)); });
    build(2, sunflower).forEach((s) => texts([s]).forEach((t) => expect(t.text, t.text).not.toMatch(parts)));
    const words = texts([build(1, sunflower)[4]]).map((t) => t.text);
    expect(words).toContain("Hình tròn");
    expect(words).toContain("Con tìm hình tròn ở hoa hướng dương");
  });

  it("builds from the raw 60-character topic and strips before collapsing", () => {
    const raw = "  " + "ab ".repeat(20);
    LESSON_DECKS.forEach((d, di) => expect(build(di, raw)).toHaveLength(d.slideCount));
    expect(cleanTopic("con<>  mèo")).toBe("con mèo");
    expect(cleanTopic("mèo")).toBe(cleanTopic("mèo"));
  });
});
