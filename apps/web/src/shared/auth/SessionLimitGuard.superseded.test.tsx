import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { SessionLimitGuard, expiryMessages, takeExpiryNotice } from "./SessionLimitGuard";
import { createWebSession } from "./webSessionStore";

const mocks = vi.hoisted(() => ({ logout: vi.fn(), firebaseLogout: vi.fn(async () => {}), status: vi.fn() }));
vi.mock("../../modules/school-manager/be1/services/authService", () => ({
  authService: {
    observe: (cb: (user: unknown) => void) => {
      cb({ uid: "u1", metadata: { lastSignInTime: new Date().toUTCString() }, getIdTokenResult: async () => ({ authTime: new Date().toUTCString() }) });
      return () => {};
    },
    logout: mocks.firebaseLogout,
  },
}));
vi.mock("../../modules/teacher/services/aiWorkflowSession", () => ({ clearAiWorkflowSession: vi.fn() }));
vi.mock("../../modules/teacher/services/svgDraftRequests", () => ({ clearSvgDraftRequests: vi.fn() }));
vi.mock("./PortalSessionContext", () => ({ usePortalSession: () => ({ logout: mocks.logout }) }));
vi.mock("./webSessionApi", () => ({ fetchWebSessionStatus: mocks.status }));

function Login() { const location = useLocation(); return <div>login{location.search}</div>; }
async function mount(path = "/teacher/home") {
  await act(async () => {
    render(<MemoryRouter initialEntries={[path]}><SessionLimitGuard><Routes><Route path="/login" element={<Login />} /><Route path="*" element={<div>portal</div>} /></Routes></SessionLimitGuard></MemoryRouter>);
  });
}

beforeEach(() => { vi.useFakeTimers(); localStorage.clear(); sessionStorage.clear(); vi.clearAllMocks(); createWebSession(false); });
afterEach(() => { cleanup(); vi.useRealTimers(); });

describe("superseded web session", () => {
  it("polls the session status every 30 seconds on portal routes", async () => {
    mocks.status.mockResolvedValue("active");
    await mount();
    const initial = mocks.status.mock.calls.length;
    await act(async () => { await vi.advanceTimersByTimeAsync(30_000); });
    expect(mocks.status.mock.calls.length).toBe(initial + 1);
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("does not poll outside portal routes", async () => {
    await mount("/login");
    await act(async () => { await vi.advanceTimersByTimeAsync(60_000); });
    expect(mocks.status).not.toHaveBeenCalled();
  });

  it("stops polling when the backend feature is off", async () => {
    mocks.status.mockResolvedValue("off");
    await mount();
    const calls = mocks.status.mock.calls.length;
    await act(async () => { await vi.advanceTimersByTimeAsync(90_000); });
    expect(mocks.status.mock.calls.length).toBe(calls);
  });

  it("shows a blocking dialog with the time and signs out on the button", async () => {
    mocks.status.mockResolvedValue("active");
    await mount();
    await act(async () => {
      window.dispatchEvent(new CustomEvent("s2l-session-superseded", { detail: { claimedAt: "2026-12-06T07:32:00+00:00" } }));
    });
    const dialog = screen.getByRole("dialog");
    expect(dialog.textContent).toContain("Phiên đăng nhập đã kết thúc");
    expect(dialog.textContent).toMatch(/lúc \d{2}:\d{2}/);
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Đăng nhập lại" })); });
    expect(mocks.logout).toHaveBeenCalled();
    expect(screen.getByText(/^login/).textContent).toContain("role=teacher");
    expect(takeExpiryNotice()).toBe(expiryMessages.superseded);
  });
});
