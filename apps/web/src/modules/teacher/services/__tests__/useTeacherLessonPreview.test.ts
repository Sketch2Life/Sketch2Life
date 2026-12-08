import { describe, expect, it } from "vitest";
import type { ProgressiveDrawing } from "../../components/TeacherDeckPresentation";
import { lessonStepDrawings, splitPreviewNotes } from "../useTeacherLessonPreview";

const drawing = (caption?: string): ProgressiveDrawing => ({
  viewbox: [0, 0, 100, 100],
  strokes: [{ kind: "line", x1: 0, y1: 0, x2: 10, y2: 10, stroke: "#000000", stroke_width: 2 }],
  source: "recipe",
  sha256: "a".repeat(64),
  ...(caption ? { caption } : {}),
});

describe("drawing words in the lesson slide preview", () => {
  it("drops recipe words that disagree with the lesson's own steps", () => {
    const result = lessonStepDrawings(
      [drawing("Vẽ hai cánh trên thật to."), drawing("Trang trí chấm tròn.")],
      ["Vẽ thân bướm là một hình bầu dục dọc.", "Tô màu vàng."],
    );
    expect(result).toHaveLength(2);
    expect(result.every((item) => item.caption === undefined)).toBe(true);
    expect(result[0].strokes).toHaveLength(1);
  });

  it("keeps recipe words that say the same as the lesson steps, in order", () => {
    const drawings = [drawing("Vẽ thân bướm."), drawing("Vẽ hai cánh")];
    expect(lessonStepDrawings(drawings, ["vẽ thân bướm", "Vẽ hai cánh."])).toBe(drawings);
    // The same words in another order do not agree with the steps.
    expect(lessonStepDrawings(drawings, ["Vẽ hai cánh", "Vẽ thân bướm"]).some((item) => item.caption)).toBe(false);
  });

  it("leaves drawings without words unchanged", () => {
    const drawings = [drawing(), drawing()];
    expect(lessonStepDrawings(drawings, ["A", "B"])).toBe(drawings);
  });
});

describe("lines of a lesson text in the slide preview", () => {
  it("gives one item per line and keeps a semicolon inside its sentence", () => {
    expect(splitPreviewNotes("Vẽ thân tổ; thêm vài cọng rơm.\nVẽ hai chiếc lá nhỏ.")).toEqual(["Vẽ thân tổ; thêm vài cọng rơm.", "Vẽ hai chiếc lá nhỏ."]);
    expect(splitPreviewNotes("Rơm khô; lá khô; khay")).toEqual(["Rơm khô; lá khô; khay"]);
  });

  it("drops list markers and empty lines, and still splits numbered items typed on one line", () => {
    expect(splitPreviewNotes("- Rơm khô\r\n\r\n• Lá khô\n1. Khay")).toEqual(["Rơm khô", "Lá khô", "Khay"]);
    expect(splitPreviewNotes("1. Quan sát tổ 2. Kể lại")).toEqual(["Quan sát tổ", "Kể lại"]);
  });
});
