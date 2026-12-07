import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { claimWebSession, fetchWebSessionStatus } from "./webSessionApi";
import { SUPERSEDED_EVENT, clearWebSession, createWebSession, takeSuperseded, webSessionHeaders } from "./webSessionStore";

vi.mock("../api/backendApi", () => ({ apiBaseUrl: () => "https://api.example.test" }));

function response(status: number, body: unknown) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

beforeEach(() => {
  localStorage.clear();
  sessionStorage.clear();
  window.sketch2lifeAuth = { getIdToken: async () => "tok" } as unknown as typeof window.sketch2lifeAuth;
});
afterEach(() => { vi.unstubAllGlobals(); clearWebSession(); });

describe("web session id", () => {
  it("is stored with the remember choice, sent as a header and cleared on sign-out", () => {
    expect(webSessionHeaders()).toEqual({});
    const id = createWebSession(false);
    expect(id).toMatch(/^[A-Za-z0-9_-]{16,64}$/);
    expect(sessionStorage.getItem("s2l-web-session-id")).toBe(id);
    expect(localStorage.getItem("s2l-web-session-id")).toBeNull();
    expect(webSessionHeaders()).toEqual({ "X-Web-Session-Id": id });
    const remembered = createWebSession(true);
    expect(remembered).not.toBe(id);
    expect(localStorage.getItem("s2l-web-session-id")).toBe(remembered);
    expect(sessionStorage.getItem("s2l-web-session-id")).toBeNull();
    clearWebSession();
    expect(webSessionHeaders()).toEqual({});
  });
});

describe("web session API", () => {
  it("does nothing without a session id", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    await claimWebSession();
    expect(await fetchWebSessionStatus()).toBe("off");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("claims with the header and bearer token and reports an active status", async () => {
    const id = createWebSession(false);
    const fetchMock = vi.fn(async () => response(200, { active: true }));
    vi.stubGlobal("fetch", fetchMock);
    await claimWebSession();
    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("https://api.example.test/api/auth/v1/web-session/claim");
    expect(init.method).toBe("POST");
    expect(init.headers).toMatchObject({ "X-Web-Session-Id": id, Authorization: "Bearer tok" });
    expect(await fetchWebSessionStatus()).toBe("active");
  });

  it("treats a disabled backend as off", async () => {
    createWebSession(false);
    vi.stubGlobal("fetch", vi.fn(async () => response(200, { active: false })));
    expect(await fetchWebSessionStatus()).toBe("off");
    vi.stubGlobal("fetch", vi.fn(async () => response(404, {})));
    expect(await fetchWebSessionStatus()).toBe("off");
  });

  it("announces a superseded session with the claim time", async () => {
    createWebSession(false);
    vi.stubGlobal("fetch", vi.fn(async () => response(401, { detail: { code: "SESSION_SUPERSEDED", claimed_at: "2026-12-06T07:32:00+00:00" } })));
    const seen = vi.fn();
    window.addEventListener(SUPERSEDED_EVENT, seen);
    expect(await fetchWebSessionStatus()).toBe("superseded");
    window.removeEventListener(SUPERSEDED_EVENT, seen);
    expect(seen).toHaveBeenCalledTimes(1);
    expect(takeSuperseded()).toBe("2026-12-06T07:32:00+00:00");
  });

  it("keeps working when the request fails", async () => {
    createWebSession(false);
    vi.stubGlobal("fetch", vi.fn(async () => { throw new Error("offline"); }));
    await expect(claimWebSession()).resolves.toBeUndefined();
    expect(await fetchWebSessionStatus()).toBe("error");
  });
});
