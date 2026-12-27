import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { GuideDrawPreview } from "../GuideDrawPreview";
import { guideApi, type DrawingLayer } from "../guideApi";

const stroke = (x: number): [number, number][] => [[x, 10], [x + 4, 12]];
const layer: DrawingLayer = { steps: [
  { part: "đầu", text: "Vẽ cái đầu tròn.", strokes: [stroke(10)] },
  { part: "hai tai", text: "Vẽ hai tai nhọn.", strokes: [stroke(30), stroke(50)] },
  { part: "mắt", text: "Vẽ hai mắt.", strokes: [stroke(70)] },
] };
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

it("shows the teacher's own steps: the picked step is red, the earlier ones black, the later ones not yet drawn", () => {
  const { container } = render(<GuideDrawPreview subject="cat" layer={layer} />);
  expect(screen.getByText(/Vẽ cái đầu tròn/)).toBeTruthy();
  expect(container.querySelectorAll(".gdp-line")).toHaveLength(1);
  fireEvent.click(screen.getByRole("tab", { name: "2" }));
  expect(screen.getByText(/Vẽ hai tai nhọn/)).toBeTruthy();
  expect(container.querySelectorAll(".gdp-line")).toHaveLength(3);
  expect(container.querySelectorAll(".gdp-line.is-new")).toHaveLength(2);
});

it("without a teacher's layer it asks for the system strokes and numbers the steps", async () => {
  vi.spyOn(guideApi, "lineart").mockResolvedValue([{ points: stroke(10) }, { points: stroke(20) }].map((item) => [item]) as never);
  render(<GuideDrawPreview subject="dog" />);
  await waitFor(() => expect(screen.getAllByRole("tab")).toHaveLength(2));
  expect(screen.getByText("Nét vẽ 1/2")).toBeTruthy();
});
