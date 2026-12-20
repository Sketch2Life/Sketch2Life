import "./canvas-editor.css";
import type { ReactNode } from "react";
import { reorder } from "./canvasModel";
import type { CanvasAlign, CanvasElement, CanvasFont } from "./canvasTypes";

export interface SelectionBarProps {
  element: CanvasElement;
  onPatch: (patch: Partial<CanvasElement>) => void;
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

const clamp = (n: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, n));
/** Native colour inputs give lowercase #rrggbb; the model stores #RRGGBB. */
const upper = (value: string) => value.toUpperCase();
const asHex = (value: string, fallback: string) => (/^#[0-9A-Fa-f]{6}$/.test(value) ? upper(value) : fallback);

function Swatches({ kind, current, allowNone, noneLabel, onPick }: {
  kind: string; current: string; allowNone?: boolean; noneLabel?: string; onPick: (value: string) => void;
}) {
  return (
    <div className="cvs-bar__group" role="group" aria-label={kind}>
      {allowNone ? (
        <button type="button" className={`cvs-swatch cvs-swatch--none${current === "none" ? " is-on" : ""}`} aria-label={noneLabel} aria-pressed={current === "none"} onClick={() => onPick("none")} />
      ) : null}
      {PRESETS.map((p) => (
        <button
          key={p.value}
          type="button"
          className={`cvs-swatch${current.toUpperCase() === p.value ? " is-on" : ""}`}
          style={{ background: p.value }}
          aria-label={`${kind} ${p.name}`}
          aria-pressed={current.toUpperCase() === p.value}
          onClick={() => onPick(p.value)}
        />
      ))}
      <input
        type="color"
        className="cvs-bar__color"
        aria-label={`Chọn ${kind.toLowerCase()} khác`}
        value={current === "none" ? "#000000" : asHex(current, "#000000").toLowerCase()}
        onChange={(event) => onPick(upper(event.target.value))}
      />
    </div>
  );
}

function Btn({ label, on, onClick, children }: { label: string; on?: boolean; onClick: () => void; children: ReactNode }) {
  return (
    <button type="button" className={`cvs-bar__btn${on ? " is-on" : ""}`} aria-label={label} title={label} aria-pressed={on === undefined ? undefined : on} onClick={onClick}>
      {children}
    </button>
  );
}

/** Floating toolbar for the selected canvas element. Every edit goes through onPatch, so the model keeps values in range. */
export function SelectionBar({ element, onPatch, onReorder, onDuplicate, onDelete }: SelectionBarProps) {
  const patch = (p: Partial<CanvasElement>) => onPatch(p);
  return (
    <div className="cvs-bar" role="toolbar" aria-label="Chỉnh phần tử đang chọn" onMouseDown={(event) => event.preventDefault()}>
      {element.type === "TEXT" ? (
        <>
          <div className="cvs-bar__group" role="group" aria-label="Chỉnh cỡ chữ">
            <Btn label="Giảm cỡ chữ" onClick={() => patch({ font_size: clamp(element.font_size - 2, 8, 200) })}>−</Btn>
            <input
              type="number"
              className="cvs-bar__num"
              aria-label="Cỡ chữ"
              min={8}
              max={200}
              value={element.font_size}
              onChange={(event) => {
                const n = event.target.valueAsNumber;
                if (Number.isFinite(n)) patch({ font_size: clamp(Math.round(n), 8, 200) });
              }}
            />
            <Btn label="Tăng cỡ chữ" onClick={() => patch({ font_size: clamp(element.font_size + 2, 8, 200) })}>+</Btn>
          </div>
          <Swatches kind="Màu chữ" current={element.color} onPick={(color) => patch({ color })} />
          <div className="cvs-bar__group">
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
          <Swatches kind="Màu nền" current={element.fill} allowNone noneLabel="Không có màu nền" onPick={(fill) => patch({ fill })} />
          <Swatches kind="Màu viền" current={element.stroke} allowNone noneLabel="Không có viền" onPick={(stroke) => patch({ stroke })} />
          <label className="cvs-bar__group">
            <span>Viền</span>
            <input
              type="number"
              className="cvs-bar__num"
              aria-label="Độ dày viền"
              min={0}
              max={24}
              value={element.stroke_width}
              onChange={(event) => {
                const n = event.target.valueAsNumber;
                if (Number.isFinite(n)) patch({ stroke_width: clamp(n, 0, 24) });
              }}
            />
          </label>
        </>
      ) : null}
      <div className="cvs-bar__group">
        <Btn label="Lên lớp trên" onClick={() => onReorder("FORWARD")}>↑</Btn>
        <Btn label="Xuống lớp dưới" onClick={() => onReorder("BACKWARD")}>↓</Btn>
        <Btn label="Nhân bản" onClick={onDuplicate}>⧉</Btn>
        <Btn label="Xóa" onClick={onDelete}>🗑</Btn>
      </div>
    </div>
  );
}
