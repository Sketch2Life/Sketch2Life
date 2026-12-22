import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { Tooltip } from "../Tooltip";

afterEach(() => { cleanup(); vi.useRealTimers(); });
it("shows on keyboard focus and on hover after 500 ms, and closes on Escape", () => {
  vi.useFakeTimers();
  render(<Tooltip label="Hình tròn" shortcut="O"><button type="button">Hình elip</button></Tooltip>);
  const button = screen.getByRole("button", { name: "Hình elip" });
  fireEvent.mouseEnter(button);
  act(() => vi.advanceTimersByTime(499));
  expect(screen.queryByRole("tooltip")).toBeNull();
  act(() => vi.advanceTimersByTime(1));
  expect(screen.getByRole("tooltip").textContent).toBe("Hình tròn (O)");
  fireEvent.mouseLeave(button);
  expect(screen.queryByRole("tooltip")).toBeNull();
  fireEvent.focus(button);
  expect(screen.getByRole("tooltip")).toBeTruthy();
  fireEvent.keyDown(button, { key: "Escape" });
  expect(screen.queryByRole("tooltip")).toBeNull();
});
