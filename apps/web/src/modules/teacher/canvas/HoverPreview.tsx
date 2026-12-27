import { useEffect, useLayoutEffect, useRef, useState, type LiHTMLAttributes, type ReactNode } from "react";
import { createPortal } from "react-dom";
import "./editor-chrome.css";
import type { CanvasBlock } from "./canvasTypes";
import { requestShot } from "./previewShots";

/*
 * The one large preview of the add panel. A card is wrapped in it; after a short rest of the pointer (or keyboard
 * focus) a picture of what the card holds appears beside the panel. It never takes a click or a drag.
 */

export const PREVIEW_DELAY_MS = 250;
const WIDTH = 420;
/** The main picture is drawn at twice the width it is shown at; the small ones need much less. */
const MAIN_PX = 840;
const SMALL_PX = 240;
const EDGE = 8;

export type PreviewShot = { src: string | undefined } | { key: string; canvas: CanvasBlock };
export interface PreviewContent {
  name: string;
  meta?: string;
  hint?: string;
  /** The first one is shown large, the others small under it. */
  shots: PreviewShot[];
}

interface Anchor { card: DOMRect; panelRight: number; fallback?: string }

/*
 * A click that adds something moves the cards under a resting pointer: no preview until the pointer has really moved on.
 * This is where the last click was; an "enter" at that very spot is the page moving, not the teacher.
 */
let clickedAt: { x: number; y: number } | null = null;
const STILL_PX = 4;

export function HoverPreview({ preview, occurrenceId = "", children, onPointerEnter, onFocus, onPointerDown, onClickCapture, ...rest }:
LiHTMLAttributes<HTMLLIElement> & { preview(): PreviewContent; occurrenceId?: string; children: ReactNode }) {
  const [anchor, setAnchor] = useState<Anchor | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const pointer = useRef("");
  /** Just clicked: nothing for this card until the pointer leaves it. */
  const clicked = useRef(false);
  const close = () => { clearTimeout(timer.current); setAnchor(null); };
  const open = (card: HTMLElement) => {
    clearTimeout(timer.current);
    timer.current = setTimeout(() => {
      if (!card.isConnected) return;
      const box = card.getBoundingClientRect();
      setAnchor({ card: box, panelRight: card.closest("aside")?.getBoundingClientRect().right ?? box.right, fallback: card.querySelector("img")?.src });
    }, PREVIEW_DELAY_MS);
  };
  useEffect(() => () => clearTimeout(timer.current), []);
  useEffect(() => {
    // Turning the wheel means "scroll", also while the preview is still waiting.
    window.addEventListener("wheel", close, true);
    window.addEventListener("dragstart", close, true);
    return () => { window.removeEventListener("wheel", close, true); window.removeEventListener("dragstart", close, true); };
  }, []);
  useEffect(() => {
    if (!anchor) return undefined;
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      event.preventDefault();
      event.stopPropagation();
      close();
    };
    window.addEventListener("keydown", onKey, true);
    window.addEventListener("scroll", close, true);
    return () => { window.removeEventListener("keydown", onKey, true); window.removeEventListener("scroll", close, true); };
  }, [anchor]);

  return (
    <li {...rest}
      onPointerEnter={(event) => {
        onPointerEnter?.(event);
        pointer.current = event.pointerType;
        // Buttons held: something is being dragged across the card.
        if (event.pointerType === "touch" || event.buttons) return;
        if (clickedAt && Math.hypot(event.clientX - clickedAt.x, event.clientY - clickedAt.y) <= STILL_PX) return;
        clickedAt = null;
        if (!clicked.current) open(event.currentTarget);
      }}
      onPointerLeave={() => { clicked.current = false; close(); }}
      onClickCapture={(event) => {
        // The second click of a double click must not use whatever card is under the pointer by then.
        if (event.detail > 1) { event.preventDefault(); event.stopPropagation(); return; }
        onClickCapture?.(event);
        // A key press "clicks" with no detail and no place.
        if (event.detail > 0) { clickedAt = { x: event.clientX, y: event.clientY }; clicked.current = true; }
        close();
      }}
      onPointerDown={(event) => { onPointerDown?.(event); pointer.current = event.pointerType || "mouse"; close(); }}
      onFocus={(event) => {
        onFocus?.(event);
        // A press focuses the card too; only the keyboard (no pointer on it) asks for a preview this way.
        if (!pointer.current) open(event.currentTarget);
      }}
      onBlur={() => { pointer.current = ""; close(); }}>
      {children}
      {anchor && createPortal(<PreviewCard anchor={anchor} content={preview()} occurrenceId={occurrenceId} />, document.body)}
    </li>
  );
}

function PreviewCard({ anchor, content, occurrenceId }: { anchor: Anchor; content: PreviewContent; occurrenceId: string }) {
  const box = useRef<HTMLDivElement>(null);
  const [, setLoaded] = useState(0);
  const [top, setTop] = useState(EDGE);
  const room = window.innerWidth - anchor.panelRight - 2 * EDGE;
  const width = Math.min(WIDTH, Math.max(260, room), window.innerWidth - 2 * EDGE);
  const left = Math.max(EDGE, Math.min(anchor.panelRight + EDGE, window.innerWidth - width - EDGE));
  useLayoutEffect(() => {
    const height = box.current?.offsetHeight ?? 0;
    const next = Math.max(EDGE, Math.min(anchor.card.top - 40, window.innerHeight - height - EDGE));
    if (next !== top) setTop(next);
  });
  const grown = () => setLoaded((value) => value + 1);
  const [main, ...others] = content.shots;
  return (
    <div ref={box} className="ed-root ed-hover-preview" data-testid="editor-hover-preview" role="presentation" style={{ top, left, width }}>
      {main && <div className="ed-hover-preview__main"><Shot shot={main} width={MAIN_PX} occurrenceId={occurrenceId} fallback={anchor.fallback} onLoad={grown} /></div>}
      {others.length > 0 && <div className="ed-hover-preview__others">
        {others.map((shot, index) => <div key={index}><Shot shot={shot} width={SMALL_PX} occurrenceId={occurrenceId} onLoad={grown} /></div>)}
      </div>}
      <strong>{content.name}</strong>
      {content.meta && <span>{content.meta}</span>}
      {content.hint && <span>{content.hint}</span>}
    </div>
  );
}

function Shot({ shot, width, occurrenceId, fallback, onLoad }: { shot: PreviewShot; width: number; occurrenceId: string; fallback?: string; onLoad(): void }) {
  const key = "key" in shot ? shot.key : null;
  const [drawn, setDrawn] = useState<{ key: string; url: string | null }>();
  useEffect(() => {
    if (!("key" in shot)) return undefined;
    let live = true;
    const request = requestShot(shot.key, shot.canvas, occurrenceId, width);
    void request.url.then((url) => { if (live) setDrawn({ key: shot.key, url }); });
    return () => { live = false; request.release(); };
  }, [key, occurrenceId, width]); // eslint-disable-line react-hooks/exhaustive-deps
  const src = "src" in shot ? shot.src : drawn?.key === key ? drawn!.url ?? fallback : undefined;
  return src ? <img src={src} alt="" draggable={false} onLoad={onLoad} /> : <span className="ed-hover-preview__wait">Đang tải…</span>;
}
