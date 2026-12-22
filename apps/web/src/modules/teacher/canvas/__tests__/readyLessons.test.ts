import { describe, expect, it } from "vitest";
import { READY_LESSONS, buildReadyLesson } from "../readyLessons";
import { DECK_THEMES, lineCount } from "../canvasDecks";
import { MAX_ELEMENTS, STAGE_H, STAGE_W, isCanvasElement } from "../canvasTypes";
import type { CanvasBlock, CanvasShape, CanvasText } from "../canvasTypes";

const texts = (slides: CanvasBlock[]) => slides.flatMap((s) => s.elements.filter((e): e is CanvasText => e.type === "TEXT"));
/** Vietnamese letters with stacked marks: a broken encoding or a stray normalisation would change them. */
const DIACRITICS = /[ăâêôơưđ]|[ạảãáàặẳẵắằậẩẫấầẹẻẽéèệểễếềịỉĩíìọỏõóòộổỗốồợởỡớờụủũúùựửữứừỵỷỹýỳ]/i;

describe("ready lesson library", () => {
  it("every ready lesson validates, has 6-8 slides, unique ids, no {topic} token, diacritics intact", () => {
    expect(READY_LESSONS.length).toBeGreaterThanOrEqual(6);
    const titles = READY_LESSONS.map((l) => l.title);
    for (const wanted of ["Vẽ con mèo", "Vẽ con cá", "Vẽ ngôi nhà", "Vẽ cái cây", "Vẽ ông mặt trời", "Vẽ quả táo"]) expect(titles).toContain(wanted);
    expect(new Set(READY_LESSONS.map((l) => l.id)).size).toBe(READY_LESSONS.length);
    for (const lesson of READY_LESSONS) {
      expect(lesson.ageHint).toMatch(/tuổi/);
      expect(lesson.summary.length).toBeGreaterThan(20);
      expect(DECK_THEMES.some((t) => t.id === lesson.themeId)).toBe(true);
      const slides = lesson.build();
      expect(slides.length, lesson.title).toBeGreaterThanOrEqual(6);
      expect(slides.length, lesson.title).toBeLessThanOrEqual(8);
      expect(lesson.slideCount).toBe(slides.length);
      const ids = slides.flatMap((s) => s.elements.map((e) => e.id));
      expect(new Set(ids).size).toBe(ids.length);
      for (const slide of slides) {
        expect(slide.type).toBe("CANVAS");
        expect(slide.background).toMatch(/^#[0-9A-F]{6}$/i);
        expect(slide.elements.length).toBeGreaterThan(0);
        expect(slide.elements.length).toBeLessThanOrEqual(MAX_ELEMENTS);
        for (const el of slide.elements) {
          expect(isCanvasElement(el), JSON.stringify(el)).toBe(true);
          expect(el.x).toBeGreaterThanOrEqual(0);
          expect(el.y).toBeGreaterThanOrEqual(0);
          expect(el.x + el.w).toBeLessThanOrEqual(STAGE_W);
          expect(el.y + el.h).toBeLessThanOrEqual(STAGE_H);
          if (el.type === "SHAPE") { expect(el.fill).toMatch(/^(none|#[0-9A-F]{6})$/i); expect(el.stroke).toMatch(/^(none|#[0-9A-F]{6})$/i); }
        }
      }
      const all = texts(slides);
      for (const t of all) {
        expect(t.font_size, t.text).toBeGreaterThanOrEqual(24);
        expect(t.font_size).toBeLessThanOrEqual(200);
        expect(t.text.length).toBeLessThanOrEqual(600);
        expect(t.text).toBe(t.text.normalize("NFC"));
        expect(t.text).not.toMatch(/\{|\}|<|>|undefined|NaN/);
        expect(lineCount(t.text, t.font_size, t.w) * t.font_size * 1.3, `${t.text} @${t.font_size}`).toBeLessThanOrEqual(t.h);
      }
      const joined = all.map((t) => t.text).join("\n");
      expect(joined).toContain(lesson.title);
      expect(joined).toMatch(DIACRITICS);
      expect(lesson.notes).toHaveLength(slides.length);
      expect(lesson.notes.every((note) => note.length > 20)).toBe(true);
      expect(texts([slides[1]]).some((t) => t.text === "Bấm để chọn ảnh")).toBe(true);
      expect(texts([slides[0]]).some((t) => t.text === "Bấm để chọn ảnh")).toBe(false);
      expect(new Set(slides.map((slide) => slide.elements[0].x)).size).toBeGreaterThan(2);
      slides.slice(2, 5).forEach((slide, index) => {
        const [heading, body] = texts([slide]);
        expect(heading.text).toMatch(new RegExp(`^Bước ${index + 1}:`));
        expect(body.text).not.toMatch(/Bước \d/);
        const sentences = body.text.split(/[.!?]/).filter((sentence) => sentence.trim()).length;
        expect(sentences, body.text).toBeGreaterThanOrEqual(2);
        expect(sentences, body.text).toBeLessThanOrEqual(3);
        expect(slide.elements.filter((element) => element.type === "SHAPE" && element.stroke_width > 0).length).toBeGreaterThan(index);
      });
      const summary = texts([slides[0]]).find((t) => t.text === lesson.summary)!;
      expect(lineCount(summary.text, summary.font_size, summary.w) * summary.font_size * 1.3, "cover summary keeps spare room").toBeLessThanOrEqual(summary.h * 0.8);
      expect(texts([slides[6]]).filter((t) => t.text.endsWith("?"))).toHaveLength(2);
    }
  });

  const ink = (slide: CanvasBlock): CanvasShape[] => slide.elements.filter((e): e is CanvasShape => e.type === "SHAPE" && e.stroke_width > 0);
  const stepSlides = (lesson: (typeof READY_LESSONS)[number]) => lesson.build().slice(2, 5);

  it("no step draws a second outline over a shape of the same kind", () => {
    const closed = new Set(["ELLIPSE", "RECT", "TRIANGLE"]);
    const area = (e: CanvasShape) => e.w * e.h;
    for (const lesson of READY_LESSONS) {
      for (const slide of stepSlides(lesson)) {
        const shapes = ink(slide).filter((e) => closed.has(e.shape));
        shapes.forEach((a, i) => shapes.slice(i + 1).filter((b) => b.shape === a.shape).forEach((b) => {
          const w = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x);
          const h = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y);
          if (w <= 0 || h <= 0) return;
          const inside = (o: CanvasShape, i2: CanvasShape) => o.x >= i2.x && o.y >= i2.y && o.x + o.w <= i2.x + i2.w && o.y + o.h <= i2.y + i2.h;
          if (inside(a, b) || inside(b, a)) return;
          expect((w * h) / Math.min(area(a), area(b)), `${lesson.title}: ${a.shape} outlines overlap`).toBeLessThanOrEqual(0.2);
        }));
      }
    }
  });

  it("the three step slides of every lesson use different layouts", () => {
    for (const lesson of READY_LESSONS) {
      const signatures = stepSlides(lesson).map((slide) => {
        const body = texts([slide])[1];
        const drawing = ink(slide);
        const x0 = Math.min(...drawing.map((e) => e.x));
        const y0 = Math.min(...drawing.map((e) => e.y));
        return [body.x, body.y, body.w, body.h, x0, y0].join(",");
      });
      expect(new Set(signatures).size, lesson.title).toBe(3);
    }
  });

  it("the sun smile is a curve of at least five strokes and the tree trunk is drawn with lines", () => {
    const lines = (slide: CanvasBlock) => ink(slide).filter((e) => e.shape === "LINE").length;
    const sun = stepSlides(READY_LESSONS.find((l) => l.id === "sun")!);
    expect(lines(sun[2]) - lines(sun[1])).toBeGreaterThanOrEqual(5);
    const tree = stepSlides(READY_LESSONS.find((l) => l.id === "tree")!);
    expect(lines(tree[0])).toBe(3);
    expect(ink(tree[0]).every((e) => e.shape === "LINE")).toBe(true);
  });

  it("each step keeps every shape of the step before it", () => {
    for (const lesson of READY_LESSONS) {
      const counts = stepSlides(lesson).map((slide) => ink(slide).length);
      expect(counts[1], lesson.title).toBeGreaterThan(counts[0]);
      expect(counts[2], lesson.title).toBeGreaterThan(counts[1]);
    }
  });

  it("the cat lesson reads like a teacher wrote it", () => {
    const cat = READY_LESSONS.find((l) => l.title === "Vẽ con mèo")!;
    const all = texts(cat.build()).map((t) => t.text);
    expect(all).toContain("Bước 1: Vẽ đầu");
    expect(all.some((t) => t.includes("hình tròn") && t.includes("đầu"))).toBe(true);
    expect(all.some((t) => t.includes("tai"))).toBe(true);
    expect(all.some((t) => t.includes("đuôi"))).toBe(true);
  });

  it("buildReadyLesson returns fresh ids each call", () => {
    for (const lesson of READY_LESSONS) {
      const a = buildReadyLesson(lesson.id);
      const b = buildReadyLesson(lesson.id);
      expect(a).toHaveLength(lesson.slideCount);
      expect(b.map((s) => s.elements.length)).toEqual(a.map((s) => s.elements.length));
      const first = new Set(a.flatMap((s) => s.elements.map((e) => e.id)));
      b.forEach((s) => s.elements.forEach((e) => expect(first.has(e.id)).toBe(false)));
    }
    expect(buildReadyLesson("missing")).toEqual([]);
  });
});
