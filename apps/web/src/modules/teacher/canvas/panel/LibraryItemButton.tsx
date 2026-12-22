import type { LibraryItem } from "./panelItems";
import { useLibraryDrag } from "../useLibraryDrag";

export function LibraryItemButton({ item, onAdd, disabled, onImageLoad, variant = "tile", caption, dragDisabled }: {
  item: LibraryItem; onAdd(item: LibraryItem): void; disabled?: boolean;
  onImageLoad?(image: HTMLImageElement): void;
  /** "card": a picture with its caption (a guide step); "chip": one short word (a part of a step). */
  dragDisabled?: boolean;
  variant?: "tile" | "card" | "chip" | "row"; caption?: string;
}) {
  const { shape, src, text } = item.preview;
  const { handlers, dragging } = useLibraryDrag(item, { onClickAdd: onAdd, disabled, dragDisabled });
  return (
    <button type="button" className={`ed-library-item ed-library-item--${variant}`} data-testid={`editor-library-item-${item.id}`} data-item={item.id}
      aria-label={item.label} disabled={disabled} data-dragging={dragging || undefined} {...handlers}>
      {shape && <svg viewBox="0 0 32 32" width="32" height="32" aria-hidden="true">
        {shape === "RECT" && <rect x="5" y="5" width="22" height="22" rx="4" fill="currentColor" />}
        {shape === "ELLIPSE" && <circle cx="16" cy="16" r="11" fill="currentColor" />}
        {shape === "TRIANGLE" && <path d="M16 4 28 27H4Z" fill="currentColor" />}
        {shape === "STAR" && <path d="M16 3l4 8 9 1-7 6 2 10-8-5-8 5 2-10-7-6 9-1Z" fill="currentColor" />}
        {shape === "LINE" && <path d="M5 24 27 8" fill="none" stroke="currentColor" strokeWidth="3" />}
        {shape === "ARROW" && <path d="M4 16h22m-7-7 7 7-7 7" fill="none" stroke="currentColor" strokeWidth="3" />}
      </svg>}
      {src && <img src={src} alt="" draggable={false} onLoad={(event) => onImageLoad?.(event.currentTarget)} />}
      {text && <span aria-hidden="true" className="ed-library-item-sample">{text}</span>}
      <span className="ed-library-item-label">{caption ?? item.label}</span>
    </button>
  );
}
