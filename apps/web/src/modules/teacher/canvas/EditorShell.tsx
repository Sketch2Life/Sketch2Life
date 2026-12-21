import "./canvas-editor.css";
import "./editor-shell.css";
import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { ChevronDown, PanelsTopLeft, Play, Redo2, Save, Undo2, X } from "lucide-react";

/**
 * FEAT-120 Phase 5: the full-screen, Canva-like slide editor. A `position: fixed; inset: 0` layer portalled to <body>:
 * top app bar (close, lesson + slide name, page tools, undo/redo, save, present) -> the workspace (the existing slide
 * editor) -> the slide filmstrip at the bottom. It owns no slide state: saving, history, busy and errors stay the page's.
 *
 * Leaving never loses work: closing with unsaved edits asks first (Escape and the browser's Back included); the edits
 * stay in the page's draft either way. The page behind does not scroll while the editor is open.
 */
export interface EditorShellTool { id: string; label: string }

export interface EditorShellProps {
  /** Lesson (occurrence) name. */
  title: string;
  /** Where the teacher is, e.g. "Slide 3 / 12 · Mở đầu". */
  slideLabel?: string;
  onClose: () => void;
  /** The page is saving: the save button shows it, and closing waits until it is done. */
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
  /**
   * The page's tool panels outside the editor (notes, media, drawing guide, SVG AI). Picking one leaves full screen
   * (asking first when there are unsaved edits), then calls `onTool` with its id.
   */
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

export function EditorShell({
  title, slideLabel, onClose, saving, dirty, saveDisabled, onSave, onPresent, presentDisabled, onUndo, onRedo, canUndo, canRedo,
  tools, onTool, hidden, messages, filmstrip, children,
}: EditorShellProps) {
  const rootRef = useRef<HTMLDivElement>(null);
  const presentRef = useRef<HTMLButtonElement>(null);
  const stayRef = useRef<HTMLButtonElement>(null);
  const toolsRef = useRef<HTMLDivElement>(null);
  const [asking, setAsking] = useState(false);
  const [toolsOpen, setToolsOpen] = useState(false);
  const [closingSave, setClosingSave] = useState(false);
  /** Set once the editor has been told to close: a late popstate (from our own history.back) is ignored. */
  const left = useRef(false);
  /** What to do after leaving (open a page tool), kept while the confirm is shown. */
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
    setToolsOpen(false);
    left.current = true;
    live.current.onClose();
    if (marked()) window.history.back();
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
        window.history.back();
      });
    };
  }, []);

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

  // The tools menu takes focus; a pointer outside closes it (Escape and focus leaving are handled on the element).
  useEffect(() => {
    if (!toolsOpen) return undefined;
    toolsRef.current?.querySelector<HTMLElement>('[role="menuitem"]')?.focus({ preventScroll: true });
    const outside = (event: Event) => { if (!toolsRef.current?.contains(event.target as Node)) setToolsOpen(false); };
    document.addEventListener("pointerdown", outside, true);
    return () => document.removeEventListener("pointerdown", outside, true);
  }, [toolsOpen]);
  const closeTools = () => {
    setToolsOpen(false);
    toolsRef.current?.querySelector<HTMLElement>(".esh-tools__btn")?.focus({ preventScroll: true });
  };

  const saveThenClose = async () => {
    setAsking(false);
    setClosingSave(true);
    try {
      if ((await onSave()) === true) leave();
      else after.current = null;
    } finally { setClosingSave(false); }
  };

  const cannotSave = saveDisabled ?? (saving || !dirty);
  const status = saving ? "Đang lưu…" : dirty ? "Chưa lưu" : "Đã lưu";

  return createPortal(
    <div ref={rootRef} className="esh" role="dialog" aria-modal="true" aria-label="Trình soạn slide toàn màn hình" tabIndex={-1} hidden={hidden || undefined}>
      <header className="esh-top">
        <button type="button" className="esh-iconbtn" aria-label="Đóng toàn màn hình" title={saving ? "Đang lưu…" : "Đóng toàn màn hình (Esc)"} disabled={saving} onClick={() => requestClose()}><X size={20} aria-hidden="true" /></button>
        <div className="esh-titles">
          <strong className="esh-lesson" title={title}>{title}</strong>
          {slideLabel && <span className="esh-slide" title={slideLabel}>{slideLabel}</span>}
        </div>
        <div className="esh-actions">
          {tools && tools.length > 0 && onTool && (
            <div
              ref={toolsRef}
              className="esh-tools"
              onKeyDown={(event) => {
                if (!toolsOpen) return;
                if (event.key === "Escape") { event.preventDefault(); event.stopPropagation(); closeTools(); return; }
                if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
                const items = Array.from(toolsRef.current?.querySelectorAll<HTMLElement>('[role="menuitem"]') ?? []);
                if (!items.length) return;
                event.preventDefault();
                const at = items.indexOf(document.activeElement as HTMLElement);
                items[(at + (event.key === "ArrowDown" ? 1 : -1) + items.length) % items.length].focus();
              }}
              onBlur={(event) => { if (toolsOpen && !toolsRef.current?.contains(event.relatedTarget as Node | null)) setToolsOpen(false); }}
            >
              <button type="button" className="esh-btn esh-tools__btn" aria-label="Ghi chú, ảnh, hướng dẫn vẽ…" aria-haspopup="menu" aria-expanded={toolsOpen} title="Ghi chú, ảnh, hướng dẫn vẽ và SVG AI nằm trên trang soạn" disabled={saving} onClick={() => setToolsOpen((v) => !v)}>
                <PanelsTopLeft size={16} aria-hidden="true" /><span className="esh-tools__label">Ghi chú, ảnh, hướng dẫn vẽ…</span><ChevronDown size={14} aria-hidden="true" />
              </button>
              {toolsOpen && (
                <div className="esh-tools__menu" role="menu" aria-label="Công cụ trên trang soạn">
                  <p className="esh-tools__hint" aria-hidden="true">Mở trên trang soạn (rời toàn màn hình)</p>
                  {tools.map((tool) => (
                    <button key={tool.id} type="button" role="menuitem" onClick={() => { setToolsOpen(false); requestClose(() => onTool(tool.id)); }}>{tool.label}</button>
                  ))}
                </div>
              )}
            </div>
          )}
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
              <button ref={stayRef} type="button" className="esh-btn" onClick={stay}>Ở lại</button>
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
