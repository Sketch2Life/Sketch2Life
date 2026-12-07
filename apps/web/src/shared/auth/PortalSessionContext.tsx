import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { backendApi, BackendApiError, clearSelectedOrganizationId, restoreSelectedOrganization, selectedOrganizationId } from "../api/backendApi";
import { clearSessionScopedDrafts } from "../hooks/useSessionScopedDraft";
import { clearWebSession, dispatchSuperseded } from "./webSessionStore";
import { clearRememberedLogin, readRememberedLogin, saveRememberedLogin } from "./rememberLogin";

export type WebPortalRole = "TEACHER" | "MANAGER" | "ADMIN";
export type SessionToastKind = "ok" | "info" | "warn" | "err";
export type SessionToast = { kind: SessionToastKind; text: string };

interface PortalSessionValue {
  currentRole: WebPortalRole;
  isAuthenticated: boolean;
  toast: SessionToast | null;
  loginAsRole: (role: WebPortalRole, options?: { remember?: boolean }) => void;
  logout: () => void;
  showToast: (text: string, kind?: SessionToastKind) => void;
  clearToast: () => void;
}

const ROLE_STORAGE_KEY = "s2l-web-role";
const AUTH_STORAGE_KEY = "s2l-web-authenticated";
const SESSION_SOURCE_KEY = "s2l-web-session-source";
const VERIFIED_SESSION_SOURCE = "firebase-role-verified-v1";
const PortalSessionContext = createContext<PortalSessionValue | null>(null);

function isPortalRole(value: string | null): value is WebPortalRole {
  return value === "TEACHER" || value === "MANAGER" || value === "ADMIN";
}

function readSession() {
  if (typeof window === "undefined") return { role: "TEACHER" as WebPortalRole, authenticated: false, restored: false };
  const role = window.sessionStorage.getItem(ROLE_STORAGE_KEY);
  const verified = isPortalRole(role)
    && window.sessionStorage.getItem(AUTH_STORAGE_KEY) === "true"
    && window.sessionStorage.getItem(SESSION_SOURCE_KEY) === VERIFIED_SESSION_SOURCE;
  if (!verified) {
    // A remembered login restores the role view in a new tab/browser session; the
    // periodic backend role check below still has to confirm the Firebase identity.
    const remembered = readRememberedLogin();
    if (remembered) {
      window.sessionStorage.setItem(ROLE_STORAGE_KEY, remembered.role);
      window.sessionStorage.setItem(AUTH_STORAGE_KEY, "true");
      window.sessionStorage.setItem(SESSION_SOURCE_KEY, VERIFIED_SESSION_SOURCE);
      return { role: remembered.role, authenticated: true, restored: true };
    }
    window.sessionStorage.removeItem(ROLE_STORAGE_KEY);
    window.sessionStorage.removeItem(AUTH_STORAGE_KEY);
    window.sessionStorage.removeItem(SESSION_SOURCE_KEY);
    return { role: "TEACHER" as WebPortalRole, authenticated: false, restored: false };
  }
  return { role, authenticated: true, restored: false };
}

function roleLabel(role: WebPortalRole) {
  if (role === "TEACHER") return "Giáo viên";
  if (role === "MANAGER") return "Quản lý trường";
  return "Platform Admin";
}

export function PortalSessionProvider({ children }: { children: React.ReactNode }) {
  const [initial] = useState(readSession);
  const [currentRole, setCurrentRole] = useState<WebPortalRole>(initial.role);
  const [isAuthenticated, setIsAuthenticated] = useState(initial.authenticated);
  const [toast, setToast] = useState<SessionToast | null>(null);
  // The selected organization lives in sessionStorage, which a browser restart wipes. A restored
  // session therefore re-derives it from the backend before any page asks for school data.
  const [restoring, setRestoring] = useState(
    () => initial.restored && initial.role !== "ADMIN" && !selectedOrganizationId(),
  );

  const clearToast = useCallback(() => setToast(null), []);
  const showToast = useCallback((text: string, kind: SessionToastKind = "info") => {
    setToast({ kind, text });
  }, []);

  useEffect(() => {
    if (!toast) return;
    const timeout = window.setTimeout(() => setToast(null), 4200);
    return () => window.clearTimeout(timeout);
  }, [toast]);

  const loginAsRole = useCallback((role: WebPortalRole, options?: { remember?: boolean }) => {
    if (options?.remember) saveRememberedLogin(role);
    else clearRememberedLogin();
    setCurrentRole(role);
    setIsAuthenticated(true);
    window.sessionStorage.setItem(ROLE_STORAGE_KEY, role);
    window.sessionStorage.setItem(AUTH_STORAGE_KEY, "true");
    window.sessionStorage.setItem(SESSION_SOURCE_KEY, VERIFIED_SESSION_SOURCE);
    showToast("Phiên " + roleLabel(role) + " đã được xác minh.", "ok");
  }, [showToast]);

  const logout = useCallback(() => {
    clearWebSession();
    clearSessionScopedDrafts();
    clearSelectedOrganizationId();
    clearRememberedLogin();
    setIsAuthenticated(false);
    window.sessionStorage.removeItem(ROLE_STORAGE_KEY);
    window.sessionStorage.removeItem(AUTH_STORAGE_KEY);
    window.sessionStorage.removeItem(SESSION_SOURCE_KEY);
    const signOut = window.sketch2lifeAuth?.signOut;
    if (signOut) void signOut().catch(() => undefined);
    showToast("Đã đăng xuất.", "info");
  }, [showToast]);

  useEffect(() => {
    if (!restoring) return;
    let active = true;
    const expectedRole = currentRole === "MANAGER" ? "school_manager" : "teacher";
    restoreSelectedOrganization(expectedRole)
      .catch((cause) => {
        if (!active) return;
        // Only a definite backend refusal ends the session; an outage keeps it for a retry on focus.
        if (cause instanceof BackendApiError && cause.code === "SESSION_SUPERSEDED" && (cause.status === 401 || cause.status === 403)) { dispatchSuperseded(); return; }
        if (cause instanceof BackendApiError && cause.status !== 503 && cause.status < 500) {
          logout();
          showToast("Phiên đăng nhập hoặc quyền truy cập đã thay đổi. Vui lòng đăng nhập lại.", "warn");
        }
      })
      .finally(() => { if (active) setRestoring(false); });
    return () => { active = false; };
  }, [restoring, currentRole, logout, showToast]);

  useEffect(() => {
    if (!isAuthenticated || restoring) return;
    let active = true;
    let checking = false;
    const expectedRole = currentRole === "ADMIN" ? "platform_admin" : currentRole === "MANAGER" ? "school_manager" : "teacher";
    const expireSession = () => {
      logout();
      showToast("Phiên đăng nhập hoặc quyền truy cập đã thay đổi. Vui lòng đăng nhập lại.", "warn");
    };
    const verify = async () => {
      if (checking || document.visibilityState === "hidden") return;
      checking = true;
      try {
        const account = await backendApi.accountRole();
        if (active && account.role !== expectedRole) expireSession();
      } catch (cause) {
        // A network outage does not prove that a session has been revoked.
        if (active && cause instanceof BackendApiError && (cause.status === 401 || cause.status === 403)) {
          if (cause.code === "SESSION_SUPERSEDED") dispatchSuperseded();
          else expireSession();
        }
      } finally {
        checking = false;
      }
    };
    void verify();
    const onFocus = () => { void verify(); };
    window.addEventListener("focus", onFocus);
    document.addEventListener("visibilitychange", onFocus);
    const interval = window.setInterval(onFocus, 60_000);
    return () => {
      active = false;
      window.clearInterval(interval);
      window.removeEventListener("focus", onFocus);
      document.removeEventListener("visibilitychange", onFocus);
    };
  }, [isAuthenticated, restoring, currentRole, logout, showToast]);

  const value = useMemo(() => ({
    currentRole,
    isAuthenticated,
    toast,
    loginAsRole,
    logout,
    showToast,
    clearToast,
  }), [currentRole, isAuthenticated, toast, loginAsRole, logout, showToast, clearToast]);

  return <PortalSessionContext.Provider value={value}>
      {restoring ? <main className="s2l-route-loading" role="status">Đang khôi phục phiên đăng nhập…</main> : children}
    </PortalSessionContext.Provider>;
}

export function usePortalSession() {
  const value = useContext(PortalSessionContext);
  if (!value) throw new Error("usePortalSession must be used inside PortalSessionProvider.");
  return value;
}
