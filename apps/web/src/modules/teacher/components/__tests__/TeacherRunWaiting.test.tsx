import { act, cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { TeacherRunWaiting } from "../TeacherRunWaiting";

afterEach(() => { cleanup(); vi.useRealTimers(); });

it("keeps the waiting message and rotates friendly copy", () => {
  vi.useFakeTimers();
  render(<TeacherRunWaiting text="Đang viết kịch bản" />);
  expect(screen.getByRole("status").textContent).toContain("Đang viết kịch bản");
  expect(screen.getByText("Cùng ngắm bức tranh trong lúc chờ nhé.")).toBeTruthy();
  act(() => vi.advanceTimersByTime(8000));
  expect(screen.getByText("Mỗi câu chuyện đều có điều thú vị riêng.")).toBeTruthy();
});
