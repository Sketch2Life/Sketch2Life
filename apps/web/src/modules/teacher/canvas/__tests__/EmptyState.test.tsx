import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { EmptyState } from "../EmptyState";

afterEach(cleanup);
it("displays a Vietnamese empty state and offers its action", () => {
  const retry = vi.fn();
  render(<EmptyState icon="image" title="Chưa có ảnh nào" body="Kéo ảnh vào slide hoặc bấm Tải ảnh lên."
    action={{ label: "Thử lại", onClick: retry }} />);
  expect(screen.getByText("Chưa có ảnh nào")).toBeTruthy();
  expect(screen.getByText("Kéo ảnh vào slide hoặc bấm Tải ảnh lên.")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Thử lại" }));
  expect(retry).toHaveBeenCalledOnce();
});
