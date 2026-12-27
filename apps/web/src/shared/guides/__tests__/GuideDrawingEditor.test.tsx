import { useState } from "react";
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { GuideDrawingEditor } from "../GuideDrawingEditor";
import { guideApi, type GuideDoc } from "../guideApi";

const stroke = (x: number): [number, number][] => [[x, 10], [x + 4, 12]];
const draft = { steps: Array.from({ length: 8 }, (_, i) => ({ part: "", text: "", strokes: [stroke(i * 10), stroke(i * 10 + 5)] })) };
const empty: GuideDoc = { schema_version: "sketch2life.guide-customization.v1", subject_id: "cat", status: "DRAFT", uploads: {}, steps: [] };

function Host({ onDoc }: { onDoc?: (doc: GuideDoc) => void }) {
  const [doc, setDoc] = useState(empty);
  return <GuideDrawingEditor doc={doc} busy={false} onError={() => undefined} onChange={(next) => { setDoc(next); onDoc?.(next); }} />;
}
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

it("starts from the automatic split, moves a stroke to the next step and names a step", async () => {
  vi.spyOn(guideApi, "drawingDraft").mockResolvedValue(draft);
  let last: GuideDoc = empty;
  const { container } = render(<Host onDoc={(d) => { last = d; }} />);
  fireEvent.click(screen.getByRole("button", { name: "Bắt đầu từ bản tự động" }));
  await waitFor(() => expect(screen.getAllByRole("tab")).toHaveLength(8));
  expect(last.drawing?.steps).toHaveLength(8);

  fireEvent.click(container.querySelectorAll(".gd-hit")[0]);          // first stroke of step 1
  fireEvent.click(screen.getByRole("button", { name: "Bước sau →" }));
  expect(last.drawing?.steps[0].strokes).toHaveLength(1);
  expect(last.drawing?.steps[1].strokes).toHaveLength(3);

  fireEvent.change(screen.getByPlaceholderText("ví dụ: đầu, hai tai, mắt"), { target: { value: "đầu" } });
  expect(last.drawing?.steps[0].part).toBe("đầu");
  fireEvent.click(screen.getByRole("button", { name: "Hoàn tác" }));
  expect(last.drawing?.steps[0].strokes).toHaveLength(2);
});

it("tells the teacher when there are fewer than eight steps", async () => {
  vi.spyOn(guideApi, "drawingDraft").mockResolvedValue({ steps: draft.steps.slice(0, 3) });
  render(<Host />);
  fireEvent.click(screen.getByRole("button", { name: "Bắt đầu từ bản tự động" }));
  await waitFor(() => expect(screen.getByRole("status").textContent).toMatch(/ít nhất 8/));
});
