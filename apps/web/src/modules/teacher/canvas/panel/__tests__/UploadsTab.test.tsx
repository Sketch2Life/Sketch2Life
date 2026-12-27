import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

vi.mock("../../ImagePicker", () => ({ ImagePicker: () => <div data-testid="picker" /> }));
import { UploadsTab } from "../UploadsTab";
import type { ImageIntake, IntakeItem } from "../../useImageIntake";

afterEach(cleanup);
const intake = (items: IntakeItem[]): ImageIntake => ({ items, ingest: vi.fn(), retry: vi.fn(), dismiss: vi.fn() });
const tab = (value?: ImageIntake) => render(<UploadsTab occurrenceId="o" onAdd={() => {}} intake={value} />);

it("shows the empty state until a picture has been added", () => {
  tab(intake([]));
  expect(screen.getByText("Chưa có ảnh hoặc video.")).toBeTruthy();
  cleanup();
  tab(intake([{ id: "1", name: "a.png", state: "done", progress: 100 }]));
  expect(screen.queryByText("Chưa có ảnh hoặc video.")).toBeNull();
});

it("lists one row per file with its own progress, a thumbnail once accepted and Đã thêm when done", () => {
  tab(intake([
    { id: "1", name: "a.png", state: "uploading", progress: 25, thumbnail: "blob:a" },
    { id: "2", name: "b.png", state: "uploading", progress: 75 },
    { id: "3", name: "c.png", state: "done", progress: 100, thumbnail: "blob:c" },
  ]));
  const rows = within(screen.getByRole("list", { name: "Tiến độ tải ảnh" })).getAllByRole("listitem");
  expect(rows).toHaveLength(3);
  expect((within(rows[0]).getByRole("progressbar") as HTMLProgressElement).value).toBe(25);
  expect((within(rows[1]).getByRole("progressbar") as HTMLProgressElement).value).toBe(75);
  expect(rows[0].querySelector("img")?.getAttribute("src")).toBe("blob:a");
  expect(rows[1].querySelector("img")).toBeNull();
  expect(within(rows[2]).getByText("Đã thêm")).toBeTruthy();
  expect(rows[2].querySelector("img")?.getAttribute("src")).toBe("blob:c");
});

it("an error row names the file, offers Thử lại and Đóng, and calls the matching handlers", () => {
  const value = intake([{ id: "9", name: "x.png", state: "error", progress: 0, retryable: true, message: "x.png: tải lên không thành công, thử lại" }]);
  tab(value);
  expect(screen.getByRole("status").textContent).toContain("x.png");
  fireEvent.click(screen.getByRole("button", { name: "Thử lại" }));
  expect(value.retry).toHaveBeenCalledWith("9");
  fireEvent.click(screen.getByRole("button", { name: "Đóng trạng thái x.png" }));
  expect(value.dismiss).toHaveBeenCalledWith("9");
});

it("a refused file (wrong type) has no Thử lại button", () => {
  tab(intake([{ id: "8", name: "x.pdf", state: "error", progress: 0, message: "x.pdf: định dạng không hỗ trợ" }]));
  expect(screen.queryByRole("button", { name: "Thử lại" })).toBeNull();
});
