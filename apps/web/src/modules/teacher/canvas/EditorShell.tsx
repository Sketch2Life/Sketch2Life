import "./editor-chrome.css";
import { useEffect, useLayoutEffect, useRef, useState, type ReactNode, createContext, useContext } from "react";
import { createPortal } from "react-dom";
import { TopBar, type EditorShellTool } from "./TopBar";
export type { EditorShellTool } from "./TopBar";

/**
 * FEAT-120 Phase 5: the full-screen, Canva-like slide editor. A `position: fixed; inset: 0` layer portalled to <body>:
 * top app bar (close, lesson + slide name, page tools, undo/redo, save, present) -> the workspace (the existing slide
 * editor) -> the slide filmstrip at the bottom. It owns no slide state: saving, history, busy and errors stay the page's.
 *
 * Leaving never loses work: closing with unsaved edits asks first (Escape and the browser's Back included); the edits
 * stay in the page's draft either way. The page behind does not scroll while the editor is open.
 */
export interface EditorShellProps {
  /** Lesson (occurrence) name. */
  title: string;
  /** Where the teacher is, e.g. "Slide 3 / 12 · Mở đầu". */
  slideLabel?: string;
  topbar?: ReactNode;
  onClose: () => void;
  /** Route-level workspaces return to the lesson list after removing their temporary history entry. */
  exitRoute?: boolean;
  inspector?: ReactNode;
  leftPanel?: ReactNode;
  /** The page is saving: the save button shows it, and closing waits until it is done. */
  saving: boolean;
  /** Unsaved edits exist (leaving asks first). */
  dirty: boolean;
  /** Save cannot run (nothing to save, too many changes, ...). Defaults to `saving || !dirty`. */
  saveDisabled?: boolean;
  /** The page's own save; resolving to true means it succeeded. */
  onKeyDown?: React.KeyboardEventHandler<HTMLDivElement>;
  onSave: () => unknown;
  /** Starts the page's presenter; focus comes back to the given button when it ends. */
  onPresent: (returnFocusTo: HTMLElement | null) => void;
  presentDisabled?: boolean;
  onUndo?: () => void;
  onRedo?: () => void;
  canUndo?: boolean;
  canRedo?: boolean;
  /** Tool menu entries for notes, media, drawing guides and SVG AI. */
  tools?: EditorShellTool[];
  onTool?: (id: string) => void;
  /** While presenting: kept mounted (strip state, scroll lock) but not shown and deaf to keys and Back. */
  hidden?: boolean;
  /** The page's alerts (errors, notices, the restore offer), shown under the top bar. */
  messages?: ReactNode;
  filmstrip: ReactNode;
  children: ReactNode;
}

const isField = (el: EventTarget | null) => el instanceof HTMLElement && (/^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName) || el.isContentEditable);
const MARK = "s2lSlideEditor";
const marked = () => Boolean((window.history.state as Record<string, unknown> | null)?.[MARK]);
const pushMark = () => window.history.pushState({ ...(window.history.state ?? {}), [MARK]: true }, "");

/** The bottom row of the editor (under the filmstrip): zoom and shortcuts of the slide being edited go here. */
const StatusSlot = createContext<HTMLDivElement | null>(null);
export function StatusPortal({ children }: { children: ReactNode }) {
  const slot = useContext(StatusSlot);
  return slot ? createPortal(children, slot) : <>{children}</>;
}

export function EditorShell({
  title, slideLabel, topbar, onClose, saving, dirty, saveDisabled, onSave, onPresent, presentDisabled, onUndo, onRedo, canUndo, canRedo,
  tools, onTool, hidden, messages, filmstrip, children, onKeyDown, exitRoute, inspector, leftPanel,
}: EditorShellProps) {
  const [statusSlot, setStatusSlot] = useState<HTMLDivElement | null>(null);
  const rootRef = useRef<HTMLDivElement>(null);
  const presentRef = useRef<HTMLButtonElement>(null);
  const stayRef = useRef<HTMLButtonElement>(null);
  const [asking, setAsking] = useState(false);
  const [closingSave, setClosingSave] = useState(false);
  /** Set once the editor has been told to close: a late popstate (from our own history.back) is ignored. */
  const left = useRef(false);
  /** Optional action to run after the close has been confirmed. */
  const after = useRef<(() => void) | null>(null);
  const live = useRef({ dirty, hidden, saving, asking, onClose });
  live.current = { dirty, hidden, saving, asking, onClose };

  // Body scroll lock (html and body: either can be the page's scroller), restored exactly on close.
  useLayoutEffect(() => {
    const { body, documentElement: html } = document;
    const before = { body: body.style.overflow, html: html.style.overflow };
    body.style.overflow = "hidden";
    html.style.overflow = "hidden";
    return () => { body.style.overflow = before.body; html.style.overflow = before.html; };
  }, []);

  // Focus moves into the editor on open and back to where it was on close.
  useEffect(() => {
    const previous = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    rootRef.current?.focus({ preventScroll: true });
    return () => {
      const active = document.activeElement;
      if (previous && previous.isConnected && (!active || active === document.body || !active.isConnected)) previous.focus({ preventScroll: true });
    };
  }, []);

  // After the presenter: back on "Trình chiếu".
  const wasHidden = useRef(hidden);
  useLayoutEffect(() => {
    if (wasHidden.current && !hidden) presentRef.current?.focus({ preventScroll: true });
    wasHidden.current = hidden;
  }, [hidden]);

  useEffect(() => { if (asking) stayRef.current?.focus({ preventScroll: true }); }, [asking]);

  /** Leaves for good: tells the page, drops the history entry the editor added, then runs the pending tool action. */
  const leave = () => {
    const then = after.current;
    after.current = null;
    setAsking(false);
    left.current = true;
    if (exitRoute && marked()) {
      window.addEventListener("popstate", live.current.onClose, { once: true });
      window.history.back();
    } else {
      live.current.onClose();
      if (marked()) window.history.back();
    }
    then?.();
  };
  const stay = () => { after.current = null; setAsking(false); };
  const requestClose = (then: (() => void) | null = null) => {
    if (live.current.saving) return;
    after.current = then;
    if (live.current.dirty) setAsking(true); else leave();
  };
  const requestRef = useRef(requestClose);
  requestRef.current = requestClose;

  // The browser's Back closes the editor (asking first when there are unsaved edits) instead of leaving the page.
  // While presenting or saving, Back is held: the entry is put back and nothing else happens.
  // An unmount that did not go through `leave` (the page closed the editor itself) drops the editor's entry too, after
  // a microtask so that a development remount (StrictMode), which runs the effect again at once, keeps it.
  const alive = useRef(false);
  useEffect(() => {
    alive.current = true;
    if (!marked()) pushMark();
    const onPop = () => {
      if (marked() || left.current) return;
      if (live.current.hidden || live.current.saving) { pushMark(); return; }
      if (live.current.dirty) { after.current = null; pushMark(); setAsking(true); }
      else { left.current = true; live.current.onClose(); }
    };
    window.addEventListener("popstate", onPop);
    return () => {
      alive.current = false;
      window.removeEventListener("popstate", onPop);
      queueMicrotask(() => {
        if (alive.current || left.current || !marked()) return;
        left.current = true;
        if (exitRoute) {
          const current = { ...(window.history.state ?? {}) };
          delete current[MARK];
          window.history.replaceState(current, "");
        } else window.history.back();
      });
    };
  }, [exitRoute]);

  // Escape, after every inner Escape (panels, menus, text editing, deselect) had its turn: those consume the key.
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape" || live.current.hidden || event.defaultPrevented) return;
      const target = event.target as Node | null;
      const root = rootRef.current;
      const inside = Boolean(root && target && root.contains(target));
      if (!inside && target !== document.body && target !== document.documentElement) return;
      if (live.current.asking) { event.preventDefault(); after.current = null; setAsking(false); return; }
      if (isField(target) || live.current.saving) return;
      event.preventDefault();
      requestRef.current();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, []);

  const saveThenClose = async () => {
    setAsking(false);
    setClosingSave(true);
    try {
      if ((await onSave()) === true) leave();
      else after.current = null;
    } finally { setClosingSave(false); }
  };

  const cannotSave = saveDisabled ?? (saving || !dirty);

  return createPortal(
    <div ref={rootRef} data-testid="editor-shell" className="ed-root ed-shell" onKeyDown={hidden || asking ? undefined : onKeyDown} role="dialog" aria-modal="true" aria-label="Trình soạn slide toàn màn hình" tabIndex={-1} hidden={hidden || undefined}>
      {topbar ?? <TopBar title={title} slideLabel={slideLabel} exitRoute={exitRoute}
        onClose={() => requestClose()} saving={saving} dirty={dirty} saveDisabled={cannotSave}
        onSave={onSave} onPresent={onPresent} presentRef={presentRef} presentDisabled={presentDisabled}
        onUndo={onUndo} onRedo={onRedo} canUndo={canUndo} canRedo={canRedo} tools={tools}
        onTool={onTool ? (id) => { if (exitRoute) onTool(id); else requestClose(() => onTool(id)); } : undefined} />}
      <div className="ed-shell-main">
        {leftPanel}
        <div data-testid="editor-body" className="ed-shell-body"><StatusSlot.Provider value={statusSlot}>{children}</StatusSlot.Provider></div>
        {inspector}
      </div>
      {/* Messages lie over the bottom of the workspace: one that appears must never move the panel or the slide. */}
      {messages ? <div className="ed-shell-msgslot"><div data-testid="editor-messages" className="ed-shell-msgs">{messages}</div></div> : null}
      <div data-testid="editor-filmstrip-slot" className="ed-shell-strip">{filmstrip}</div>
      <div ref={setStatusSlot} data-testid="editor-statusbar" className="ed-shell-statusbar" />
      {asking && (
        <div className="ed-shell-confirm-scrim">
          <div className="ed-shell-confirm" role="alertdialog" aria-modal="true" aria-labelledby="ed-shell-confirm-title" aria-describedby="ed-shell-confirm-text">
            <h2 id="ed-shell-confirm-title">{exitRoute ? "Về danh sách buổi dạy?" : "Đóng trình soạn toàn màn hình?"}</h2>
            <p id="ed-shell-confirm-text">Bạn có thay đổi chưa lưu lên máy chủ. Bấm “Lưu rồi đóng” để tạo phiên bản mới trước khi rời trình soạn.</p>
            <div className="ed-shell-confirm__actions">
              <button ref={stayRef} type="button" className="ed-shell-btn" onClick={stay}>Ở lại</button>
              <button type="button" className="ed-shell-btn" onClick={leave}>Đóng, chưa lưu</button>
              <button type="button" className="ed-shell-btn ed-shell-btn--primary" disabled={cannotSave || closingSave} onClick={() => void saveThenClose()}>Lưu rồi đóng</button>
            </div>
          </div>
        </div>
      )}
    </div>,
    document.body,
  );
}
