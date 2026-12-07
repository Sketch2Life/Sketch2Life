import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { Link, MemoryRouter, Route, Routes } from "react-router-dom";
import { A01ContentModerationPage } from "../AdminScreens";

beforeEach(() => {
  window.sketch2lifeAuth = { getIdToken: async () => "synthetic-token" };
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response(JSON.stringify({ items: [], total: 0 }), { status: 200 })),
  );
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  delete window.sketch2lifeAuth;
  window.sessionStorage.clear();
});

async function openEditor() {
  render(
    <MemoryRouter>
      <Link to="/elsewhere">Trang khác</Link>
      <Routes>
        <Route path="/" element={<A01ContentModerationPage />} />
        <Route path="/elsewhere" element={<p>Đã sang trang khác</p>} />
      </Routes>
    </MemoryRouter>,
  );
  fireEvent.click((await screen.findAllByRole("button", { name: "Soạn học liệu" }))[0]);
}
const type = () =>
  fireEvent.change(screen.getByLabelText("Chủ đề"), { target: { value: "Con bướm" } });
const close = () => fireEvent.click(screen.getByRole("button", { name: "Đóng" }));
const warning = () => screen.queryByText("Bỏ bản nháp chưa lưu?");
const unloadHeld = () => !window.dispatchEvent(new Event("beforeunload", { cancelable: true }));

describe("Admin lesson draft guard", () => {
  it("closes an untouched editor without asking", async () => {
    await openEditor();
    expect(unloadHeld()).toBe(false);
    close();
    expect(warning()).toBeNull();
    expect(screen.queryByLabelText("Chủ đề")).toBeNull();
  });

  it("keeps the draft when the author stays", async () => {
    await openEditor();
    type();
    expect(unloadHeld()).toBe(true);
    close();
    fireEvent.click(await screen.findByRole("button", { name: "Ở lại soạn tiếp" }));
    await waitFor(() => expect(warning()).toBeNull());
    expect(screen.getByDisplayValue("Con bướm")).toBeTruthy();
  });

  it("drops the draft only after the author confirms closing", async () => {
    await openEditor();
    type();
    close();
    fireEvent.click(await screen.findByRole("button", { name: "Bỏ bản nháp" }));
    await waitFor(() => expect(screen.queryByLabelText("Chủ đề")).toBeNull());
    expect(unloadHeld()).toBe(false);
  });

  it("asks before an in-app link leaves the draft", async () => {
    await openEditor();
    type();
    fireEvent.click(screen.getByRole("link", { name: "Trang khác" }));
    expect(await screen.findByText("Bỏ bản nháp chưa lưu?")).toBeTruthy();
    expect(screen.queryByText("Đã sang trang khác")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Bỏ bản nháp" }));
    expect(await screen.findByText("Đã sang trang khác")).toBeTruthy();
  });
});
