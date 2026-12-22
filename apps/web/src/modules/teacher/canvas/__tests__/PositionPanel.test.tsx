import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { PositionPanel } from "../PositionPanel";
import { newShape } from "../canvasModel";

afterEach(cleanup);
it("lists frontmost layers first and connects select, lock and reorder", () => {
  const elements = [{ ...newShape("RECT"), id: "back" }, { ...newShape("STAR"), id: "front" }];
  const onSelect = vi.fn(), onToggleLock = vi.fn(), onReorder = vi.fn();
  render(<PositionPanel elements={elements} selectedIds={[]} slideId="s" onSelect={onSelect}
    onToggleLock={onToggleLock} onReorder={onReorder} onArrange={vi.fn()} onAlign={vi.fn()} />);
  fireEvent.click(screen.getByRole("tab", { name: "Lớp" }));
  const rows = screen.getAllByRole("listitem");
  expect(rows[0].textContent).toContain("Ngôi sao");
  fireEvent.click(screen.getByRole("button", { name: "Ngôi sao" }));
  fireEvent.click(screen.getByRole("button", { name: "Khóa Ngôi sao" }));
  fireEvent.click(screen.getByRole("button", { name: "Xuống lớp Ngôi sao" }));
  expect(onSelect).toHaveBeenCalledWith("front");
  expect(onToggleLock).toHaveBeenCalledWith("front");
  expect(onReorder).toHaveBeenCalledWith("front", 0);
});
