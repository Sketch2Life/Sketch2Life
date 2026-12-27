import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { TopBar } from "../TopBar";

afterEach(cleanup);
it("keeps the primary actions on the top bar and puts tools inside Thêm", () => {
  const onTool = vi.fn();
  render(<TopBar title="Buổi vẽ" onClose={vi.fn()} onSave={vi.fn()} onPresent={vi.fn()}
    saving={false} dirty canUndo onUndo={vi.fn()} onRedo={vi.fn()} tools={[{ id: "notes", label: "Ghi chú" }]} onTool={onTool} />);
  const bar = within(screen.getByTestId("editor-topbar"));
  for (const name of [/Đóng toàn màn hình/, /^Lưu/, /Trình chiếu/, /Hoàn tác/, /Làm lại/]) {
    expect(bar.getByRole("button", { name })).toBeTruthy();
  }
  expect(bar.queryByRole("menuitem", { name: "Ghi chú" })).toBeNull();
  fireEvent.click(bar.getByRole("button", { name: "Thêm" }));
  fireEvent.click(bar.getByRole("menuitem", { name: "Ghi chú" }));
  expect(onTool).toHaveBeenCalledWith("notes");
});

it("at 1024×640 the primary actions stay in the bar, the secondary ones stay inside ⋯ Thêm, and no stylesheet rule hides them", async () => {
  const { readFileSync } = await import("node:fs");
  Object.defineProperty(window, "innerWidth", { configurable: true, value: 1024 });
  Object.defineProperty(window, "innerHeight", { configurable: true, value: 640 });
  render(<TopBar title="Buổi vẽ" slideLabel="Slide 3/7" onClose={vi.fn()} onSave={vi.fn()} onPresent={vi.fn()} saving={false} dirty canUndo canRedo
    onUndo={vi.fn()} onRedo={vi.fn()} onTool={vi.fn()}
    tools={["Ghi chú", "Phiên bản", "Phím tắt", "Tạo hình bằng AI"].map((label) => ({ id: label, label }))} />);
  const bar = within(screen.getByTestId("editor-topbar"));
  const visible = bar.getAllByRole("button").map((button) => button.getAttribute("aria-label") ?? button.textContent);
  expect(visible).toEqual(["Đóng toàn màn hình", "Hoàn tác (Ctrl+Z)", "Làm lại (Ctrl+Shift+Z)", "Lưu (Ctrl+S)", "Trình chiếu", "Thêm"]);
  for (const name of ["Ghi chú", "Phiên bản", "Phím tắt", "Tạo hình bằng AI"]) expect(bar.queryByRole("button", { name })).toBeNull();
  const css = readFileSync("src/modules/teacher/canvas/editor-chrome.css", "utf8");
  for (const block of css.matchAll(/@media[^{]*\(max-width:\s*(\d+)px\)\s*\{([\s\S]*?)\n\}/g)) {
    if (Number(block[1]) < 1024) continue; // only rules that apply at 1024px
    expect(block[2], `@media max-width ${block[1]}`).not.toMatch(/\.ed-(?:shell-(?:btn|iconbtn|actions)|top-present)[^{}]*\{[^}]*display:\s*none/);
  }
  expect(css).toMatch(/(?:^|\n)\.ed-shell-top\s*\{\s*height:\s*48px/);
});

it("shows the slide position but has no slide-name field: names are edited under the thumbnails", () => {
  render(<TopBar title="Buổi vẽ" slideLabel="Slide 1 / 7" onClose={vi.fn()} onSave={vi.fn()} onPresent={vi.fn()} saving={false} dirty />);
  expect(screen.getByTestId("editor-slide-position").textContent).toBe("Slide 1 / 7");
  expect(screen.queryByRole("textbox")).toBeNull();
});
