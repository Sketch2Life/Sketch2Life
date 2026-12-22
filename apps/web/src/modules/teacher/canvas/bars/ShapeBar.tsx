import type { CanvasShape } from "../canvasTypes";
import { Icon } from "../canvasIcons";
import { ColourPop, NumField, OpacityPop, Pop, Slider, type SelectionBarProps } from "./barParts";
import { BorderPop } from "./BorderPop";
import { FitRow, type BarItem } from "./FitRow";

export function ShapeBar({ element, patch, extra = [] }: { element: CanvasShape; patch: SelectionBarProps["onPatch"]; extra?: (BarItem | null | false)[] }) {
  const key = `style:${element.id}`;
  const fade = { id: "opacity", w: 36, node: <OpacityPop id={element.id} opacity={element.opacity} onChange={(opacity, mergeKey) => patch({ opacity }, mergeKey)} /> };
  if (element.shape === "LINE" || element.shape === "ARROW") {
    // A line has no inside and no corners: its colour and thickness are all there is.
    const colour = element.stroke !== "none" ? element.stroke : element.fill;
    return <FitRow items={[
      { id: "colour", w: 36, keep: true, node: <ColourPop label="Màu đường" current={colour} mergeKey={key} onPick={(stroke, merge) => patch({ stroke }, merge)} /> },
      { id: "width", w: 44, keep: true, node: <NumField label="Độ dày" value={element.stroke_width || 2} min={1} max={24} onCommit={(stroke_width) => patch({ stroke_width, stroke: colour === "none" ? "#1F2937" : colour })} /> },
      fade, ...extra,
    ]} />;
  }
  return <FitRow items={[
    { id: "fill", w: 36, keep: true, node: <ColourPop label="Màu nền" current={element.fill} allowNone noneLabel="Không có màu nền" mergeKey={key} onPick={(fill, merge) => patch({ fill }, merge)} /> },
    { id: "border", w: 36, node: <BorderPop element={element} patch={patch} /> },
    element.shape === "RECT" && { id: "radius", w: 36, node: (
      <Pop label="Bo góc" chevron={false} trigger={<Icon name="radius" />}>
        <Slider label="Bo góc" min={0} max={200} step={1} value={element.radius} shown={String(element.radius)} onChange={(radius) => patch({ radius }, `radius:${element.id}`)} />
      </Pop>
    ) },
    fade, ...extra,
  ]} />;
}
