import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { TeacherNamePopup } from "../TeacherNamePopup";
import { teacherWorkspaceApi } from "../../../../shared/api/teacherWorkspaceApi";

const profile = { contract: "TeacherProfileV1" as const, account_ref: "a", display_name: null, email: null };
afterEach(() => { cleanup(); vi.restoreAllMocks(); sessionStorage.clear(); });
it("prompts once, validates and saves a normalized name", async () => {
  vi.spyOn(teacherWorkspaceApi, "profile").mockResolvedValue(profile);
  const save = vi.spyOn(teacherWorkspaceApi, "updateProfile").mockResolvedValue({ ...profile, display_name: "Nguyễn An" });
  render(<TeacherNamePopup hidden={false} />);
  expect(await screen.findByRole("dialog", { name: "Nhập họ tên của bạn" })).toBeTruthy();
  const input = screen.getByLabelText("Họ tên");
  expect(document.activeElement).toBe(input);
  fireEvent.change(input, { target: { value: "a@b" } });
  fireEvent.click(screen.getByText("Lưu"));
  expect(screen.getByRole("alert")).toBeTruthy();
  fireEvent.change(input, { target: { value: " Nguyễn   An " } });
  fireEvent.click(screen.getByText("Lưu"));
  await waitFor(() => expect(save).toHaveBeenCalledWith("Nguyễn An"));
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
});
it("defers on Escape for the session and hides on profile page", async () => {
  vi.spyOn(teacherWorkspaceApi, "profile").mockResolvedValue(profile);
  const view = render(<TeacherNamePopup hidden={true} />);
  await waitFor(() => expect(teacherWorkspaceApi.profile).toHaveBeenCalled());
  expect(screen.queryByRole("dialog")).toBeNull();
  view.rerender(<TeacherNamePopup hidden={false} />);
  expect(await screen.findByRole("dialog")).toBeTruthy();
  fireEvent.keyDown(window, { key: "Escape" });
  expect(screen.queryByRole("dialog")).toBeNull();
  view.unmount();
  render(<TeacherNamePopup hidden={false} />);
  expect(screen.queryByRole("dialog")).toBeNull();
});
it("does not display when the profile read fails", async () => {
  vi.spyOn(teacherWorkspaceApi, "profile").mockRejectedValue(new Error("offline"));
  render(<TeacherNamePopup hidden={false} />);
  await waitFor(() => expect(teacherWorkspaceApi.profile).toHaveBeenCalled());
  expect(screen.queryByRole("dialog")).toBeNull();
});
