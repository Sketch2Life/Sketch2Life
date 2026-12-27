import { Tooltip } from "../Tooltip";
import { ColourPop, barClass, keepFocus, type BarDensity } from "./barParts";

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
      <span className="ed-canvas-bar__lbl">Nền slide</span>
      <ColourPop label="Màu nền slide" current={color} mergeKey="bg" onPick={onPick} />
      {onApplyAll ? (
        <Tooltip label="Đặt màu nền này cho mọi slide tự do (một bước hoàn tác)">
          <button type="button" className="ed-canvas-bar__btn ed-canvas-bar__btn--text" onMouseDown={keepFocus} onClick={onApplyAll}>
            Áp dụng màu này cho mọi slide
          </button>
        </Tooltip>
      ) : null}
      <span className="ed-canvas-bar__hint ed-canvas-bar__push">Bấm vào một phần tử để chỉnh</span>
    </div>
  );
}

