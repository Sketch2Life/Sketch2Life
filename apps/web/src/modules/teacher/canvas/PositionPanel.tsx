import { useId, useState } from "react";
import { lockedIds } from "./canvasEditorMemory";
import type { AlignMode, ArrangeMove } from "./canvasModel";
import type { CanvasElement } from "./canvasTypes";

const shapeNames = { RECT: "Hình chữ nhật", ELLIPSE: "Hình elip", TRIANGLE: "Tam giác", STAR: "Ngôi sao", LINE: "Đường thẳng", ARROW: "Mũi tên" };
const moves: { label: string; move: ArrangeMove }[] = [
  { label: "Lên trên cùng", move: "front" }, { label: "Lên lớp trên", move: "forward" },
  { label: "Xuống lớp dưới", move: "backward" }, { label: "Xuống dưới cùng", move: "back" },
];
const alignments: { label: string; mode: AlignMode }[] = [
  { label: "Căn mép trái", mode: "left" }, { label: "Căn giữa ngang", mode: "centerX" }, { label: "Căn mép phải", mode: "right" },
  { label: "Căn mép trên", mode: "top" }, { label: "Căn giữa dọc", mode: "centerY" }, { label: "Căn mép dưới", mode: "bottom" },
];

export interface PositionPanelProps {
  elements: CanvasElement[];
  selectedIds: readonly string[];
  slideId: string;
  onArrange(move: ArrangeMove): void;
  onAlign(mode: AlignMode, target: "page" | "selection"): void;
  onSelect(id: string): void;
  onToggleLock(id: string): void;
  onReorder(id: string, to: number): void;
}

export function PositionPanel({ elements, selectedIds, slideId, onArrange, onAlign, onSelect, onToggleLock, onReorder }: PositionPanelProps) {
  const [layers, setLayers] = useState(false);
  const id = useId();
  const locked = lockedIds(slideId);
  return <div className="ed-position">
    <div role="tablist" aria-label="Vị trí" onKeyDown={(event) => {
      if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
      event.preventDefault();
      const next = event.key === "Home" ? false : event.key === "End" ? true : !layers;
      setLayers(next);
      event.currentTarget.querySelectorAll("button")[next ? 1 : 0]?.focus();
    }}>
      <button type="button" role="tab" aria-selected={!layers} tabIndex={layers ? -1 : 0} id={`${id}-arrange`} onClick={() => setLayers(false)}>Sắp xếp</button>
      <button type="button" role="tab" aria-selected={layers} tabIndex={layers ? 0 : -1} id={`${id}-layers`} onClick={() => setLayers(true)}>Lớp</button>
    </div>
    <div role="tabpanel" aria-labelledby={`${id}-${layers ? "layers" : "arrange"}`}>
      {layers ? <ol className="ed-layer-list">
        {[...elements].reverse().map((element, index) => {
          const name = element.type === "SHAPE" ? shapeNames[element.shape] : element.type === "TEXT" ? element.text.trim() || "Hộp chữ"
            : element.type === "IMAGE" ? element.alt_text || "Ảnh" : element.type === "VIDEO" ? "Video" : "Học liệu";
          const actual = elements.length - 1 - index;
          const isLocked = locked.has(element.id);
          return <li key={element.id}>
            <button type="button" aria-pressed={selectedIds.includes(element.id)} onClick={() => onSelect(element.id)}>{name}</button>
            <button type="button" aria-label={`${isLocked ? "Mở khóa" : "Khóa"} ${name}`} onClick={() => onToggleLock(element.id)}>{isLocked ? "Mở" : "Khóa"}</button>
            <button type="button" aria-label={`Lên lớp ${name}`} disabled={index === 0} onClick={() => onReorder(element.id, actual + 1)}>↑</button>
            <button type="button" aria-label={`Xuống lớp ${name}`} disabled={actual === 0} onClick={() => onReorder(element.id, actual - 1)}>↓</button>
          </li>;
        })}
      </ol> : <>
        <div role="group" aria-label="Thứ tự lớp">
          {moves.map(({ move, label }) => <button type="button" disabled={!selectedIds.length} key={move} onClick={() => onArrange(move)}>{label}</button>)}
        </div>
        <div role="group" aria-label="Căn theo trang">
          {alignments.map(({ mode, label }) => <button type="button" disabled={!selectedIds.length} key={mode} onClick={() => onAlign(mode, "page")}>{label}</button>)}
        </div>
      </>}
    </div>
  </div>;
}
