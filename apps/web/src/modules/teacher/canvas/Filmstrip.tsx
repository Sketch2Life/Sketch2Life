import { createContext, useContext, useEffect, useLayoutEffect, useRef, useState, type DragEvent, type KeyboardEvent, type RefObject } from "react";
import { ChevronDown, ChevronUp, Copy, MoreHorizontal, Plus, SquarePlus, Trash2 } from "lucide-react";
import type { PresentationRevision } from "../../../shared/api/teacherPresentationApi";
import { LAYOUT_LABELS, isSlideLayout } from "../../../shared/slides/slideBlocks";
import { MAX_SLIDES } from "./SlideRail";
import { canvasOf, type CanvasBlock } from "./canvasTypes";
import { canvasRevisionKey, useSlideThumbnail } from "./useSlideThumbnail";

type Slide = PresentationRevision["slides"][number];

export interface FilmstripProps {
  slides: Slide[];
  selectedId: string;
  occurrenceId: string;
  onSelect: (id: string) => void;
  /** A new slide after this one (null: at the end). */
  onAdd: (afterId: string | null) => void;
  onDuplicate: (id: string) => void;
  onDelete: (id: string) => void;
  onMove: (id: string, toIndex: number) => void;
  /** A save in progress: the strip is inert. */
  disabled?: boolean;
}

const THUMB_W = 128;
const THUMB_H = (THUMB_W * 9) / 16;
/** Tiles this far outside the visible strip already render their snapshot, so scrolling rarely shows a blank. */
const NEAR = "0px 600px";

export const slideName = (slide: Slide) => slide.title || (slide.layout === "FREE" ? "Trang tự do" : "Chưa có tiêu đề");

/**
 * "Seen" tracking for the strip's tiles: one IntersectionObserver for the scroller. A tile renders its snapshot once it
 * has come near the visible part and keeps it. Without IntersectionObserver (old browsers, tests) every tile is seen.
 */
type Watch = (el: Element, onSeen: () => void) => () => void;
const WatchContext = createContext<Watch | null>(null);

function useWatcher(rootRef: RefObject<HTMLElement | null>): Watch | null {
  const [watch, setWatch] = useState<Watch | null>(null);
  useLayoutEffect(() => {
    if (typeof IntersectionObserver === "undefined") return undefined;
    const waiting = new Map<Element, () => void>();
    const observer = new IntersectionObserver((entries) => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        const seen = waiting.get(entry.target);
        waiting.delete(entry.target);
        observer.unobserve(entry.target);
        seen?.();
      }
    }, { root: rootRef.current, rootMargin: NEAR });
    setWatch(() => (el: Element, onSeen: () => void) => {
      waiting.set(el, onSeen);
      observer.observe(el);
      return () => { waiting.delete(el); observer.unobserve(el); };
    });
    return () => observer.disconnect();
  }, [rootRef]);
  return watch;
}

function useSeen(ref: RefObject<HTMLElement | null>): boolean {
  const watch = useContext(WatchContext);
  const supported = typeof IntersectionObserver !== "undefined";
  const [seen, setSeen] = useState(!supported);
  useEffect(() => {
    const el = ref.current;
    if (seen || !watch || !el) return undefined;
    return watch(el, () => setSeen(true));
  }, [watch, seen, ref]);
  return seen;
}

/** A FREE slide as its snapshot image (rendered through the shared thumbnail queue); never a live Konva stage. */
function SnapThumb({ slideId, canvas, occurrenceId, active }: { slideId: string; canvas: CanvasBlock; occurrenceId: string; active: boolean }) {
  const url = useSlideThumbnail(canvas, occurrenceId, canvasRevisionKey(slideId, canvas), active);
  return url
    ? <img className="fst-snap" src={url} alt="" width={THUMB_W} height={THUMB_H} draggable={false} />
    : <span className="fst-thumb-fill" style={{ background: canvas.background }} />;
}

function Thumb({ slide, occurrenceId, active }: { slide: Slide; occurrenceId: string; active: boolean }) {
  const ref = useRef<HTMLSpanElement>(null);
  const seen = useSeen(ref);
  const canvas = slide.layout === "FREE" ? canvasOf(slide) : null;
  if (!canvas) {
    const layout = LAYOUT_LABELS[slide.layout && isSlideLayout(slide.layout) ? slide.layout : "TEXT"];
    return <span className="fst-thumb fst-thumb--text" aria-hidden="true"><strong>{slide.title || "Chưa có tiêu đề"}</strong><small>{layout}</small></span>;
  }
  return (
    <span ref={ref} className={`fst-thumb${seen ? "" : " fst-thumb-wait"}`} aria-hidden="true">
      {seen ? <SnapThumb slideId={slide.slide_id} canvas={canvas} occurrenceId={occurrenceId} active={active} /> : <span className="fst-thumb-fill" style={{ background: canvas.background }} />}
    </span>
  );
}

/**
 * The slide filmstrip along the bottom of the full-screen editor (like Canva): every slide (block and free) as a 16:9
 * snapshot with its number, the current one outlined in the accent colour, a "+" tile at the end, a ⋯ / right-click
 * menu (Nhân đôi, Thêm slide sau, Xóa), drag to reorder, arrow keys to move between slides (Alt+arrow moves the slide),
 * and a collapse toggle that leaves a thin bar.
 */
export function Filmstrip({ slides, selectedId, occurrenceId, onSelect, onAdd, onDuplicate, onDelete, onMove, disabled }: FilmstripProps) {
  const [collapsed, setCollapsed] = useState(false);
  const [dragId, setDragId] = useState<string | null>(null);
  const [overId, setOverId] = useState<string | null>(null);
  const [menu, setMenu] = useState<{ id: string; left: number } | null>(null);
  const rootRef = useRef<HTMLElement>(null);
  const listRef = useRef<HTMLOListElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);
  /** Focus follows the selection when the keyboard (or a menu command) moved it. */
  const focusSelected = useRef(false);
  const watch = useWatcher(listRef);

  const selectedIndex = slides.findIndex((slide) => slide.slide_id === selectedId);
  const current = selectedIndex < 0 ? 0 : selectedIndex;
  const last = slides.length - 1;
  const full = slides.length >= MAX_SLIDES;

  // A save in progress makes the strip inert, including an open menu or a drag.
  useEffect(() => { if (disabled) { setMenu(null); setDragId(null); setOverId(null); } }, [disabled]);

  // The current slide is always in view; focus follows it after keyboard moves and menu commands.
  useLayoutEffect(() => {
    if (collapsed) return;
    const tile = listRef.current?.querySelector<HTMLElement>(`[data-slide="${CSS.escape(selectedId)}"]`);
    if (!tile) return;
    tile.closest("li")?.scrollIntoView?.({ block: "nearest", inline: "nearest" });
    if (focusSelected.current) { focusSelected.current = false; tile.focus({ preventScroll: true }); }
  }, [selectedId, collapsed, slides.length]);

  // The menu takes focus when it opens; an outside pointerdown closes it.
  useEffect(() => {
    if (!menu) return undefined;
    menuRef.current?.querySelector<HTMLElement>("button:not(:disabled)")?.focus({ preventScroll: true });
    const outside = (event: MouseEvent) => {
      const target = event.target as Node;
      if (!menuRef.current?.contains(target) && !(target instanceof Element && target.closest(`[data-more="${CSS.escape(menu.id)}"]`))) setMenu(null);
    };
    document.addEventListener("mousedown", outside);
    return () => document.removeEventListener("mousedown", outside);
  }, [menu]);

  const openMenu = (id: string, anchor: HTMLElement) => {
    if (disabled) return;
    const root = rootRef.current?.getBoundingClientRect();
    const box = anchor.getBoundingClientRect();
    setMenu({ id, left: Math.max(8, box.left - (root?.left ?? 0)) });
  };
  const closeMenu = (refocus: boolean) => {
    const id = menu?.id;
    setMenu(null);
    if (refocus && id) queueMicrotask(() => listRef.current?.querySelector<HTMLElement>(`[data-more="${CSS.escape(id)}"]`)?.focus({ preventScroll: true }));
  };
  const run = (command: () => void) => { setMenu(null); focusSelected.current = true; command(); };

  const onMenuKey = (event: KeyboardEvent<HTMLElement>) => {
    if (event.key === "Escape") { event.stopPropagation(); event.preventDefault(); closeMenu(true); return; }
    if (event.key !== "ArrowUp" && event.key !== "ArrowDown") return;
    event.preventDefault();
    const buttons = Array.from(event.currentTarget.querySelectorAll<HTMLButtonElement>("button:not(:disabled)"));
    if (buttons.length === 0) return;
    const at = buttons.indexOf(document.activeElement as HTMLButtonElement);
    buttons[(at + (event.key === "ArrowDown" ? 1 : -1) + buttons.length) % buttons.length].focus();
  };

  const go = (index: number) => {
    const target = slides[Math.max(0, Math.min(last, index))];
    if (!target) return;
    focusSelected.current = true;
    if (target.slide_id === selectedId) listRef.current?.querySelector<HTMLElement>(`[data-slide="${CSS.escape(target.slide_id)}"]`)?.focus();
    else onSelect(target.slide_id);
  };

  const onTileKey = (event: KeyboardEvent<HTMLButtonElement>, id: string, index: number) => {
    const back = event.key === "ArrowLeft" || event.key === "ArrowUp";
    const forward = event.key === "ArrowRight" || event.key === "ArrowDown";
    if (event.altKey) {
      if (disabled || (!back && !forward)) return;
      event.preventDefault();
      const to = index + (back ? -1 : 1);
      if (to < 0 || to > last) return;
      focusSelected.current = true;
      onMove(id, to);
      return;
    }
    if (event.ctrlKey || event.metaKey) return;
    if (back) { event.preventDefault(); go(index - 1); }
    else if (forward) { event.preventDefault(); go(index + 1); }
    else if (event.key === "Home") { event.preventDefault(); go(0); }
    else if (event.key === "End") { event.preventDefault(); go(last); }
  };

  const endDrag = () => { setDragId(null); setOverId(null); };
  const onDrop = (event: DragEvent, targetIndex: number) => {
    event.preventDefault();
    const id = dragId;
    const from = id === null ? -1 : slides.findIndex((slide) => slide.slide_id === id);
    endDrag();
    if (disabled || id === null || from < 0 || from === targetIndex) return;
    onMove(id, targetIndex);
  };

  const menuIndex = menu ? slides.findIndex((slide) => slide.slide_id === menu.id) : -1;
  const counter = `Slide ${slides.length ? current + 1 : 0} / ${slides.length}`;

  return (
    <WatchContext.Provider value={watch}>
      <aside ref={rootRef} className="fst" aria-label="Danh sách slide" data-collapsed={collapsed || undefined}>
        <div className="fst-head">
          <button type="button" className="fst-toggle" aria-expanded={!collapsed} aria-label={collapsed ? "Hiện danh sách slide" : "Ẩn danh sách slide"} title={collapsed ? "Hiện danh sách slide" : "Ẩn danh sách slide"} onClick={() => { setMenu(null); setCollapsed((v) => !v); }}>
            {collapsed ? <ChevronUp size={16} aria-hidden="true" /> : <ChevronDown size={16} aria-hidden="true" />}
          </button>
          <span className="fst-count">{counter}</span>
        </div>
        {!collapsed && (
          <ol ref={listRef} className="fst-list" onKeyDown={(event) => { if (event.key === "Escape" && dragId !== null) endDrag(); }}>
            {slides.map((slide, index) => {
              const id = slide.slide_id;
              const selected = id === selectedId || (selectedIndex < 0 && index === 0);
              return (
                <li
                  key={id}
                  className="fst-item"
                  draggable={!disabled}
                  data-dragging={dragId === id ? "true" : undefined}
                  data-over={overId === id && dragId !== id ? "true" : undefined}
                  data-menu={menu?.id === id ? "open" : undefined}
                  onDragStart={(event) => {
                    if (disabled) return;
                    setDragId(id); setMenu(null);
                    event.dataTransfer?.setData?.("text/plain", id);
                    if (event.dataTransfer) event.dataTransfer.effectAllowed = "move";
                  }}
                  onDragOver={(event) => { if (dragId === null) return; event.preventDefault(); if (event.dataTransfer) event.dataTransfer.dropEffect = "move"; setOverId(id); }}
                  onDragLeave={() => setOverId((cur) => (cur === id ? null : cur))}
                  onDrop={(event) => onDrop(event, index)}
                  onDragEnd={endDrag}
                >
                  <button
                    type="button"
                    className="fst-tile"
                    data-slide={id}
                    aria-label={`Slide ${index + 1}: ${slideName(slide)}`}
                    aria-current={id === selectedId ? "true" : undefined}
                    aria-keyshortcuts="ArrowLeft ArrowRight Home End Alt+ArrowLeft Alt+ArrowRight"
                    tabIndex={selected ? 0 : -1}
                    title={slideName(slide)}
                    onClick={() => onSelect(id)}
                    onKeyDown={(event) => onTileKey(event, id, index)}
                    onContextMenu={(event) => { event.preventDefault(); openMenu(id, event.currentTarget); }}
                  >
                    <Thumb slide={slide} occurrenceId={occurrenceId} active={id === selectedId} />
                    <span className="fst-no" aria-hidden="true">{index + 1}</span>
                  </button>
                  <button
                    type="button"
                    className="fst-more"
                    data-more={id}
                    aria-label={`Thao tác slide ${index + 1}`}
                    title="Thao tác slide"
                    aria-haspopup="menu"
                    aria-expanded={menu?.id === id}
                    tabIndex={selected ? 0 : -1}
                    disabled={disabled}
                    onClick={(event) => { if (menu?.id === id) closeMenu(true); else openMenu(id, event.currentTarget.parentElement ?? event.currentTarget); }}
                  >
                    <MoreHorizontal size={16} aria-hidden="true" />
                  </button>
                </li>
              );
            })}
            <li className="fst-item fst-item--add">
              <button type="button" className="fst-add" aria-label="Thêm slide" title="Thêm slide" disabled={disabled || full} onClick={() => onAdd(slides[current]?.slide_id ?? null)}>
                <Plus size={22} aria-hidden="true" />
              </button>
            </li>
          </ol>
        )}
        {menu && menuIndex >= 0 && (
          <div ref={menuRef} className="fst-menu" role="menu" aria-label={`Thao tác slide ${menuIndex + 1}`} style={{ left: menu.left }} onKeyDown={onMenuKey}>
            <button type="button" role="menuitem" aria-label={`Nhân đôi — slide ${menuIndex + 1}`} disabled={disabled || full} onClick={() => run(() => onDuplicate(menu.id))}><Copy size={15} aria-hidden="true" />Nhân đôi</button>
            <button type="button" role="menuitem" aria-label={`Thêm slide sau — slide ${menuIndex + 1}`} disabled={disabled || full} onClick={() => { setMenu(null); onAdd(menu.id); }}><SquarePlus size={15} aria-hidden="true" />Thêm slide sau</button>
            <button type="button" role="menuitem" aria-label={`Xóa — slide ${menuIndex + 1}`} disabled={disabled || slides.length <= 1} onClick={() => run(() => onDelete(menu.id))}><Trash2 size={15} aria-hidden="true" />Xóa</button>
          </div>
        )}
      </aside>
    </WatchContext.Provider>
  );
}
