import { Icon } from "../canvasIcons";
import type { AlignMode, ArrangeMove } from "../canvasModel";
import type { ComponentProps } from "react";
import { AlignGroup, Btn, Pop, Sep, barClass, type BarDensity } from "./barParts";
import { TextBar } from "./TextBar";
import { FitRow } from "./FitRow";

export interface MultiSelectionBarProps {
  count: number;
  onAlign: (mode: AlignMode) => void;
  onDistribute: (axis: "x" | "y") => void;
  onArrange: (move: ArrangeMove) => void;
  density?: BarDensity;
  /** Vị trí (beside this bar) already holds the layer order. */
  externalPosition?: boolean;
  /** Set when every selected element is a text: its styles apply to all of them. */
  text?: ComponentProps<typeof TextBar>;
}

/** Two or more selected elements: align to the selection, distribute (three or more), stacking. */
export function MultiSelectionBar({ count, onAlign, onDistribute, onArrange, density = "full", externalPosition = false, text }: MultiSelectionBarProps) {
  const layers = (
    <div className="ed-canvas-bar__group" role="group" aria-label="Lớp">
      <Btn label="Lên trên cùng" shortcut="front" icon="top" onClick={() => onArrange("front")} />
      <Btn label="Lên lớp trên" shortcut="forward" icon="up" onClick={() => onArrange("forward")} />
      <Btn label="Xuống lớp dưới" shortcut="backward" icon="down" onClick={() => onArrange("backward")} />
      <Btn label="Xuống dưới cùng" shortcut="back" icon="bottom" onClick={() => onArrange("back")} />
    </div>
  );
  const align = (divided: boolean) => (
    <>
      <AlignGroup label="Căn theo vùng chọn" onAlign={onAlign} />
      {count >= 3 ? (
        <>
          {divided && <Sep />}
          <div className="ed-canvas-bar__group" role="group" aria-label="Giãn đều">
            <Btn label="Giãn đều ngang" icon="spreadX" onClick={() => onDistribute("x")} />
            <Btn label="Giãn đều dọc" icon="spreadY" onClick={() => onDistribute("y")} />
          </div>
        </>
      ) : null}
    </>
  );
  return (
    <div className={barClass(density)} role="toolbar" aria-label={`Chỉnh ${count} phần tử đang chọn`}>
      <span className="ed-canvas-bar__hint">Đã chọn {count}</span>
      <Sep />
      {text ? (
        // The text controls take the row, so aligning moves behind one button.
        <TextBar {...text} extra={[
          { id: "sep-layout", w: 9, sep: true, node: <Sep /> },
          { id: "layout", w: 36, node: <Pop label="Căn phần tử" chevron={false} trigger={<Icon name="edgeLeft" />}><div className="ed-canvas-pop__stack">{align(false)}</div></Pop> },
        ]} />
      ) : <FitRow items={[{ id: "layout", w: count >= 3 ? 320 : 228, keep: true, node: align(true) }]} />}
      {!externalPosition && <Sep />}
      {externalPosition ? null : density === "min" ? (
        <Pop label="Thứ tự lớp" trigger={<><Icon name="up" /><span className="ed-canvas-bar__txt">Lớp</span></>}>{layers}</Pop>
      ) : layers}
    </div>
  );
}

