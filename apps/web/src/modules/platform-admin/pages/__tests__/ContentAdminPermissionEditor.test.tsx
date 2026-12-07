import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { ContentAdminPermissionEditor } from "../AdminDirectoryPages";

const response = (body: unknown) => new Response(JSON.stringify(body), {
  status: 200,
  headers: { "Content-Type": "application/json" },
});

beforeEach(() => {
  window.sketch2lifeAuth = { getIdToken: async () => "synthetic-permission-token" };
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input);
    if (url.endsWith("/session")) return response({ account_id: "admin-self" });
    return response({ items: [{ permission: "content_admin", active: true, effective: true, revision: 3 }] });
  }));
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  delete window.sketch2lifeAuth;
});

describe("Content-approval permission dialog", () => {
  it("keeps the revoke button disabled until a reason is typed", async () => {
    render(<MemoryRouter><ContentAdminPermissionEditor accountId="admin-other" /></MemoryRouter>);
    const button = await screen.findByRole("button", { name: "Thu hồi quyền" });
    expect((button as HTMLButtonElement).disabled).toBe(true);
    expect(screen.getByText("Nhập lý do để thu hồi quyền.")).toBeTruthy();

    fireEvent.change(screen.getByLabelText("Lý do thay đổi"), { target: { value: "   " } });
    expect((button as HTMLButtonElement).disabled).toBe(true);

    fireEvent.change(screen.getByLabelText("Lý do thay đổi"), { target: { value: "Chuyển sang nhóm khác" } });
    expect((button as HTMLButtonElement).disabled).toBe(false);
    expect(screen.queryByText("Nhập lý do để thu hồi quyền.")).toBeNull();
  });
});
