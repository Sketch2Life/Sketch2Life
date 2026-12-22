/** Starting points for a new free-form slide (FEAT-120). Static copy; ids are fresh on every build. No picture upload is needed. */
import { newId } from "./canvasModel";
import type { CanvasAlign, CanvasBlock, CanvasElement, CanvasFont, CanvasShape, CanvasText } from "./canvasTypes";

export interface CanvasTemplate { id: string; name: string; build: () => CanvasBlock }

export const INK = "#1F2937";
const PAPER = "#FFF9EC";
const BLUE = "#1D4ED8";
const SOFT = "#DBEAFE";
const GREY = "#E5E7EB";
const AMBER = "#FDE68A";
const RED = "#B91C1C";

export interface Box { x: number; y: number; w: number; h: number }
export interface TextOpts { size?: number; color?: string; bold?: boolean; align?: CanvasAlign; font?: CanvasFont }

export const text = (box: Box, value: string, o: TextOpts = {}): CanvasText => ({
  id: newId(), type: "TEXT", ...box, rotation: 0, text: value,
  font: o.font ?? "ROUNDED", font_size: o.size ?? 36, bold: o.bold ?? false, italic: false, align: o.align ?? "left", color: o.color ?? INK,
});

export const rect = (box: Box, fill: string, radius = 16, stroke = "none", strokeWidth = 0): CanvasShape => ({
  id: newId(), type: "SHAPE", shape: "RECT", ...box, rotation: 0, fill, stroke, stroke_width: strokeWidth, radius,
});

export interface SpotOpts { label?: string; size?: number; fill?: string }

/** A rounded box with a label, standing where a teacher will add a picture; nothing is uploaded. */
export const photoSpot = (box: Box, o: SpotOpts = {}): CanvasElement[] => {
  const size = o.size ?? 28;
  const h = Math.round(size * 1.7);
  return [
    rect(box, o.fill ?? GREY, 16, "#9CA3AF", 3),
    text({ x: box.x, y: box.y + box.h / 2 - h / 2, w: box.w, h }, o.label ?? "Thêm ảnh ở đây", { size, color: "#374151", align: "center" }),
  ];
};

export function isImageSlotLabel(element: CanvasElement, slot: Box) {
  return element.type === "TEXT" && ["Bấm để chọn ảnh", "Thêm ảnh ở đây"].includes(element.text) &&
    Math.abs(element.x - slot.x) < 1 && Math.abs(element.w - slot.w) < 1 &&
    Math.abs(element.y + element.h / 2 - slot.y - slot.h / 2) < 1;
}

export function findImageSlot(elements: readonly CanvasElement[], point: { x: number; y: number }): CanvasShape | null {
  return elements.findLast((element): element is CanvasShape =>
    element.type === "SHAPE" && element.shape === "RECT" && element.rotation === 0 &&
    element.stroke.toUpperCase() === "#9CA3AF" &&
    point.x >= element.x && point.x <= element.x + element.w &&
    point.y >= element.y && point.y <= element.y + element.h &&
    elements.some((label) => isImageSlotLabel(label, element))) ?? null;
}

export const canvas = (background: string, elements: CanvasElement[]): CanvasBlock => ({ type: "CANVAS", background, elements });

const heading = (value: string, box: Box = { x: 80, y: 48, w: 1120, h: 90 }) => text(box, value, { size: 56, bold: true });

export const CANVAS_TEMPLATES: ReadonlyArray<CanvasTemplate> = [
  { id: "blank", name: "Trống", build: () => canvas("#FFFFFF", []) },
  {
    id: "title", name: "Mở đầu",
    build: () => canvas(BLUE, [
      text({ x: 120, y: 220, w: 1040, h: 150 }, "Tiêu đề bài học", { size: 80, bold: true, color: "#FFFFFF", align: "center" }),
      rect({ x: 480, y: 390, w: 320, h: 8 }, AMBER, 4),
      text({ x: 120, y: 430, w: 1040, h: 70 }, "Lớp, ngày học hoặc lời chào các em", { size: 40, color: "#FFFFFF", align: "center" }),
    ]),
  },
  {
    id: "title-photo", name: "Tiêu đề và ảnh",
    build: () => canvas(PAPER, [
      text({ x: 80, y: 80, w: 540, h: 260 }, "Tiêu đề bài học", { size: 64, bold: true }),
      text({ x: 80, y: 360, w: 540, h: 140 }, "Một câu giới thiệu ngắn cho các em.", { size: 36 }),
      ...photoSpot({ x: 680, y: 80, w: 520, h: 560 }),
    ]),
  },
  {
    id: "two-columns", name: "Hai cột",
    build: () => canvas(PAPER, [
      heading("Tiêu đề"),
      rect({ x: 80, y: 170, w: 540, h: 480 }, SOFT),
      rect({ x: 660, y: 170, w: 540, h: 480 }, AMBER),
      text({ x: 110, y: 200, w: 480, h: 60 }, "Cột bên trái", { size: 40, bold: true }),
      text({ x: 110, y: 280, w: 480, h: 340 }, "Viết ý chính của cột này.", { size: 32 }),
      text({ x: 690, y: 200, w: 480, h: 60 }, "Cột bên phải", { size: 40, bold: true }),
      text({ x: 690, y: 280, w: 480, h: 340 }, "Viết ý chính của cột này.", { size: 32 }),
    ]),
  },
  {
    id: "big-picture", name: "Ảnh lớn",
    build: () => canvas("#111827", [
      ...photoSpot({ x: 80, y: 40, w: 1120, h: 560 }),
      text({ x: 80, y: 620, w: 1120, h: 70 }, "Chú thích cho ảnh", { size: 40, color: "#FFFFFF", align: "center" }),
    ]),
  },
  {
    id: "observe", name: "Quan sát",
    build: () => canvas(PAPER, [
      heading("Quan sát"),
      ...photoSpot({ x: 80, y: 170, w: 600, h: 480 }),
      ...[0, 1, 2].flatMap((i) => [
        rect({ x: 720, y: 170 + i * 166, w: 480, h: 148 }, i % 2 ? AMBER : SOFT),
        text({ x: 744, y: 186 + i * 166, w: 432, h: 116 }, `Em thấy điều gì? (${i + 1})`, { size: 32 }),
      ]),
    ]),
  },
  {
    id: "steps", name: "Các bước",
    build: () => canvas(PAPER, [
      heading("Các bước thực hiện"),
      ...[0, 1, 2].flatMap((i) => [
        rect({ x: 80 + i * 380, y: 190, w: 360, h: 420 }, i % 2 ? AMBER : SOFT),
        rect({ x: 100 + i * 380, y: 210, w: 80, h: 80 }, BLUE, 40),
        text({ x: 100 + i * 380, y: 224, w: 80, h: 52 }, String(i + 1), { size: 40, bold: true, color: "#FFFFFF", align: "center" }),
        text({ x: 100 + i * 380, y: 320, w: 320, h: 260 }, `Viết bước ${i + 1} ở đây.`, { size: 32 }),
      ]),
    ]),
  },
  {
    id: "vocab-cards", name: "Thẻ từ mới",
    build: () => canvas(PAPER, [
      heading("Từ mới"),
      ...[0, 1, 2].flatMap((i) => [
        rect({ x: 80 + i * 380, y: 190, w: 360, h: 420 }, "#FFFFFF", 24, BLUE, 4),
        text({ x: 100 + i * 380, y: 230, w: 320, h: 80 }, "Từ mới", { size: 48, bold: true, color: BLUE, align: "center" }),
        rect({ x: 140 + i * 380, y: 330, w: 240, h: 4 }, GREY, 2),
        text({ x: 100 + i * 380, y: 360, w: 320, h: 220 }, "Giải thích bằng lời dễ hiểu.", { size: 32, align: "center" }),
      ]),
    ]),
  },
  {
    id: "question", name: "Câu hỏi",
    build: () => canvas(BLUE, [
      text({ x: 80, y: 60, w: 400, h: 70 }, "Câu hỏi", { size: 48, bold: true, color: AMBER }),
      text({ x: 120, y: 190, w: 1040, h: 300 }, "Em nghĩ điều gì sẽ xảy ra?", { size: 72, bold: true, color: "#FFFFFF", align: "center" }),
      rect({ x: 240, y: 540, w: 800, h: 100 }, "#FFFFFF", 50),
      text({ x: 260, y: 566, w: 760, h: 50 }, "Gợi ý: nghĩ về điều em vừa thấy", { size: 32, color: INK, align: "center" }),
    ]),
  },
  {
    id: "safety", name: "Lưu ý an toàn",
    build: () => canvas("#FEF3C7", [
      rect({ x: 0, y: 0, w: 1280, h: 24 }, RED, 0),
      text({ x: 80, y: 70, w: 1120, h: 90 }, "Lưu ý an toàn", { size: 64, bold: true, color: RED }),
      ...[0, 1, 2].flatMap((i) => [
        rect({ x: 80, y: 200 + i * 140, w: 1120, h: 120 }, "#FFFFFF", 20, RED, 3),
        text({ x: 110, y: 226 + i * 140, w: 1060, h: 70 }, `Điều cần nhớ số ${i + 1}`, { size: 40 }),
      ]),
    ]),
  },
];
