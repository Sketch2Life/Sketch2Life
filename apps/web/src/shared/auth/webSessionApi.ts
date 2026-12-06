import { apiBaseUrl } from "../api/backendApi";
import { dispatchSuperseded, webSessionHeaders } from "./webSessionStore";

async function request(method: "GET" | "POST") {
  const headers = webSessionHeaders();
  if (!headers["X-Web-Session-Id"]) return "off" as const;
  const token = await window.sketch2lifeAuth?.getIdToken();
  if (!token) return "error" as const;
  const response = await fetch(`${apiBaseUrl()}/api/auth/v1/web-session/${method === "POST" ? "claim" : "status"}`, { method, headers: { ...headers, Authorization: `Bearer ${token}` } });
  if (response.status === 404) return "off" as const;
  const body = await response.json().catch(() => null);
  if (response.status === 401 && body?.detail?.code === "SESSION_SUPERSEDED") {
    dispatchSuperseded(typeof body.detail.claimed_at === "string" ? body.detail.claimed_at : undefined);
    return "superseded" as const;
  }
  if (!response.ok) return "error" as const;
  return body?.active === false ? "off" as const : "active" as const;
}
export async function claimWebSession() { try { await request("POST"); } catch { /* best effort */ } }
export async function fetchWebSessionStatus() { try { return await request("GET"); } catch { return "error" as const; } }
