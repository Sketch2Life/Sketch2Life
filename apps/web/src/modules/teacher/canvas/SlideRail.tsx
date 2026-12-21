import { useEffect, useRef, useState, type DragEvent, type KeyboardEvent } from "react";
import { ArrowDown, ArrowUp, Copy, MoreVertical, Plus, Trash2 } from "lucide-react";
import { Button } from "../../../shared/ui";
import type { PresentationRevision } from "../../../shared/api/teacherPresentationApi";
import { LAYOUT_LABELS, isSlideLayout } from "../../../shared/slides/slideBlocks";
import { newId } from "./canvasModel";
import { canvasOf, type CanvasBlock } from "./canvasTypes";
import { canvasRevisionKey, useSlideThumbnail } from "./useSlideThumbnail";

type Slide = PresentationRevision["slides"][number];

/** Backend cap on slides in one presentation. */
export const MAX_SLIDES = 100;
const THUMB_W = 160;
const THUMB_H = (THUMB_W * 9) / 16;

export interface SlideRailProps {
  slides: PresentationRevision["slides"];
  selectedId: string;
  occurrenceId: string;
  onSelect: (id: string) => void;
  onMove: (id: string, toIndex: number) => void;
  onAdd: () => void;
  onDuplicate: (id: string) => void;
  onDelete: (id: string) => void;
  disabled?: boolean;
}

/**
 * A copy of a slide for "Nhân bản": deep-copied, no uploaded media link, and every canvas element
 * gets a fresh id so the two slides never share element ids. Never mutates the original.
 */
export function duplicateSlideContent(slide: Slide, slideId: string): Slide {
  const copy = structuredClone(slide) as Slide;
  copy.slide_id = slideId;
  copy.media = null;
  copy.media_state = null;
  for (const block of copy.blocks ?? []) {
    if (block.type === "CANVAS") for (const el of block.elements) el.id = newId();
  }
  return copy;
}

/**
 * A free slide as a snapshot image (no live Konva stage per slide): rendered once per committed revision through the
 * thumbnail queue, the selected slide first. konva is downloaded only when the first snapshot is taken.
 */
function CanvasThumb({ slideId, canvas, occurrenceId, active }: { slideId: string; canvas: CanvasBlock; occurrenceId: string; active: boolean }) {
  const url = useSlideThumbnail(canvas, occurrenceId, canvasRevisionKey(slideId, canvas), active);
  return (
    <span className="tsl-rail-thumb" aria-hidden="true">
      {url
        ? <img className="tsl-rail-snap" src={url} alt="" width={THUMB_W} height={THUMB_H} draggable={false} style={{ display: "block", width: "100%", height: "100%", objectFit: "cover" }} />
        : <span style={{ display: "block", width: "100%", height: "100%", background: canvas.background }} />}
    </span>
  );
}

function Thumb({ slide, occurrenceId, active }: { slide: Slide; occurrenceId: string; active: boolean }) {
  const canvas = slide.layout === "FREE" ? canvasOf(slide) : null;
  const layout = LAYOUT_LABELS[slide.layout && isSlideLayout(slide.layout) ? slide.layout : "TEXT"];
  if (canvas) return <CanvasThumb slideId={slide.slide_id} canvas={canvas} occurrenceId={occurrenceId} active={active} />;
  return <span className="tsl-rail-thumb tsl-rail-thumb-text"><strong>{slide.title || "Chưa có tiêu đề"}</strong><small>{layout}{slide.media ? " · có hình" : ""}</small></span>;
}

export function SlideRail({ slides, selectedId, occurrenceId, onSelect, onMove, onAdd, onDuplicate, onDelete, disabled }: SlideRailProps) {
  const [dragId, setDragId] = useState<string | null>(null);
  const [overId, setOverId] = useState<string | null>(null);
  const [menuId, setMenuId] = useState<string | null>(null);

  const listRef = useRef<HTMLOListElement>(null);
  const focusOnOpen = useRef(false);

  // Focus moves into the menu when it opens.
  useEffect(() => {
    if (menuId === null || !focusOnOpen.current) return;
    focusOnOpen.current = false;
    listRef.current?.querySelector<HTMLElement>('[role="menu"] button:not(:disabled)')?.focus();
  }, [menuId]);

  // A save in progress makes the whole rail inert, including an open menu.
  useEffect(() => { if (disabled) { setMenuId(null); setDragId(null); setOverId(null); } }, [disabled]);

  // Outside click closes the menu.
  useEffect(() => {
    if (menuId === null) return undefined;
    const close = (event: MouseEvent) => {
      if (!(event.target instanceof Node) || !listRef.current?.querySelector('.tsl-rail-row[data-menu="open"]')?.contains(event.target)) setMenuId(null);
    };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [menuId]);

  /** Closes the menu and puts focus back on its trigger (or the first slide if the slide is gone). */
  const closeMenu = (id: string) => {
    setMenuId(null);
    queueMicrotask(() => {
      const list = listRef.current;
      (list?.querySelector<HTMLElement>(`[data-more="${CSS.escape(id)}"]`) ?? list?.querySelector<HTMLElement>(".tsl-rail-item"))?.focus();
    });
  };

  const onMenuKey = (event: KeyboardEvent<HTMLElement>, id: string) => {
    if (event.key === "Escape") { event.stopPropagation(); closeMenu(id); return; }
    if (event.key !== "ArrowUp" && event.key !== "ArrowDown") return;
    event.preventDefault();
    const buttons = Array.from(event.currentTarget.querySelectorAll<HTMLButtonElement>("button:not(:disabled)"));
    if (buttons.length === 0) return;
    const at = buttons.indexOf(document.activeElement as HTMLButtonElement);
    const step = event.key === "ArrowDown" ? 1 : -1;
    buttons[(at + step + buttons.length) % buttons.length].focus();
  };

  const endDrag = () => { setDragId(null); setOverId(null); };
  const last = slides.length - 1;

  const onDrop = (event: DragEvent, targetIndex: number) => {
    event.preventDefault();
    const from = dragId === null ? -1 : slides.findIndex((s) => s.slide_id === dragId);
    const id = dragId;
    endDrag();
    if (disabled || id === null || from < 0 || from === targetIndex) return;
    onMove(id, targetIndex);
  };

  const onItemKey = (event: KeyboardEvent, id: string, index: number) => {
    if (disabled || !event.altKey) return;
    if (event.key === "ArrowUp" && index > 0) { event.preventDefault(); onMove(id, index - 1); }
    else if (event.key === "ArrowDown" && index < last) { event.preventDefault(); onMove(id, index + 1); }
  };

  return (
    <aside className="tsl-rail" aria-label="Danh sách slide">
      <div className="tsl-rail-head">
        <h2>Slide <span>{slides.length}</span></h2>
        <Button type="button" variant="secondary" disabled={disabled || slides.length >= MAX_SLIDES} onClick={onAdd}><Plus size={15} aria-hidden="true" />Thêm slide</Button>
      </div>
      <ol ref={listRef} className="tsl-rail-list" onKeyDown={(event) => { if (event.key === "Escape") { endDrag(); setMenuId(null); } }}>
        {slides.map((slide, index) => {
          const id = slide.slide_id;
          const open = menuId === id;
          return (
            <li
              key={id}
              className="tsl-rail-row"
              draggable={!disabled}
              data-menu={open ? "open" : undefined}
              data-dragging={dragId === id ? "true" : undefined}
              data-over={overId === id && dragId !== id ? "true" : undefined}
              onDragStart={(event) => {
                if (disabled) return;
                setDragId(id); setMenuId(null);
                event.dataTransfer?.setData?.("text/plain", id);
                if (event.dataTransfer) event.dataTransfer.effectAllowed = "move";
              }}
              onDragOver={(event) => { if (dragId === null) return; event.preventDefault(); if (event.dataTransfer) event.dataTransfer.dropEffect = "move"; setOverId(id); }}
              onDragLeave={() => setOverId((current) => (current === id ? null : current))}
              onDrop={(event) => onDrop(event, index)}
              onDragEnd={endDrag}
            >
              <button type="button" className="tsl-rail-item" aria-label={slide.layout === "FREE" ? `Slide ${index + 1}: ${slide.title || "Trang tự do"}` : undefined} aria-keyshortcuts="Alt+ArrowUp Alt+ArrowDown" aria-current={id === selectedId ? "true" : undefined} onClick={() => onSelect(id)} onKeyDown={(event) => onItemKey(event, id, index)}>
                <span className="tsl-rail-no">{index + 1}</span>
                <Thumb slide={slide} occurrenceId={occurrenceId} active={id === selectedId} />
              </button>
              <button type="button" className="tsl-rail-more" aria-label={`Thao tác slide ${index + 1}`} data-more={id} aria-haspopup="menu" aria-expanded={open} disabled={disabled} onClick={() => { if (open) { closeMenu(id); } else { focusOnOpen.current = true; setMenuId(id); } }}><MoreVertical size={15} aria-hidden="true" /></button>
              {open && (
                <div className="tsl-rail-menu" role="menu" aria-label={`Thao tác slide ${index + 1}`} onKeyDown={(event) => onMenuKey(event, id)}>
                  <button type="button" role="menuitem" aria-label={`Đưa lên — slide ${index + 1}`} disabled={disabled || index === 0} onClick={() => { closeMenu(id); onMove(id, index - 1); }}><ArrowUp size={15} aria-hidden="true" />Đưa lên</button>
                  <button type="button" role="menuitem" aria-label={`Đưa xuống — slide ${index + 1}`} disabled={disabled || index === last} onClick={() => { closeMenu(id); onMove(id, index + 1); }}><ArrowDown size={15} aria-hidden="true" />Đưa xuống</button>
                  <button type="button" role="menuitem" aria-label={`Nhân bản — slide ${index + 1}`} disabled={disabled || slides.length >= MAX_SLIDES} onClick={() => { closeMenu(id); onDuplicate(id); }}><Copy size={15} aria-hidden="true" />Nhân bản</button>
                  <button type="button" role="menuitem" aria-label={`Xóa — slide ${index + 1}`} disabled={disabled || slides.length <= 1} onClick={() => { closeMenu(id); onDelete(id); }}><Trash2 size={15} aria-hidden="true" />Xóa</button>
                </div>
              )}
            </li>
          );
        })}
      </ol>
    </aside>
  );
}
