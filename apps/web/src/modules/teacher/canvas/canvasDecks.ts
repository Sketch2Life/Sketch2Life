/**
 * Ready-made lesson decks for free-form slides (FEAT-120). Pure functions: no DOM, no React.
 * Every element is an ordinary editable element built from the existing schema; image slots are a rounded
 * rectangle with the label "Bấm để chọn ảnh". The topic is inserted as plain text, never evaluated.
 */
import { canvas, INK, photoSpot, rect, text } from "./canvasTemplates";
import type { Box, TextOpts } from "./canvasTemplates";
import type { CanvasBlock, CanvasElement, CanvasShape, CanvasShapeKind } from "./canvasTypes";

export type DeckThemeId = "sun" | "sky" | "mint" | "berry" | "sand";
export interface DeckTheme { id: DeckThemeId; name: string; bg: string; surface: string; primary: string; accent: string; ink: string }
export interface DeckOptions { topic: string; themeId: DeckThemeId }
export interface LessonDeck { id: string; name: string; description: string; slideCount: number; build: (options: DeckOptions) => CanvasBlock[] }

export const DECK_THEMES: ReadonlyArray<DeckTheme> = [
  { id: "sun", name: "Nắng vàng", bg: "#FFF4CC", surface: "#FFFFFF", primary: "#FFD54F", accent: "#FF9F43", ink: INK },
  { id: "sky", name: "Trời xanh", bg: "#DCEEFF", surface: "#FFFFFF", primary: "#8EC5FF", accent: "#4DA3FF", ink: INK },
  { id: "mint", name: "Bạc hà", bg: "#DDF7EE", surface: "#FFFFFF", primary: "#7FDDBF", accent: "#2EC4B6", ink: INK },
  { id: "berry", name: "Dâu tây", bg: "#FBE3EE", surface: "#FFFFFF", primary: "#F5A3C7", accent: "#F78FB3", ink: INK },
  { id: "sand", name: "Cát ấm", bg: "#F6EBD9", surface: "#FFFFFF", primary: "#E0B97A", accent: "#8D6E63", ink: INK },
];

const DEFAULT_TOPIC = "bài vẽ";
const MAX_TOPIC = 40;
const SLOT_LABEL = "Bấm để chọn ảnh";
const SLOT_LINE = "#9CA3AF";
const SWATCHES = ["#FF6B6B", "#FFD54F", "#6BCB77", "#4DA3FF", "#A78BFA", "#8D6E63"];

/** Trim, collapse whitespace, drop control characters and `< > { }`, keep at most 40 characters; empty becomes "bài vẽ". */
export function cleanTopic(raw: string): string {
  const flat = String(raw ?? "").normalize("NFC").replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F-\u009F<>{}]/g, "").replace(/\s+/g, " ").trim();
  const cut = Array.from(flat).slice(0, MAX_TOPIC).join("").trim();
  return cut || DEFAULT_TOPIC;
}

interface Ctx { t: DeckTheme; topic: string; Topic: string }

const themeOf = (id: DeckThemeId): DeckTheme => DECK_THEMES.find((x) => x.id === id) ?? DECK_THEMES[0];
const upperFirst = (value: string): string => {
  const chars = Array.from(value);
  return chars.length ? chars[0].toLocaleUpperCase("vi") + chars.slice(1).join("") : value;
};

/** Width estimate shared with the tests: 0.6 x size per character (a safe margin over 0.55), line height 1.3. */
export const lineCount = (value: string, size: number, w: number): number =>
  value.split("\n").reduce((n, para) => n + Math.max(1, Math.ceil((para.length * 0.6 * size) / w)), 0);
const fitSize = (value: string, size: number, box: Box): number => {
  let s = size;
  while (s > 24 && lineCount(value, s, box.w) * s * 1.3 > box.h) s -= 2;
  return s;
};

const say = (c: Ctx, box: Box, value: string, size: number, o: TextOpts = {}): CanvasElement =>
  text(box, value, { color: c.t.ink, ...o, size: fitSize(value, size, box) });

const shape = (kind: CanvasShapeKind, box: Box, fill: string, stroke = "none", strokeWidth = 0, radius = 0): CanvasShape =>
  ({ ...rect(box, fill, radius, stroke, strokeWidth), shape: kind });

const slot = (c: Ctx, box: Box): CanvasElement[] => photoSpot(box, { label: SLOT_LABEL, size: 24, fill: c.t.surface });
const card = (c: Ctx, box: Box): CanvasElement => rect(box, c.t.surface, 24, c.t.primary, 4);
const title = (c: Ctx, value: string, box: Box = { x: 64, y: 48, w: 1152, h: 96 }, align: TextOpts["align"] = "left"): CanvasElement =>
  say(c, box, value, 64, { bold: true, align });

/** A numbered circle: the shape and its digit. */
const badge = (c: Ctx, x: number, y: number, size: number, label: string): CanvasElement[] => [
  shape("ELLIPSE", { x, y, w: size, h: size }, c.t.primary, c.t.accent, 3),
  say(c, { x, y: y + (size - 52) / 2, w: size, h: 52 }, label, 40, { bold: true, align: "center" }),
];

const titleSlide = (c: Ctx, heading: string, subtitle: string, decor: "slot" | "star"): CanvasBlock => canvas(c.t.primary, [
  say(c, { x: 64, y: 120, w: 640, h: 380 }, heading, 72, { bold: true }),
  say(c, { x: 64, y: 520, w: 640, h: 100 }, subtitle, 32),
  ...(decor === "slot"
    ? slot(c, { x: 736, y: 180, w: 480, h: 360 })
    : [shape("STAR", { x: 800, y: 150, w: 360, h: 340 }, c.t.accent, c.t.surface, 6)]),
]);

/** Three equal columns across the safe area. */
const COLS = [64, 460, 856];
const ROWS = [150, 320, 490];

function deckA(c: Ctx): CanvasBlock[] {
  const { t, topic, Topic } = c;
  const parts = ["Đầu", "Thân", "Đuôi", "Chân"];
  const steps = [
    `Vẽ hình lớn nhất của ${topic} trước.\nVẽ thật chậm và nhẹ tay nhé.`,
    `Vẽ thêm các bộ phận còn lại của ${topic}.\nNối các phần lại cho thật khéo.`,
    `Thêm chi tiết nhỏ cho ${topic}.\nCon nhớ vẽ thật nhiều chi tiết nhé.`,
  ];
  const looks = ["Hình dạng: tròn, dài hay vuông?", "Màu sắc: con thấy những màu gì?", "Bộ phận: có những phần nào?"];
  return [
    titleSlide(c, `Hôm nay chúng ta vẽ ${topic}`, "Cùng cô vẽ từng bước thật dễ nhé!", "slot"),
    canvas(t.bg, [
      title(c, `Quan sát ${topic}`),
      ...slot(c, { x: 64, y: 150, w: 560, h: 420 }),
      ...looks.flatMap((line, i): CanvasElement[] => [
        card(c, { x: 664, y: 150 + i * 140, w: 552, h: 120 }),
        say(c, { x: 692, y: 168 + i * 140, w: 496, h: 84 }, line, 32),
      ]),
    ]),
    canvas(t.bg, [
      title(c, `Các bộ phận của ${topic}`),
      ...parts.flatMap((label, i): CanvasElement[] => {
        const x = i % 2 ? 656 : 64;
        const y = i < 2 ? 150 : 410;
        return [
          card(c, { x, y, w: 560, h: 240 }),
          say(c, { x: x + 24, y: y + 24, w: 200, h: 60 }, label, 40, { bold: true }),
          ...slot(c, { x: x + 250, y: y + 20, w: 290, h: 200 }),
        ];
      }),
    ]),
    ...steps.map((line, i) => canvas(t.bg, [
      ...badge(c, 64, 48, 64, String(i + 1)),
      title(c, `Bước ${i + 1}`, { x: 150, y: 48, w: 1066, h: 96 }),
      say(c, { x: 64, y: 180, w: 504, h: 400 }, line, 36),
      ...slot(c, { x: 576, y: 150, w: 640, h: 440 }),
    ])),
    canvas(t.bg, [
      title(c, `Tô màu cho ${topic}`),
      ...slot(c, { x: 240, y: 150, w: 800, h: 330 }),
      ...SWATCHES.map((color, i) => shape("ELLIPSE", { x: 300 + i * 120, y: 510, w: 80, h: 80 }, color, t.ink, 3)),
      say(c, { x: 64, y: 610, w: 1152, h: 50 }, "Chọn màu con thích rồi tô thật đều tay nhé!", 28, { align: "center" }),
    ]),
    canvas(t.primary, [
      title(c, "Giỏi lắm!", { x: 64, y: 40, w: 1152, h: 96 }, "center"),
      ...[440, 600, 760].map((x) => shape("STAR", { x, y: 140, w: 80, h: 80 }, t.accent, t.surface, 3)),
      say(c, { x: 64, y: 240, w: 1152, h: 110 }, `${Topic} của con rất đẹp`, 48, { bold: true, align: "center" }),
      ...[64, 510, 956].flatMap((x) => slot(c, { x, y: 370, w: 260, h: 260 })),
    ]),
  ];
}

function deckB(c: Ctx): CanvasBlock[] {
  const { t, topic, Topic } = c;
  const kinds: Array<[CanvasShapeKind, string, string]> = [["ELLIPSE", "Hình tròn", t.primary], ["TRIANGLE", "Hình tam giác", t.accent], ["RECT", "Hình vuông", t.primary]];
  const callouts: Array<[string, number, number, "L" | "R"]> = [["Đầu", 64, 190, "L"], ["Thân", 64, 400, "L"], ["Đuôi", 936, 190, "R"], ["Chân", 936, 400, "R"]];
  const words: Array<[string, string]> = [["Hình tròn", `Con tìm hình tròn ở ${topic}`], ["Màu sắc", `Con kể tên màu của ${topic}`], ["Nét vẽ", "Con vẽ nét thẳng và nét cong"]];
  const questions = [`Con thấy ${topic} có những màu gì?`, `${Topic} có hình dạng như thế nào?`, `Con thích nhất bộ phận nào của ${topic}?`];
  const safety = ["Cầm bút đúng cách: ba ngón tay giữ bút nhẹ nhàng.", "Ngồi thẳng lưng, mắt cách giấy một gang tay.", "Vẽ xong nhặt bút gọn gàng, không cho bút vào miệng."];
  return [
    titleSlide(c, `Quan sát và gọi tên ${topic}`, "Cùng nhìn thật kỹ và nói thật to nhé!", "slot"),
    canvas(t.bg, [
      title(c, "Nhìn xem"),
      ...slot(c, { x: 64, y: 150, w: 720, h: 440 }),
      card(c, { x: 816, y: 150, w: 400, h: 440 }),
      say(c, { x: 840, y: 190, w: 352, h: 80 }, "Con thấy gì?", 48, { bold: true }),
      say(c, { x: 840, y: 290, w: 352, h: 260 }, `Hãy nói thật to điều con nhìn thấy ở ${topic}.`, 28),
    ]),
    canvas(t.bg, [
      title(c, "Hình và màu"),
      ...kinds.flatMap(([kind, label, fill], i): CanvasElement[] => [
        card(c, { x: COLS[i], y: 150, w: 360, h: 440 }),
        shape(kind, { x: COLS[i] + 100, y: 190, w: 160, h: 160 }, fill, t.ink, 3, kind === "RECT" ? 16 : 0),
        say(c, { x: COLS[i] + 20, y: 380, w: 320, h: 70 }, label, 40, { bold: true, align: "center" }),
        say(c, { x: COLS[i] + 20, y: 460, w: 320, h: 120 }, `Tìm hình này ở ${topic}`, 28, { align: "center" }),
      ]),
    ]),
    canvas(t.bg, [
      title(c, `Các bộ phận của ${topic}`),
      ...slot(c, { x: 400, y: 190, w: 480, h: 380 }),
      ...callouts.flatMap(([label, x, y, side]): CanvasElement[] => [
        shape("LINE", { x: side === "L" ? x + 280 : 880, y: y + 43, w: 56, h: 4 }, t.ink, "none", 4),
        rect({ x, y, w: 280, h: 90 }, t.surface, 16, t.primary, 4),
        say(c, { x, y: y + 21, w: 280, h: 48 }, label, 36, { bold: true, align: "center" }),
      ]),
    ]),
    canvas(t.bg, [
      title(c, "Từ mới"),
      ...words.flatMap(([word, caption], i): CanvasElement[] => [
        card(c, { x: COLS[i], y: 150, w: 360, h: 470 }),
        ...slot(c, { x: COLS[i] + 20, y: 170, w: 320, h: 180 }),
        say(c, { x: COLS[i] + 20, y: 370, w: 320, h: 70 }, word, 48, { bold: true, align: "center" }),
        say(c, { x: COLS[i] + 20, y: 450, w: 320, h: 140 }, caption, 28, { align: "center" }),
      ]),
    ]),
    canvas(t.bg, [
      title(c, "Câu hỏi cho con"),
      ...questions.flatMap((q, i): CanvasElement[] => [
        card(c, { x: 64, y: ROWS[i], w: 1152, h: 140 }),
        ...badge(c, 92, ROWS[i] + 34, 72, String(i + 1)),
        say(c, { x: 190, y: ROWS[i] + 20, w: 1000, h: 100 }, q, 36),
      ]),
    ]),
    canvas(t.bg, [
      title(c, "An toàn khi vẽ"),
      ...safety.flatMap((line, i): CanvasElement[] => [
        card(c, { x: 64, y: ROWS[i], w: 1152, h: 140 }),
        ...badge(c, 92, ROWS[i] + 34, 72, String(i + 1)),
        say(c, { x: 190, y: ROWS[i] + 30, w: 1000, h: 80 }, line, 32),
      ]),
    ]),
  ];
}

function deckC(c: Ctx): CanvasBlock[] {
  const { t, topic, Topic } = c;
  const recall = ["Hôm nay con đã vẽ gì? Hãy kể cho cô nghe.", `${Topic} có những bộ phận nào?`, "Con đã dùng những màu gì?", "Con làm gì để ngồi vẽ cho an toàn?"];
  const duel = [`Ai kể được nhiều bộ phận của ${topic} hơn?`, `Ai gọi tên được nhiều màu của ${topic} hơn?`];
  const words = ["Hình tròn", "Màu sắc", "Bộ phận"];
  return [
    titleSlide(c, `Ôn tập: ${topic}`, "Cùng nhớ lại những điều con đã học nhé!", "star"),
    canvas(t.bg, [
      title(c, "Nhớ lại nào"),
      ...recall.flatMap((line, i): CanvasElement[] => [
        card(c, { x: 64, y: 150 + i * 130, w: 1152, h: 110 }),
        ...badge(c, 88, 169 + i * 130, 72, String(i + 1)),
        say(c, { x: 190, y: 180 + i * 130, w: 1000, h: 60 }, line, 32),
      ]),
    ]),
    canvas(t.bg, [
      title(c, "Ai nhanh hơn?"),
      ...duel.flatMap((q, i): CanvasElement[] => {
        const x = i ? 656 : 64;
        return [
          card(c, { x, y: 170, w: 560, h: 420 }),
          say(c, { x: x + 32, y: 210, w: 496, h: 280 }, q, 40, { bold: true }),
          say(c, { x: x + 32, y: 520, w: 496, h: 50 }, "Giơ tay thật nhanh nhé!", 28),
        ];
      }),
    ]),
    canvas(t.bg, [
      title(c, "Vẽ lại"),
      // The brief's "dashed frame": the schema has no dash field, so this is a solid thin rounded rectangle.
      rect({ x: 140, y: 170, w: 1000, h: 480 }, t.surface, 24, SLOT_LINE, 4),
      say(c, { x: 180, y: 360, w: 920, h: 100 }, `Con hãy vẽ ${topic}`, 48, { bold: true, align: "center" }),
    ]),
    canvas(t.bg, [
      title(c, "Từ mới nhớ lại"),
      ...words.flatMap((word, i): CanvasElement[] => [
        card(c, { x: COLS[i], y: 150, w: 360, h: 440 }),
        ...badge(c, COLS[i] + 132, 180, 96, "?"),
        say(c, { x: COLS[i] + 20, y: 300, w: 320, h: 70 }, word, 48, { bold: true, align: "center" }),
        say(c, { x: COLS[i] + 20, y: 400, w: 320, h: 160 }, `Nói một câu về ${topic}`, 28, { align: "center" }),
      ]),
    ]),
    canvas(t.primary, [
      shape("STAR", { x: 480, y: 70, w: 320, h: 300 }, t.accent, t.surface, 6),
      say(c, { x: 64, y: 400, w: 1152, h: 96 }, "Con làm rất tốt!", 64, { bold: true, align: "center" }),
      shape("ELLIPSE", { x: 440, y: 540, w: 100, h: 100 }, t.accent, t.surface, 4),
      shape("STAR", { x: 590, y: 540, w: 100, h: 100 }, t.surface, t.accent, 4),
      shape("TRIANGLE", { x: 740, y: 540, w: 100, h: 100 }, t.surface, t.accent, 4),
    ]),
  ];
}

const makeDeck = (id: string, name: string, description: string, slideCount: number, recipe: (c: Ctx) => CanvasBlock[]): LessonDeck => ({
  id, name, description, slideCount,
  build: ({ topic, themeId }) => {
    const clean = cleanTopic(topic);
    return recipe({ t: themeOf(themeId), topic: clean, Topic: upperFirst(clean) });
  },
});

export const LESSON_DECKS: ReadonlyArray<LessonDeck> = [
  makeDeck("draw-steps", "Vẽ theo từng bước", "Quan sát, chia bộ phận rồi vẽ từng bước và tô màu.", 8, deckA),
  makeDeck("observe-name", "Quan sát và gọi tên", "Nhìn, nhận hình và màu, gọi tên bộ phận, học từ mới và an toàn khi vẽ.", 7, deckB),
  makeDeck("review-fun", "Ôn tập vui", "Nhớ lại, đố vui, vẽ lại, từ mới và lời khen.", 6, deckC),
];
