import { useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";

/*
 * One row of cards that scrolls sideways (arrows, Shift + wheel, trackpad; the plain wheel goes on scrolling the panel),
 * or, under "Xem tất cả", a grid of all of them with a way back to the same place.
 */
export function HorizontalShelf({ title, hidden, onAllChange, children }: {
  title: string;
  /** Another part of the panel has the whole view. */
  hidden?: boolean;
  onAllChange?(all: boolean): void;
  children: ReactNode;
}) {
  const [all, setAll] = useState(false);
  const [more, setMore] = useState({ left: false, right: false });
  const root = useRef<HTMLElement>(null);
  const row = useRef<HTMLUListElement>(null);
  const place = useRef({ row: 0, panel: null as number | null });
  const scroller = () => root.current?.closest<HTMLElement>(".ed-add-scroll") ?? null;
  const measure = () => {
    const list = row.current;
    if (!list) return;
    // A few pixels are the row's own padding, not a hidden card.
    const left = list.scrollLeft > 4;
    const right = list.scrollLeft + list.clientWidth < list.scrollWidth - 4;
    setMore((now) => (now.left === left && now.right === right ? now : { left, right }));
  };
  const show = (next: boolean) => {
    if (next) place.current.panel = scroller()?.scrollTop ?? 0;
    setAll(next);
    onAllChange?.(next);
  };
  // Hiding a row, or laying it out as a grid, loses where it was.
  useLayoutEffect(() => {
    if (all || hidden || !row.current) return;
    row.current.scrollLeft = place.current.row;
    const panel = scroller();
    if (panel && place.current.panel !== null) { panel.scrollTop = place.current.panel; place.current.panel = null; }
  }, [all, hidden]);
  useLayoutEffect(measure);
  useLayoutEffect(() => {
    if (!row.current || typeof ResizeObserver === "undefined") return undefined;
    const observer = new ResizeObserver(measure);
    observer.observe(row.current);
    return () => observer.disconnect();
  }, []);
  const move = (sign: number) => row.current?.scrollBy?.({ left: sign * Math.max(120, row.current.clientWidth * 0.8), behavior: "smooth" });

  return (
    <section ref={root} className="ed-shelf" aria-label={title} data-all={all || undefined} hidden={hidden}>
      <header>
        <h3>{title}</h3>
        {all
          ? <button type="button" className="ed-shelf__all" aria-label={`Quay lại từ ${title}`} onClick={() => show(false)}>Quay lại</button>
          : <button type="button" className="ed-shelf__all" aria-label={`Xem tất cả ${title}`} onClick={() => show(true)}>Xem tất cả</button>}
      </header>
      <div className="ed-shelf__body">
        {!all && more.left && <button type="button" className="ed-shelf__arrow" data-side="left" aria-label={`Xem mục trước: ${title}`} onClick={() => move(-1)}><ChevronLeft size={18} aria-hidden="true" /></button>}
        <ul ref={row} className="ed-shelf__row" onScroll={() => { if (!all && row.current) { place.current.row = row.current.scrollLeft; measure(); } }}>{children}</ul>
        {!all && more.right && <button type="button" className="ed-shelf__arrow" data-side="right" aria-label={`Xem mục sau: ${title}`} onClick={() => move(1)}><ChevronRight size={18} aria-hidden="true" /></button>}
      </div>
    </section>
  );
}
