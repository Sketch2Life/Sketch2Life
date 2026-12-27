import "../editor-chrome.css";
import { useEffect, useId, useLayoutEffect, useRef, useState, type CSSProperties } from "react";
import { Icon } from "../canvasIcons";
import { FONT_CATALOG, matchesFontName } from "../canvasFonts";
import type { CanvasFontFamily } from "../canvasTypes";
import { Tooltip } from "../Tooltip";
import { topLayer } from "../useKeepInside";
import { keepFocus } from "./barParts";

const HOVER_MS = 150;
const PANEL_W = 260;
const PANEL_H = 420;
const ALL = Object.keys(FONT_CATALOG) as CanvasFontFamily[];

/**
 * The font menu: every font written in its own face (a face is downloaded only once its name is shown, so nothing
 * loads until the menu opens). Resting on a name previews it; any way of closing gives the real font back.
 */
export function FontPicker({ value, used, onPick, onPreview }: {
  /** null: the selected texts use different fonts. */
  value: CanvasFontFamily | null;
  /** Fonts already in the lesson, listed first. */
  used: readonly CanvasFontFamily[];
  onPick: (family: CanvasFontFamily) => void;
  onPreview?: (family: CanvasFontFamily | null) => void;
}) {
  /** Set while open: the panel is fixed to the window, so no toolbar or scroller can cut it off. */
  const [place, setPlace] = useState<CSSProperties | null>(null);
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const uid = useId();
  const root = useRef<HTMLSpanElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const previewRef = useRef(onPreview);
  previewRef.current = onPreview;
  const open = place !== null;
  const panel = useRef<HTMLDivElement>(null);
  // In the top layer, so no panel or strip of the editor lies over it.
  useLayoutEffect(() => { if (open) panel.current?.showPopover?.(); }, [open]);

  const restore = () => { clearTimeout(timer.current); previewRef.current?.(null); };
  const preview = (family: CanvasFontFamily) => {
    clearTimeout(timer.current);
    timer.current = setTimeout(() => previewRef.current?.(family), HOVER_MS);
  };
  const close = (refocus = false) => {
    restore();
    setPlace(null);
    if (refocus) trigger.current?.focus({ preventScroll: true });
  };
  // Removed while open (the selection changed): the real font comes back.
  useEffect(() => () => { clearTimeout(timer.current); previewRef.current?.(null); }, []);

  const found = (list: readonly CanvasFontFamily[]) => list.filter((id) => matchesFontName(FONT_CATALOG[id].name, query));
  const usedFound = found(used);
  const allFound = found(ALL);
  const rows = [...usedFound, ...allFound];
  const rowId = (index: number) => `${uid}-row-${index}`;

  const show = () => {
    const box = trigger.current!.getBoundingClientRect();
    const top = box.bottom + 6;
    setQuery("");
    setActive(Math.max(0, value ? [...used, ...ALL].indexOf(value) : 0));
    setPlace({ top, left: Math.max(8, Math.min(box.left, window.innerWidth - PANEL_W - 8)), width: PANEL_W, maxHeight: Math.max(160, Math.min(PANEL_H, window.innerHeight - top - 8)) });
  };
  const pick = (family: CanvasFontFamily) => {
    close(true);
    if (family !== value) onPick(family);
  };

  useEffect(() => {
    if (!open) return undefined;
    const outside = (event: Event) => { if (!root.current?.contains(event.target as Node)) close(); };
    // Caught first, so Escape closes the menu only and never also deselects the text.
    const escape = (event: globalThis.KeyboardEvent) => {
      if (event.key !== "Escape") return;
      event.stopPropagation();
      event.preventDefault();
      close(true);
    };
    const resize = () => close();
    document.addEventListener("pointerdown", outside, true);
    document.addEventListener("keydown", escape, true);
    window.addEventListener("resize", resize);
    return () => {
      document.removeEventListener("pointerdown", outside, true);
      document.removeEventListener("keydown", escape, true);
      window.removeEventListener("resize", resize);
    };
  }, [open]);

  const move = (step: number) => {
    if (!rows.length) return;
    const next = (active + step + rows.length) % rows.length;
    setActive(next);
    preview(rows[next]);
    document.getElementById(rowId(next))?.scrollIntoView?.({ block: "nearest" });
  };

  const row = (id: CanvasFontFamily, index: number) => (
    <div key={index} id={rowId(index)} role="option" aria-selected={id === value} className={`ed-font__row${index === active ? " is-active" : ""}`}
      style={{ fontFamily: FONT_CATALOG[id].stack }} onMouseDown={keepFocus} onMouseEnter={() => { setActive(index); preview(id); }} onClick={() => pick(id)}>
      {FONT_CATALOG[id].name}
    </div>
  );

  return (
    <span ref={root} className="ed-canvas-pop ed-font-wrap" onBlur={(event) => {
      const next = event.relatedTarget as Node | null;
      if (open && next && !event.currentTarget.contains(next)) close();
    }}>
      <Tooltip label="Phông chữ" hidden={open}>
        <button ref={trigger} type="button" className="ed-canvas-bar__btn ed-font__button" aria-label="Chọn phông chữ" aria-haspopup="listbox"
          aria-expanded={open} style={value ? { fontFamily: FONT_CATALOG[value].stack } : undefined} onMouseDown={keepFocus} onClick={() => (open ? close() : show())}>
          <span>{value ? FONT_CATALOG[value].name : "Nhiều phông"}</span>
          <Icon name="chevron" size={14} />
        </button>
      </Tooltip>
      {place ? (
        <div ref={panel} popover={topLayer()} className="ed-canvas-pop__panel ed-font" style={place}>
          <input
            type="text"
            role="combobox"
            aria-label="Tìm phông chữ"
            aria-expanded="true"
            aria-controls={`${uid}-list`}
            aria-activedescendant={rows.length ? rowId(active) : undefined}
            placeholder="Tìm phông chữ"
            autoFocus
            value={query}
            onChange={(event) => { restore(); setQuery(event.target.value); setActive(0); }}
            onKeyDown={(event) => {
              if (event.key === "ArrowDown") { event.preventDefault(); move(1); }
              else if (event.key === "ArrowUp") { event.preventDefault(); move(-1); }
              else if (event.key === "Enter") { event.preventDefault(); if (rows[active]) pick(rows[active]); }
            }}
          />
          <div className="ed-font__list" role="listbox" id={`${uid}-list`} aria-label="Phông chữ" onMouseDown={keepFocus} onMouseLeave={restore}>
            {usedFound.length ? (
              <div role="group" aria-labelledby={`${uid}-used`}>
                <div id={`${uid}-used`} className="ed-font__head">Đang dùng trong bài</div>
                {usedFound.map((id, index) => row(id, index))}
              </div>
            ) : null}
            {usedFound.length && allFound.length ? <div className="ed-font__head" aria-hidden="true">Tất cả phông chữ</div> : null}
            {allFound.map((id, index) => row(id, usedFound.length + index))}
            {rows.length ? null : <div className="ed-font__head">Không tìm thấy phông chữ</div>}
          </div>
        </div>
      ) : null}
    </span>
  );
}
