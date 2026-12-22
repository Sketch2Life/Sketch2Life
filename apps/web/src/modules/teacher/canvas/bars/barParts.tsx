import "../editor-chrome.css";
import { createContext, useContext, useEffect, useId, useRef, useState } from "react";
import type { ReactNode } from "react";
import { Icon, type IconName } from "../canvasIcons";
import type { AlignMode, reorder } from "../canvasModel";
import { Tooltip } from "../Tooltip";
import { topLayer, useKeepInside } from "../useKeepInside";
import { shortcutKeys } from "../shortcutMap";
import type { CanvasAlign, CanvasElement, CanvasImage } from "../canvasTypes";

/*
 * FEAT-120 Task 21: the contextual top bar. The editor keeps ONE bar of fixed height; what is inside swaps with the
 * selection (nothing: slide background; one text / shape / picture / video or material; several). Duplicate, lock
 * and delete live in the floating MiniBar next to the selection, not here.
 */

export { barDensity, type BarDensity } from "../useBarDensity";
import type { BarDensity } from "../useBarDensity";

export const barClass = (density: BarDensity) => `ed-canvas-bar ed-canvas-bar--${density}`;

export interface SelectionBarProps {
  element: CanvasElement;
  /**
   * Called once per discrete edit. `mergeKey` is set only for edits that fire continuously (the custom colour
   * picker while dragging): the caller should coalesce undo steps sharing a key, e.g. `style:<id>`.
   * Number fields commit once, on blur or Enter, so they pass no key.
   */
  onPatch: (patch: Partial<CanvasElement>, mergeKey?: string) => void;
  onReorder: (to: Parameters<typeof reorder>[2]) => void;
  /** Lines the element up with the page (Task 20). */
  onAlign?: (mode: AlignMode) => void;
  /** Editor-only lock: a locked element is not moved by align. */
  locked?: boolean;
  /** Picture replacement: the editor keeps the id and the box (Task 21). */
  occurrenceId?: string;
  /** Puts a movable ring on the picture, to point at a part of it. */
  onCircle?: () => void;
  onReplaceImage?: (picked: CanvasImage) => boolean;
  density?: BarDensity;
  externalPosition?: boolean;
}

/** 24 ready colours: greys, strong and soft. */
const PRESETS: { name: string; value: string }[] = [
  ["đen", "#1F2937"], ["trắng", "#FFFFFF"], ["đỏ", "#DC2626"], ["cam", "#EA580C"], ["vàng", "#FACC15"], ["xanh lá", "#16A34A"], ["xanh dương", "#2563EB"], ["tím", "#7C3AED"],
  ["xám đậm", "#4B5563"], ["xám", "#9CA3AF"], ["xám nhạt", "#E5E7EB"], ["nâu", "#92400E"], ["hồng đậm", "#DB2777"], ["xanh ngọc", "#0D9488"], ["xanh trời", "#0EA5E9"], ["xanh than", "#1E3A8A"],
  ["đỏ nhạt", "#FCA5A5"], ["cam nhạt", "#FDBA74"], ["vàng nhạt", "#FEF08A"], ["xanh lá nhạt", "#BBF7D0"], ["xanh ngọc nhạt", "#99F6E4"], ["xanh dương nhạt", "#BFDBFE"], ["tím nhạt", "#DDD6FE"], ["hồng nhạt", "#FBCFE8"],
].map(([name, value]) => ({ name, value }));

/** The colours already on the lesson's slides, listed first in every colour panel. */
export const LessonColours = createContext<readonly string[]>([]);

export const ALIGNS: { value: CanvasAlign; label: string; icon: IconName }[] = [
  { value: "left", label: "Căn trái", icon: "alignLeft" },
  { value: "center", label: "Căn giữa", icon: "alignCenter" },
  { value: "right", label: "Căn phải", icon: "alignRight" },
];

const LAYOUT: { mode: AlignMode; label: string; icon: IconName }[] = [
  { mode: "left", label: "Căn mép trái", icon: "edgeLeft" },
  { mode: "centerX", label: "Căn giữa ngang", icon: "centerX" },
  { mode: "right", label: "Căn mép phải", icon: "edgeRight" },
  { mode: "top", label: "Căn mép trên", icon: "edgeTop" },
  { mode: "centerY", label: "Căn giữa dọc", icon: "centerY" },
  { mode: "bottom", label: "Căn mép dưới", icon: "edgeBottom" },
];

export const clamp = (n: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, n));
/** Buttons must not take focus from the text being edited; inputs must. */
export const keepFocus = (event: { preventDefault: () => void }) => event.preventDefault();
/** Native colour inputs give lowercase #rrggbb; the model stores #RRGGBB. */
const upper = (value: string) => value.toUpperCase();
const asHex = (value: string, fallback: string) => (/^#[0-9A-Fa-f]{6}$/.test(value) ? upper(value) : fallback);

/** Number field with a local draft: typing is free, the clamped value commits on blur or Enter; empty or invalid reverts. */
export function NumField({ label, value, min, max, onCommit }: { label: string; /** null: the selection has different values. */ value: number | null; min: number; max: number; onCommit: (n: number) => void }) {
  const shown = value === null ? "" : String(value);
  const [draft, setDraft] = useState(shown);
  useEffect(() => { setDraft(shown); }, [shown]);
  const commit = () => {
    const n = draft.trim() === "" ? Number.NaN : Number(draft);
    if (!Number.isFinite(n)) { setDraft(shown); return; }
    const next = clamp(Math.round(n), min, max);
    setDraft(String(next));
    if (next !== value) onCommit(next);
  };
  return (
    <Tooltip label={label}>
      <input
        type="number"
        className="ed-canvas-bar__num"
        aria-label={label}
        min={min}
        max={max}
        value={draft}
        placeholder={value === null ? "–" : undefined}
        onChange={(event) => setDraft(event.target.value)}
        onBlur={commit}
        onKeyDown={(event) => { if (event.key === "Enter") { event.preventDefault(); commit(); } }}
      />
    </Tooltip>
  );
}

/** "#RRGGBB" typed by hand: applied on Enter or leaving the field; a bad code is marked and not applied. */
function HexField({ kind, onPick }: { kind: string; onPick: (value: string) => void }) {
  const [draft, setDraft] = useState("");
  const [bad, setBad] = useState(false);
  const commit = () => {
    const code = draft.trim().replace(/^#?/, "#");
    if (code === "#") return;
    const valid = /^#[0-9A-Fa-f]{6}$/.test(code);
    setBad(!valid);
    if (valid) onPick(upper(code));
  };
  return (
    <>
      <input type="text" className="ed-canvas-hex" aria-label={`Mã ${kind.toLowerCase()}`} aria-invalid={bad} placeholder="#RRGGBB" maxLength={7} value={draft}
        // Marked as soon as no further typing could make it a code.
        onChange={(event) => { setDraft(event.target.value); setBad(!/^#?[0-9A-Fa-f]{0,6}$/.test(event.target.value.trim())); }} onBlur={commit}
        onKeyDown={(event) => { if (event.key === "Enter") { event.preventDefault(); commit(); } }} />
      {bad && <p className="ed-canvas-hex__error" role="alert">Mã màu có dạng #RRGGBB</p>}
    </>
  );
}

export function ColourPanel({ kind, current, allowNone, noneLabel, onPick, mergeKey }: {
  kind: string; current: string; allowNone?: boolean; noneLabel?: string; onPick: (value: string, mergeKey?: string) => void; mergeKey?: string;
}) {
  const lesson = useContext(LessonColours);
  const swatch = (name: string, value: string) => (
    <button key={value} type="button" className={`ed-canvas-swatch${current.toUpperCase() === value ? " is-on" : ""}`} style={{ background: value }}
      title={name} aria-label={name} aria-pressed={current.toUpperCase() === value} onMouseDown={keepFocus} onClick={() => onPick(value)} />
  );
  return (
    <div className="ed-canvas-colours">
      {lesson.length ? (
        <div role="group" aria-label="Màu trong bài">
          <p className="ed-canvas-colours__head">Màu trong bài</p>
          <div className="ed-canvas-swatches">{lesson.map((value) => swatch(`${kind} trong bài ${value}`, value))}</div>
        </div>
      ) : null}
      <div className="ed-canvas-swatches" role="group" aria-label={kind}>
        {PRESETS.map((p) => swatch(`${kind} ${p.name}`, p.value))}
      </div>
      {allowNone ? (
        <button type="button" className={`ed-canvas-swatch ed-canvas-swatch--none${current === "none" ? " is-on" : ""}`} title={noneLabel} aria-label={noneLabel} aria-pressed={current === "none"} onMouseDown={keepFocus} onClick={() => onPick("none")} />
      ) : null}
      <div className="ed-canvas-colours__own">
        <label className="ed-canvas-swatches__custom">
          <input
            type="color"
            className="ed-canvas-bar__color"
            aria-label={`Chọn ${kind.toLowerCase()} khác`}
            value={current === "none" ? "#000000" : asHex(current, "#000000").toLowerCase()}
            onChange={(event) => onPick(upper(event.target.value), mergeKey)}
          />
          <span aria-hidden="true">Màu khác</span>
        </label>
        <HexField kind={kind} onPick={onPick} />
      </div>
    </div>
  );
}

/** How wide the controls of the bar may be, in px (not measured: no limit). */
export const BarRoom = createContext(Number.POSITIVE_INFINITY);
export const useBarRoom = () => useContext(BarRoom);
/** Inside "⋯": every button shows its name, and a button with a panel opens it in place. */
export const InMenu = createContext(false);

/**
 * `text` is the word shown on the button. It is hidden in a narrow bar only when there is an icon to stand for it
 * (`ed-canvas-bar__txt` after an svg); a button without an icon always shows its word.
 */
export function Btn({ label, on, icon, text, onClick, children, shortcut, unavailable }: { label: string; on?: boolean; /** Why it cannot be used now (shown instead of the label); the button stays reachable. */ unavailable?: string; icon?: IconName; text?: string; onClick: () => void; children?: ReactNode; /** A `shortcutMap` id: the tooltip shows its keys. */ shortcut?: string }) {
  const inMenu = useContext(InMenu);
  return (
    <Tooltip label={unavailable ?? label} shortcut={shortcut ? shortcutKeys(shortcut) : undefined}>
      <button type="button" className={`ed-canvas-bar__btn${on ? " is-on" : ""}`} aria-label={label} aria-pressed={on} aria-disabled={unavailable ? true : undefined}
        onMouseDown={keepFocus} onClick={unavailable ? undefined : onClick}>
        {icon ? <Icon name={icon} /> : children}
        {inMenu ? <span className="ed-canvas-bar__name">{label}</span> : text ? <span className={icon ? "ed-canvas-bar__txt" : undefined}>{text}</span> : null}
      </button>
    </Tooltip>
  );
}

export const Sep = () => <span className="ed-canvas-bar__sep" aria-hidden="true" />;

/** A bar button with a small panel under it. Escape or a pointerdown outside closes it; focus goes back to the button. */
/** Which section of the "⋯" menu is open; null where there is no such menu. */
export const OneSection = createContext<{ openId: string | null; setOpenId(id: string | null): void } | null>(null);

export function Pop({ label, trigger, wide, chevron = true, children }: { label: string; trigger: ReactNode; wide?: boolean; chevron?: boolean; children: ReactNode | ((close: () => void) => ReactNode) }) {
  const inMenu = useContext(InMenu);
  const section = useContext(OneSection);
  const id = useId();
  const [own, setOwn] = useState(false);
  // A section of "⋯" shares one "which is open" with its neighbours.
  const shared = inMenu ? section : null;
  const open = shared ? shared.openId === id : own;
  const setOpen = (next: boolean) => (shared ? shared.setOpenId(next ? id : null) : setOwn(next));
  const rootRef = useRef<HTMLSpanElement>(null);
  const btnRef = useRef<HTMLButtonElement>(null);
  const panelRef = useRef<HTMLDivElement>(null);
  useKeepInside(panelRef, open && !inMenu, btnRef);
  useEffect(() => {
    // Inside "⋯" the panel is part of that menu, which does the closing.
    if (!open || inMenu) return undefined;
    const outside = (event: Event) => { if (!rootRef.current?.contains(event.target as Node)) setOpen(false); };
    // Swatches keep focus where it was (the canvas, or the text being edited), so Escape is caught on the document in
    // the capture phase: it closes this panel only, and never also deselects the element or closes the text overlay.
    const escape = (event: globalThis.KeyboardEvent) => {
      if (event.key !== "Escape") return;
      event.stopPropagation();
      event.preventDefault();
      const active = document.activeElement;
      setOpen(false);
      if (!active || active === document.body || rootRef.current?.contains(active)) btnRef.current?.focus({ preventScroll: true });
    };
    document.addEventListener("pointerdown", outside, true);
    document.addEventListener("keydown", escape, true);
    return () => { document.removeEventListener("pointerdown", outside, true); document.removeEventListener("keydown", escape, true); };
  }, [open, inMenu]);
  const close = () => { setOpen(false); btnRef.current?.focus({ preventScroll: true }); };
  return (
    <span ref={rootRef} className={`ed-canvas-pop${inMenu ? " ed-canvas-pop--inline" : ""}`}>
      <Tooltip label={label} hidden={open}>
        <button
          ref={btnRef}
          type="button"
          className={`ed-canvas-bar__btn${chevron && !inMenu ? " ed-canvas-bar__btn--pop" : ""}${open ? " is-on" : ""}`}
          aria-label={label}
          aria-haspopup="true"
          aria-expanded={open}
          onMouseDown={keepFocus}
          onClick={() => setOpen(!open)}
        >
          {trigger}
          {inMenu ? <span className="ed-canvas-bar__name">{label}</span> : chevron && <Icon name="chevron" size={14} />}
        </button>
      </Tooltip>
      {open ? (
        <div ref={panelRef} popover={inMenu ? undefined : topLayer()} className={`ed-canvas-pop__panel${wide ? " ed-canvas-pop__panel--wide" : ""}`}>
          <InMenu.Provider value={false}>{typeof children === "function" ? children(close) : children}</InMenu.Provider>
        </div>
      ) : null}
    </span>
  );
}

const Chip = ({ color }: { color: string }) => (
  <span className={`ed-canvas-chip${color === "none" ? " ed-canvas-chip--none" : ""}`} style={color === "none" ? undefined : { background: color }} aria-hidden="true" />
);

export function ColourPop({ label, current, allowNone, noneLabel, mergeKey, onPick, trigger }: {
  label: string; current: string; allowNone?: boolean; noneLabel?: string; mergeKey?: string; onPick: (value: string, mergeKey?: string) => void;
  /** Instead of the round colour chip. */
  trigger?: ReactNode;
}) {
  return (
    <Pop label={label} chevron={false} trigger={trigger ?? <Chip color={current} />}>
      <ColourPanel kind={label} current={current} allowNone={allowNone} noneLabel={noneLabel} mergeKey={mergeKey} onPick={onPick} />
    </Pop>
  );
}

export function Slider({ label, value, min, max, step, shown, onChange }: {
  label: string; value: number; min: number; max: number; step: number; shown: string; onChange: (value: number) => void;
}) {
  return (
    <label className="ed-canvas-slider">
      <span>{label}</span><span aria-hidden="true">{shown}</span>
      <input type="range" aria-label={label} min={min} max={max} step={step} value={value} onChange={(event) => onChange(Number(event.target.value))} />
    </label>
  );
}

/** "Độ trong": 100% is solid. A drag of the slider is one undo step. */
export function OpacityPop({ id, opacity, onChange }: { id: string; opacity: number | undefined; onChange: (opacity: number, mergeKey: string) => void }) {
  const percent = Math.round((opacity ?? 1) * 100);
  return (
    <Pop label="Độ trong" chevron={false} trigger={<Icon name="opacity" />}>
      <Slider label="Độ trong" min={0} max={100} step={1} value={percent} shown={`${percent}%`} onChange={(value) => onChange(value / 100, `opacity:${id}`)} />
    </Pop>
  );
}

export function AlignGroup({ label, onAlign }: { label: string; onAlign: (mode: AlignMode) => void }) {
  return (
    <div className="ed-canvas-bar__group" role="group" aria-label={label}>
      {LAYOUT.map((a) => <Btn key={a.mode} label={a.label} icon={a.icon} onClick={() => onAlign(a.mode)} />)}
    </div>
  );
}

/** "Vị trí": align to the page; in a "min" bar it also holds what no longer fits (text alignment, layer order). */
export function PositionPop({ onAlign, children }: { onAlign?: (mode: AlignMode) => void; children?: ReactNode }) {
  return (
    <Pop label="Vị trí trên trang" trigger={<><Icon name="position" /><span className="ed-canvas-bar__txt">Vị trí</span></>}>
      <div className="ed-canvas-pop__stack">
        {children}
        {onAlign ? <AlignGroup label="Căn theo trang" onAlign={onAlign} /> : null}
      </div>
    </Pop>
  );
}

export function Arrange({ onReorder }: { onReorder: SelectionBarProps["onReorder"] }) {
  return (
    <div className="ed-canvas-bar__group" role="group" aria-label="Lớp">
      <Btn label="Lên lớp trên" shortcut="forward" icon="up" onClick={() => onReorder("FORWARD")} />
      <Btn label="Xuống lớp dưới" shortcut="backward" icon="down" onClick={() => onReorder("BACKWARD")} />
    </div>
  );
}

/** One selected element. Every edit goes through onPatch, so the model keeps values in range. */
