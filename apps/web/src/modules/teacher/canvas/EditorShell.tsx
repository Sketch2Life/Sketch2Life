import "./canvas-editor.css";
import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { Play, Redo2, Save, Undo2, X } from "lucide-react";

/**
 * FEAT-120 Phase 5: the full-screen, Canva-like slide editor. A `position: fixed; inset: 0` layer portalled to <body>:
 * top app bar (close, lesson + slide name, undo/redo, save, present) -> the workspace (the existing slide editor) ->
 * the slide filmstrip at the bottom. It owns no slide state: saving, history, busy and errors stay the page's.
 *
 * Leaving never loses work: closing with unsaved edits asks first (Escape and the browser's Back included); the edits
 * stay in the page's draft either way. The page behind does not scroll while the editor is open.
 */
export interface EditorShellProps {
  /** Lesson (occurrence) name. */
  title: string;
  /** Where the teacher is, e.g. "Slide 3 / 12 · Mở đầu". */
  slideLabel?: string;
  onClose: () => void;
  /** The page is saving: the save button shows it and nothing else can start a save. */
  saving: boolean;
  /** Unsaved edits exist (leaving asks first). */
  dirty: boolean;
  /** Save cannot run (nothing to save, too many changes, ...). Defaults to `saving || !dirty`. */
  saveDisabled?: boolean;
  /** The page's own save; resolving to true means it succeeded. */
  onSave: () => unknown;
  /** Starts the page's presenter; focus comes back to the given button when it ends. */
  onPresent: (returnFocusTo: HTMLElement | null) => void;
  presentDisabled?: boolean;
  onUndo?: () => void;
  onRedo?: () => void;
  canUndo?: boolean;
  canRedo?: boolean;
  /** While presenting: kept mounted (strip state, scroll lock) but not shown and deaf to keys. */
  hidden?: boolean;
  /** The page's alerts (errors, notices, the restore offer), shown under the top bar. */
  messages?: ReactNode;
  filmstrip: ReactNode;
  children: ReactNode;
}

const isField = (el: EventTarget | null) => el instanceof HTMLElement && (/^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName) || el.isContentEditable);
const MARK = "s2lSlideEditor";
const marked = () => Boolean((window.history.state as Record<string, unknown> | null)?.[MARK]);

export function EditorShell({
  title, slideLabel, onClose, saving, dirty, saveDisabled, onSave, onPresent, presentDisabled, onUndo, onRedo, canUndo, canRedo, hidden, messages, filmstrip, children,
}: EditorShellProps) {
  const rootRef = useRef<HTMLDivElement>(null);
  const presentRef = useRef<HTMLButtonElement>(null);
  const stayRef = useRef<HTMLButtonElement>(null);
  const [asking, setAsking] = useState(false);
  const [closingSave, setClosingSave] = useState(false);
  /** Set once the editor has been told to close: a late popstate (from our own history.back) is ignored. */
  const left = useRef(false);
  const live = useRef({ dirty, hidden, asking, onClose });
  live.current = { dirty, hidden, asking, onClose };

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

  /** Leaves for good: drops the history entry the editor added, then tells the page. */
  const leave = () => {
    setAsking(false);
    left.current = true;
    live.current.onClose();
    if (marked()) window.history.back();
  };
  const requestClose = () => { if (live.current.dirty) setAsking(true); else leave(); };
  const requestRef = useRef(requestClose);
  requestRef.current = requestClose;

  // The browser's Back button closes the editor (asking first when there are unsaved edits) instead of leaving the page.
  useEffect(() => {
    if (!marked()) window.history.pushState({ ...(window.history.state ?? {}), [MARK]: true }, "");
    const onPop = () => {
      if (marked() || left.current) return;
      if (live.current.dirty) {
        window.history.pushState({ ...(window.history.state ?? {}), [MARK]: true }, "");
        setAsking(true);
      } else { left.current = true; live.current.onClose(); }
    };
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  // Escape, after every inner Escape (panels, menus, text editing, deselect) had its turn: those consume the key.
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape" || live.current.hidden || event.defaultPrevented) return;
      const target = event.target as Node | null;
      const root = rootRef.current;
      const inside = Boolean(root && target && root.contains(target));
      if (!inside && target !== document.body && target !== document.documentElement) return;
      if (live.current.asking) { event.preventDefault(); setAsking(false); return; }
      if (isField(target)) return;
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
    } finally { setClosingSave(false); }
  };

  const cannotSave = saveDisabled ?? (saving || !dirty);
  const status = saving ? "Đang lưu…" : dirty ? "Chưa lưu" : "Đã lưu";

  return createPortal(
    <div ref={rootRef} className="esh" role="dialog" aria-modal="true" aria-label="Trình soạn slide toàn màn hình" tabIndex={-1} hidden={hidden || undefined}>
      <header className="esh-top">
        <button type="button" className="esh-iconbtn" aria-label="Đóng toàn màn hình" title="Đóng toàn màn hình (Esc)" onClick={requestClose}><X size={20} aria-hidden="true" /></button>
        <div className="esh-titles">
          <strong className="esh-lesson" title={title}>{title}</strong>
          {slideLabel && <span className="esh-slide" title={slideLabel}>{slideLabel}</span>}
        </div>
        <div className="esh-actions">
          <button type="button" className="esh-iconbtn" aria-label="Hoàn tác (Ctrl+Z)" title="Hoàn tác (Ctrl+Z)" disabled={saving || !canUndo || !onUndo} onClick={onUndo}><Undo2 size={18} aria-hidden="true" /></button>
          <button type="button" className="esh-iconbtn" aria-label="Làm lại (Ctrl+Shift+Z)" title="Làm lại (Ctrl+Shift+Z)" disabled={saving || !canRedo || !onRedo} onClick={onRedo}><Redo2 size={18} aria-hidden="true" /></button>
          <span className="esh-sep" aria-hidden="true" />
          <span className="esh-status" data-state={saving ? "saving" : dirty ? "dirty" : "clean"} aria-live="polite">{status}</span>
          <button type="button" className="esh-btn" aria-label="Lưu bản nháp mới" title="Lưu bản nháp mới" disabled={cannotSave} aria-busy={saving || undefined} onClick={() => void onSave()}><Save size={16} aria-hidden="true" /><span aria-hidden="true">Lưu</span></button>
          <button ref={presentRef} type="button" className="esh-btn esh-btn--primary" disabled={presentDisabled} onClick={() => onPresent(presentRef.current)}><Play size={16} aria-hidden="true" />Trình chiếu</button>
        </div>
      </header>
      {messages ? <div className="esh-msgs">{messages}</div> : null}
      <div className="esh-body">{children}</div>
      <div className="esh-strip">{filmstrip}</div>
      {asking && (
        <div className="esh-confirm-scrim">
          <div className="esh-confirm" role="alertdialog" aria-modal="true" aria-labelledby="esh-confirm-title" aria-describedby="esh-confirm-text">
            <h2 id="esh-confirm-title">Đóng trình soạn toàn màn hình?</h2>
            <p id="esh-confirm-text">Bạn có thay đổi chưa lưu. Thay đổi vẫn được giữ trong bản nháp trên trang, nhưng chưa thành phiên bản mới cho đến khi bạn bấm “Lưu”.</p>
            <div className="esh-confirm__actions">
              <button ref={stayRef} type="button" className="esh-btn" onClick={() => setAsking(false)}>Ở lại</button>
              <button type="button" className="esh-btn" onClick={leave}>Đóng, chưa lưu</button>
              <button type="button" className="esh-btn esh-btn--primary" disabled={cannotSave || closingSave} onClick={() => void saveThenClose()}>Lưu rồi đóng</button>
            </div>
          </div>
        </div>
      )}
    </div>,
    document.body,
  );
}
