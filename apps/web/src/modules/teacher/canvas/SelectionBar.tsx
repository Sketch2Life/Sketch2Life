import "./canvas-editor.css";
import { useEffect, useRef, useState } from "react";
import type { CSSProperties, ReactNode } from "react";
import { Icon, type IconName } from "./canvasIcons";
import type { AlignMode, ArrangeMove, reorder } from "./canvasModel";
import { LOCK_HINT, type CanvasAlign, type CanvasElement, type CanvasFont, type CanvasImage } from "./canvasTypes";
import { ImagePicker } from "./ImagePicker";

/*
 * FEAT-120 Task 21: the contextual top bar. The editor keeps ONE bar of fixed height; what is inside swaps with the
 * selection (nothing: slide background; one text / shape / picture / video or material; several). Duplicate, lock
 * and delete live in the floating MiniBar next to the selection, not here.
 */

/**
 * How much room the bar has (Task 21 fix): "full"; "compact" hides text labels and narrows the font list; "tight" also
 * moves text alignment and layer order into the "Vị trí" panel, so every control stays reachable at a 640px editor.
 */
export type BarDensity = "full" | "compact" | "tight";

/** The density for the editor's main column width (0 = not measured yet, e.g. jsdom: full). */
export function barDensity(width: number): BarDensity {
  if (width <= 0 || width >= 780) return "full";
  return width >= 660 ? "compact" : "tight";
}

const barClass = (density: BarDensity) => `cvs-bar cvs-bar--${density}`;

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
  onReplaceImage?: (picked: CanvasImage) => boolean;
  density?: BarDensity;
}

const PRESETS: { name: string; value: string }[] = [
  { name: "đen", value: "#1F2937" },
  { name: "trắng", value: "#FFFFFF" },
  { name: "đỏ", value: "#DC2626" },
  { name: "cam", value: "#EA580C" },
  { name: "vàng", value: "#FACC15" },
  { name: "xanh lá", value: "#16A34A" },
  { name: "xanh dương", value: "#2563EB" },
  { name: "tím", value: "#7C3AED" },
];

const FONTS: { value: CanvasFont; label: string }[] = [
  { value: "SANS", label: "Phổ thông" },
  { value: "ROUNDED", label: "Tròn mềm" },
  { value: "SERIF", label: "Có chân" },
];

const ALIGNS: { value: CanvasAlign; label: string; icon: IconName }[] = [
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

const clamp = (n: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, n));
/** Buttons must not take focus from the text being edited; inputs and the select must. */
const keepFocus = (event: { preventDefault: () => void }) => event.preventDefault();
/** Native colour inputs give lowercase #rrggbb; the model stores #RRGGBB. */
const upper = (value: string) => value.toUpperCase();
const asHex = (value: string, fallback: string) => (/^#[0-9A-Fa-f]{6}$/.test(value) ? upper(value) : fallback);

/** Number field with a local draft: typing is free, the clamped value commits on blur or Enter; empty or invalid reverts. */
function NumField({ label, value, min, max, onCommit }: { label: string; value: number; min: number; max: number; onCommit: (n: number) => void }) {
  const [draft, setDraft] = useState(String(value));
  useEffect(() => { setDraft(String(value)); }, [value]);
  const commit = () => {
    const n = draft.trim() === "" ? Number.NaN : Number(draft);
    if (!Number.isFinite(n)) { setDraft(String(value)); return; }
    const next = clamp(Math.round(n), min, max);
    setDraft(String(next));
    if (next !== value) onCommit(next);
  };
  return (
    <input
      type="number"
      className="cvs-bar__num"
      aria-label={label}
      title={label}
      min={min}
      max={max}
      value={draft}
      onChange={(event) => setDraft(event.target.value)}
      onBlur={commit}
      onKeyDown={(event) => { if (event.key === "Enter") { event.preventDefault(); commit(); } }}
    />
  );
}

function Swatches({ kind, current, allowNone, noneLabel, onPick, mergeKey }: {
  kind: string; current: string; allowNone?: boolean; noneLabel?: string; onPick: (value: string, mergeKey?: string) => void; mergeKey?: string;
}) {
  return (
    <div className="cvs-swatches" role="group" aria-label={kind}>
      {allowNone ? (
        <button type="button" className={`cvs-swatch cvs-swatch--none${current === "none" ? " is-on" : ""}`} aria-label={noneLabel} title={noneLabel} aria-pressed={current === "none"} onMouseDown={keepFocus} onClick={() => onPick("none")} />
      ) : null}
      {PRESETS.map((p) => (
        <button
          key={p.value}
          type="button"
          className={`cvs-swatch${current.toUpperCase() === p.value ? " is-on" : ""}`}
          style={{ background: p.value }}
          aria-label={`${kind} ${p.name}`}
          title={`${kind} ${p.name}`}
          aria-pressed={current.toUpperCase() === p.value}
          onMouseDown={keepFocus}
          onClick={() => onPick(p.value)}
        />
      ))}
      <label className="cvs-swatches__custom">
        <input
          type="color"
          className="cvs-bar__color"
          aria-label={`Chọn ${kind.toLowerCase()} khác`}
          value={current === "none" ? "#000000" : asHex(current, "#000000").toLowerCase()}
          onChange={(event) => onPick(upper(event.target.value), mergeKey)}
        />
        <span aria-hidden="true">Màu khác</span>
      </label>
    </div>
  );
}

function Btn({ label, on, icon, onClick, children }: { label: string; on?: boolean; icon?: IconName; onClick: () => void; children?: ReactNode }) {
  return (
    <button type="button" className={`cvs-bar__btn${on ? " is-on" : ""}`} aria-label={label} title={label} aria-pressed={on === undefined ? undefined : on} onMouseDown={keepFocus} onClick={onClick}>
      {icon ? <Icon name={icon} /> : children}
    </button>
  );
}

const Sep = () => <span className="cvs-bar__sep" aria-hidden="true" />;

/** A bar button with a small panel under it. Escape or a pointerdown outside closes it; focus goes back to the button. */
function Pop({ label, trigger, wide, children }: { label: string; trigger: ReactNode; wide?: boolean; children: ReactNode | ((close: () => void) => ReactNode) }) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLSpanElement>(null);
  const btnRef = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!open) return undefined;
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
  }, [open]);
  const close = () => { setOpen(false); btnRef.current?.focus({ preventScroll: true }); };
  return (
    <span ref={rootRef} className="cvs-pop">
      <button
        ref={btnRef}
        type="button"
        className={`cvs-bar__btn cvs-bar__btn--pop${open ? " is-on" : ""}`}
        aria-label={label}
        title={label}
        aria-haspopup="true"
        aria-expanded={open}
        onMouseDown={keepFocus}
        onClick={() => setOpen((v) => !v)}
      >
        {trigger}
        <Icon name="chevron" size={14} />
      </button>
      {open ? (
        <div className={`cvs-pop__panel${wide ? " cvs-pop__panel--wide" : ""}`}>
          {typeof children === "function" ? children(close) : children}
        </div>
      ) : null}
    </span>
  );
}

const Chip = ({ color }: { color: string }) => (
  <span className={`cvs-chip${color === "none" ? " cvs-chip--none" : ""}`} style={color === "none" ? undefined : { background: color }} aria-hidden="true" />
);

function ColourPop({ label, current, allowNone, noneLabel, mergeKey, onPick }: {
  label: string; current: string; allowNone?: boolean; noneLabel?: string; mergeKey?: string; onPick: (value: string, mergeKey?: string) => void;
}) {
  return (
    <Pop label={label} trigger={<Chip color={current} />}>
      <Swatches kind={label} current={current} allowNone={allowNone} noneLabel={noneLabel} mergeKey={mergeKey} onPick={onPick} />
    </Pop>
  );
}

function AlignGroup({ label, onAlign }: { label: string; onAlign: (mode: AlignMode) => void }) {
  return (
    <div className="cvs-bar__group" role="group" aria-label={label}>
      {LAYOUT.map((a) => <Btn key={a.mode} label={a.label} icon={a.icon} onClick={() => onAlign(a.mode)} />)}
    </div>
  );
}

/** "Vị trí": align to the page; in a tight bar it also holds what no longer fits (text alignment, layer order). */
function PositionPop({ onAlign, children }: { onAlign?: (mode: AlignMode) => void; children?: ReactNode }) {
  return (
    <Pop label="Vị trí trên trang" trigger={<><Icon name="position" /><span className="cvs-bar__txt">Vị trí</span></>}>
      <div className="cvs-pop__stack">
        {children}
        {onAlign ? <AlignGroup label="Căn theo trang" onAlign={onAlign} /> : null}
      </div>
    </Pop>
  );
}

function Arrange({ onReorder }: { onReorder: SelectionBarProps["onReorder"] }) {
  return (
    <div className="cvs-bar__group" role="group" aria-label="Lớp">
      <Btn label="Lên lớp trên" icon="up" onClick={() => onReorder("FORWARD")} />
      <Btn label="Xuống lớp dưới" icon="down" onClick={() => onReorder("BACKWARD")} />
    </div>
  );
}

/** One selected element. Every edit goes through onPatch, so the model keeps values in range. */
export function SelectionBar({ element, onPatch, onReorder, onAlign, locked = false, occurrenceId = "", onReplaceImage, density = "full" }: SelectionBarProps) {
  const patch = (p: Partial<CanvasElement>, mergeKey?: string) => (mergeKey ? onPatch(p, mergeKey) : onPatch(p));
  const tight = density === "tight";
  const pageAlign = onAlign && !locked ? onAlign : undefined;
  const textAlign = element.type === "TEXT" ? (
    <div className="cvs-bar__group" role="group" aria-label="Căn lề">
      {ALIGNS.map((a) => (
        <Btn key={a.value} label={a.label} icon={a.icon} on={element.align === a.value} onClick={() => patch({ align: a.value })} />
      ))}
    </div>
  ) : null;
  const tail = tight ? (
    <>
      <Sep />
      <PositionPop onAlign={pageAlign}>{textAlign}<Arrange onReorder={onReorder} /></PositionPop>
    </>
  ) : (
    <>
      <Sep />
      <Arrange onReorder={onReorder} />
      {pageAlign ? <PositionPop onAlign={pageAlign} /> : null}
    </>
  );
  return (
    <div className={barClass(density)} role="toolbar" aria-label="Chỉnh phần tử đang chọn">
      {element.type === "TEXT" ? (
        <>
          <select className="cvs-bar__select" aria-label="Chọn phông chữ" title="Phông chữ" value={element.font} onChange={(event) => patch({ font: event.target.value as CanvasFont })}>
            {FONTS.map((f) => <option key={f.value} value={f.value}>{f.label}</option>)}
          </select>
          <div className="cvs-bar__group cvs-bar__size" role="group" aria-label="Chỉnh cỡ chữ">
            <Btn label="Giảm cỡ chữ" icon="minus" onClick={() => patch({ font_size: clamp(element.font_size - 2, 8, 200) })} />
            <NumField label="Cỡ chữ" value={element.font_size} min={8} max={200} onCommit={(font_size) => patch({ font_size })} />
            <Btn label="Tăng cỡ chữ" icon="plus" onClick={() => patch({ font_size: clamp(element.font_size + 2, 8, 200) })} />
          </div>
          <ColourPop label="Màu chữ" current={element.color} mergeKey={`style:${element.id}`} onPick={(color, key) => patch({ color }, key)} />
          <Sep />
          <div className="cvs-bar__group" role="group" aria-label="Kiểu chữ">
            <Btn label="Đậm" on={element.bold} onClick={() => patch({ bold: !element.bold })}><b>B</b></Btn>
            <Btn label="Nghiêng" on={element.italic} onClick={() => patch({ italic: !element.italic })}><i>I</i></Btn>
          </div>
          {tight ? null : textAlign}
          {tail}
        </>
      ) : null}
      {element.type === "SHAPE" ? (
        <>
          <ColourPop label="Màu nền" current={element.fill} allowNone noneLabel="Không có màu nền" mergeKey={`style:${element.id}`} onPick={(fill, key) => patch({ fill }, key)} />
          <ColourPop label="Màu viền" current={element.stroke} allowNone noneLabel="Không có viền" mergeKey={`style:${element.id}`} onPick={(stroke, key) => patch({ stroke }, key)} />
          <span className="cvs-bar__field">
            <span className="cvs-bar__lbl" aria-hidden="true">Viền</span>
            <NumField label="Độ dày viền" value={element.stroke_width} min={0} max={24} onCommit={(stroke_width) => patch({ stroke_width })} />
          </span>
          {element.shape === "RECT" ? (
            <span className="cvs-bar__field">
              <span className="cvs-bar__lbl" aria-hidden="true">Bo góc</span>
              <NumField label="Bo góc" value={element.radius} min={0} max={200} onCommit={(radius) => patch({ radius })} />
            </span>
          ) : null}
          {tail}
        </>
      ) : null}
      {element.type === "IMAGE" ? (
        <>
          {onReplaceImage ? (
            <Pop label="Thay ảnh" wide trigger={<><Icon name="replace" /><span className="cvs-bar__txt">Thay ảnh</span></>}>
              {(close) => <ImagePicker occurrenceId={occurrenceId} onPick={(picked) => { const ok = picked.type === "IMAGE" && onReplaceImage(picked); if (ok) close(); return ok; }} />}
            </Pop>
          ) : null}
          {tail}
        </>
      ) : null}
      {/* Known v1 deviation: widgets and video are HTML over the canvas, so stacking order cannot put anything above them. */}
      {element.type === "VIDEO" || element.type === "WIDGET" ? (
        <>
          <span className="cvs-bar__hint">Học liệu và video luôn nằm trên cùng.</span>
          {pageAlign ? <><Sep /><PositionPop onAlign={pageAlign} /></> : null}
        </>
      ) : null}
    </div>
  );
}

export interface MultiSelectionBarProps {
  count: number;
  onAlign: (mode: AlignMode) => void;
  onDistribute: (axis: "x" | "y") => void;
  onArrange: (move: ArrangeMove) => void;
  density?: BarDensity;
}

/** Two or more selected elements: align to the selection, distribute (three or more), stacking. */
export function MultiSelectionBar({ count, onAlign, onDistribute, onArrange, density = "full" }: MultiSelectionBarProps) {
  const layers = (
    <div className="cvs-bar__group" role="group" aria-label="Lớp">
      <Btn label="Lên trên cùng" icon="top" onClick={() => onArrange("front")} />
      <Btn label="Lên lớp trên" icon="up" onClick={() => onArrange("forward")} />
      <Btn label="Xuống lớp dưới" icon="down" onClick={() => onArrange("backward")} />
      <Btn label="Xuống dưới cùng" icon="bottom" onClick={() => onArrange("back")} />
    </div>
  );
  return (
    <div className={barClass(density)} role="toolbar" aria-label={`Chỉnh ${count} phần tử đang chọn`}>
      <span className="cvs-bar__hint">Đã chọn {count}</span>
      <Sep />
      <AlignGroup label="Căn theo vùng chọn" onAlign={onAlign} />
      {count >= 3 ? (
        <>
          <Sep />
          <div className="cvs-bar__group" role="group" aria-label="Giãn đều">
            <Btn label="Giãn đều ngang" icon="spreadX" onClick={() => onDistribute("x")} />
            <Btn label="Giãn đều dọc" icon="spreadY" onClick={() => onDistribute("y")} />
          </div>
        </>
      ) : null}
      <Sep />
      {density === "tight" ? (
        <Pop label="Thứ tự lớp" trigger={<><Icon name="up" /><span className="cvs-bar__txt">Lớp</span></>}>{layers}</Pop>
      ) : layers}
    </div>
  );
}

export interface BackgroundBarProps {
  color: string;
  /** "Áp dụng màu này cho mọi slide": one explicit action, never a mode (Task 21 fix). */
  onApplyAll?: () => void;
  /** A continuous custom-colour drag passes the merge key "bg". */
  onPick: (color: string, mergeKey?: string) => void;
  density?: BarDensity;
}

/** Nothing selected: this slide's background colour, and a button that copies it to every free slide. */
export function BackgroundBar({ color, onApplyAll, onPick, density = "full" }: BackgroundBarProps) {
  return (
    <div className={barClass(density)} role="toolbar" aria-label="Chỉnh nền slide">
      <span className="cvs-bar__lbl">Nền slide</span>
      <ColourPop label="Màu nền slide" current={color} mergeKey="bg" onPick={onPick} />
      {onApplyAll ? (
        <button type="button" className="cvs-bar__btn cvs-bar__btn--text" title="Đặt màu nền này cho mọi slide tự do (một bước hoàn tác)" onMouseDown={keepFocus} onClick={onApplyAll}>
          Áp dụng màu này cho mọi slide
        </button>
      ) : null}
      <span className="cvs-bar__hint cvs-bar__push">Bấm vào một phần tử để chỉnh</span>
    </div>
  );
}

export interface MiniBarProps {
  /** Every selected element is locked. */
  locked: boolean;
  onDuplicate: () => void;
  onToggleLock: () => void;
  onDelete: () => void;
  style?: CSSProperties;
}

/** The small floating bar next to the selection: duplicate, lock, delete. */
export function MiniBar({ locked, onDuplicate, onToggleLock, onDelete, style }: MiniBarProps) {
  return (
    <div className="cvs-mini" role="toolbar" aria-label="Thao tác nhanh" style={style}>
      <Btn label="Nhân đôi" icon="copy" onClick={onDuplicate} />
      <button type="button" className={`cvs-bar__btn${locked ? " is-on" : ""}`} aria-label={locked ? "Mở khóa" : "Khóa"} title={LOCK_HINT} aria-pressed={locked} onMouseDown={keepFocus} onClick={onToggleLock}>
        <Icon name={locked ? "lock" : "unlock"} />
      </button>
      <Btn label="Xóa" icon="trash" onClick={onDelete} />
    </div>
  );
}
