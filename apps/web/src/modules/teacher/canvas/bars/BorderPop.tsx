import type { CanvasImage, CanvasShape } from "../canvasTypes";
import { Icon } from "../canvasIcons";
import { ColourPanel, NumField, Pop, type SelectionBarProps } from "./barParts";

/** A border always ends up visible when its colour or width is chosen, and both are written together. */
const FIRST_WIDTH = 4;
const FIRST_COLOUR = "#1F2937";

export function BorderPop({ element, patch }: { element: CanvasImage | CanvasShape; patch: SelectionBarProps["onPatch"] }) {
  const stroke = element.stroke ?? "none";
  const width = element.stroke_width ?? 0;
  return (
    <Pop label="Viền" chevron={false} trigger={<Icon name="border" />}>
      <div className="ed-canvas-pop__stack">
        <label className="ed-canvas-bar__field">
          <span>Độ dày</span>
          <NumField label="Độ dày viền" value={stroke === "none" ? 0 : width} min={0} max={24}
            onCommit={(stroke_width) => patch({ stroke: stroke === "none" ? FIRST_COLOUR : stroke, stroke_width })} />
        </label>
        <ColourPanel kind="Màu viền" current={stroke} allowNone noneLabel="Không có viền" mergeKey={`style:${element.id}`}
          onPick={(picked, merge) => patch({ stroke: picked, stroke_width: picked === "none" ? width : width || FIRST_WIDTH }, merge)} />
      </div>
    </Pop>
  );
}
