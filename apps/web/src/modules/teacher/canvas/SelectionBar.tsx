import "./canvas-editor.css";
import { useEffect, useState } from "react";
import type { ReactNode } from "react";
import { reorder } from "./canvasModel";
import type { CanvasAlign, CanvasElement, CanvasFont } from "./canvasTypes";

export interface SelectionBarProps {
  element: CanvasElement;
  /**
   * Called once per discrete edit. `mergeKey` is set only for edits that fire continuously (the custom colour
   * picker while dragging): the caller (Task 12) should coalesce undo steps sharing a key, e.g. `style:<id>`.
   * Number fields commit once, on blur or Enter, so they pass no key.
   */
  onPatch: (patch: Partial<CanvasElement>, mergeKey?: string) => void;
  onReorder: (to: Parameters<typeof reorder>[2]) => void;
  onDuplicate: () => void;
  onDelete: () => void;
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

const ALIGNS: { value: CanvasAlign; label: string; glyph: string }[] = [
  { value: "left", label: "Căn trái", glyph: "⇤" },
  { value: "center", label: "Căn giữa", glyph: "↔" },
  { value: "right", label: "Căn phải", glyph: "⇥" },
];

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
      min={min}
      max={max}
      value={draft}
      onChange={(event) => setDraft(event.target.value)}
      onBlur={commit}
      onKeyDown={(event) => { if (event.key === "Enter") { event.preventDefault(); commit(); } }}
    />
  );
}

const clamp = (n: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, n));
/** Native colour inputs give lowercase #rrggbb; the model stores #RRGGBB. */
/** Buttons must not take focus from the text being edited; inputs and the select must. */
const keepFocus = (event: { preventDefault: () => void }) => event.preventDefault();
const upper = (value: string) => value.toUpperCase();
const asHex = (value: string, fallback: string) => (/^#[0-9A-Fa-f]{6}$/.test(value) ? upper(value) : fallback);

function Swatches({ kind, current, allowNone, noneLabel, onPick, mergeKey }: {
  kind: string; current: string; allowNone?: boolean; noneLabel?: string; onPick: (value: string, mergeKey?: string) => void; mergeKey?: string;
}) {
  return (
    <div className="cvs-bar__group" role="group" aria-label={kind}>
      {allowNone ? (
        <button type="button" className={`cvs-swatch cvs-swatch--none${current === "none" ? " is-on" : ""}`} aria-label={noneLabel} aria-pressed={current === "none"} onMouseDown={keepFocus} onClick={() => onPick("none")} />
      ) : null}
      {PRESETS.map((p) => (
        <button
          key={p.value}
          type="button"
          className={`cvs-swatch${current.toUpperCase() === p.value ? " is-on" : ""}`}
          style={{ background: p.value }}
          aria-label={`${kind} ${p.name}`}
          aria-pressed={current.toUpperCase() === p.value}
          onMouseDown={keepFocus}
          onClick={() => onPick(p.value)}
        />
      ))}
      <input
        type="color"
        className="cvs-bar__color"
        aria-label={`Chọn ${kind.toLowerCase()} khác`}
        value={current === "none" ? "#000000" : asHex(current, "#000000").toLowerCase()}
        onChange={(event) => onPick(upper(event.target.value), mergeKey)}
      />
    </div>
  );
}

function Btn({ label, on, onClick, children }: { label: string; on?: boolean; onClick: () => void; children: ReactNode }) {
  return (
    <button type="button" className={`cvs-bar__btn${on ? " is-on" : ""}`} aria-label={label} title={label} aria-pressed={on === undefined ? undefined : on} onMouseDown={keepFocus} onClick={onClick}>
      {children}
    </button>
  );
}

/** Floating toolbar for the selected canvas element. Every edit goes through onPatch, so the model keeps values in range. */
export function SelectionBar({ element, onPatch, onReorder, onDuplicate, onDelete }: SelectionBarProps) {
  const patch = (p: Partial<CanvasElement>, mergeKey?: string) => (mergeKey ? onPatch(p, mergeKey) : onPatch(p));
  return (
    <div className="cvs-bar" role="toolbar" aria-label="Chỉnh phần tử đang chọn">
      {element.type === "TEXT" ? (
        <>
          <div className="cvs-bar__group" role="group" aria-label="Chỉnh cỡ chữ">
            <Btn label="Giảm cỡ chữ" onClick={() => patch({ font_size: clamp(element.font_size - 2, 8, 200) })}>−</Btn>
            <NumField label="Cỡ chữ" value={element.font_size} min={8} max={200} onCommit={(font_size) => patch({ font_size })} />
            <Btn label="Tăng cỡ chữ" onClick={() => patch({ font_size: clamp(element.font_size + 2, 8, 200) })}>+</Btn>
          </div>
          <Swatches kind="Màu chữ" current={element.color} mergeKey={`style:${element.id}`} onPick={(color, key) => patch({ color }, key)} />
          <div className="cvs-bar__group" role="group" aria-label="Kiểu chữ">
            <Btn label="Đậm" on={element.bold} onClick={() => patch({ bold: !element.bold })}><b>B</b></Btn>
            <Btn label="Nghiêng" on={element.italic} onClick={() => patch({ italic: !element.italic })}><i>I</i></Btn>
          </div>
          <div className="cvs-bar__group" role="group" aria-label="Căn lề">
            {ALIGNS.map((a) => (
              <Btn key={a.value} label={a.label} on={element.align === a.value} onClick={() => patch({ align: a.value })}>{a.glyph}</Btn>
            ))}
          </div>
          <select className="cvs-bar__select" aria-label="Chọn phông chữ" value={element.font} onChange={(event) => patch({ font: event.target.value as CanvasFont })}>
            {FONTS.map((f) => <option key={f.value} value={f.value}>{f.label}</option>)}
          </select>
        </>
      ) : null}
      {element.type === "SHAPE" ? (
        <>
          <Swatches kind="Màu nền" current={element.fill} allowNone noneLabel="Không có màu nền" mergeKey={`style:${element.id}`} onPick={(fill, key) => patch({ fill }, key)} />
          <Swatches kind="Màu viền" current={element.stroke} allowNone noneLabel="Không có viền" mergeKey={`style:${element.id}`} onPick={(stroke, key) => patch({ stroke }, key)} />
          <label className="cvs-bar__group">
            <span>Viền</span>
            <NumField label="Độ dày viền" value={element.stroke_width} min={0} max={24} onCommit={(stroke_width) => patch({ stroke_width })} />
          </label>
        </>
      ) : null}
      {/* Known v1 deviation: widgets and video are HTML over the canvas, so stacking order cannot put anything above them. */}
      {element.type === "VIDEO" || element.type === "WIDGET" ? <span className="cvs-bar__hint">Học liệu và video luôn nằm trên cùng.</span> : null}
      <div className="cvs-bar__group">
        <Btn label="Lên lớp trên" onClick={() => onReorder("FORWARD")}>↑</Btn>
        <Btn label="Xuống lớp dưới" onClick={() => onReorder("BACKWARD")}>↓</Btn>
        <Btn label="Nhân bản" onClick={onDuplicate}>⧉</Btn>
        <Btn label="Xóa" onClick={onDelete}>🗑</Btn>
      </div>
    </div>
  );
}
