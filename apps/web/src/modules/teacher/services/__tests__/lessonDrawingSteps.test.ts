import { describe, expect, it } from "vitest";
import { parseLessonDrawingStep } from "../lessonDrawingSteps";

describe("parseLessonDrawingStep", () => {
  it("splits a saved AI step into action and placement", () => {
    expect(parseLessonDrawingStep("Bước 8: Vẽ đuôi. — vị trí: phía sau thân")).toEqual({ action: "Vẽ đuôi.", placement: "phía sau thân" });
  });

  it("keeps a hand-written line as the action", () => {
    expect(parseLessonDrawingStep("Vẽ một hình tròn")).toEqual({ action: "Vẽ một hình tròn", placement: "" });
  });
});
