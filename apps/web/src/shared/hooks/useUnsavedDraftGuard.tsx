import { useCallback, useEffect, useState, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { ConfirmDialog } from "../ui/ConfirmDialog";

/** The in-app path a plain left click on a link would open, or null when the page stays put. */
function leavingPath(event: MouseEvent): string | null {
  if (event.defaultPrevented || event.button !== 0) return null;
  if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return null;
  const anchor = event.target instanceof Element ? event.target.closest("a[href]") : null;
  if (!(anchor instanceof HTMLAnchorElement)) return null;
  if ((anchor.target && anchor.target !== "_self") || anchor.hasAttribute("download")) return null;
  const url = new URL(anchor.href, window.location.href);
  if (url.origin !== window.location.origin) return null;
  if (url.pathname === window.location.pathname && url.search === window.location.search) return null;
  return url.pathname + url.search + url.hash;
}

/** Asks the browser to confirm closing or reloading the tab while `dirty`. Needs no router. */
export function useUnloadWarning(dirty: boolean) {
  useEffect(() => {
    if (!dirty) return;
    const warnBeforeUnload = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", warnBeforeUnload);
    return () => window.removeEventListener("beforeunload", warnBeforeUnload);
  }, [dirty]);
}

/**
 * Warns before an unsaved draft is lost: closing or reloading the tab, following an in-app link,
 * or any action passed through `ask`. Browser back and forward are not intercepted.
 */
export function useUnsavedDraftGuard(dirty: boolean): { ask: (action: () => void) => void; dialog: ReactNode } {
  const navigate = useNavigate();
  const [pending, setPending] = useState<{ run: () => void } | null>(null);
  const ask = useCallback(
    (action: () => void) => {
      if (dirty) setPending({ run: action });
      else action();
    },
    [dirty],
  );
  useUnloadWarning(dirty);
  useEffect(() => {
    if (!dirty) return;
    const holdLink = (event: MouseEvent) => {
      const path = leavingPath(event);
      if (!path) return;
      event.preventDefault();
      event.stopPropagation();
      setPending({ run: () => navigate(path) });
    };
    document.addEventListener("click", holdLink, true);
    return () => document.removeEventListener("click", holdLink, true);
  }, [dirty, navigate]);
  const dialog = (
    <ConfirmDialog
      open={pending !== null}
      onOpenChange={(open) => {
        if (!open) setPending(null);
      }}
      title="Bỏ bản nháp chưa lưu?"
      description="Nội dung đang soạn chưa được lưu và sẽ mất nếu bạn rời đi."
      confirmLabel="Bỏ bản nháp"
      cancelLabel="Ở lại soạn tiếp"
      tone="danger"
      onConfirm={() => pending?.run()}
    />
  );
  return { ask, dialog };
}
