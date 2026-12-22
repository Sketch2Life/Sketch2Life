import type { CanvasImage } from "../canvasTypes";
import { Icon } from "../canvasIcons";
import { ImagePicker } from "../ImagePicker";
import { Tooltip } from "../Tooltip";
import { Btn, OpacityPop, Pop, Slider, type SelectionBarProps } from "./barParts";
import { BorderPop } from "./BorderPop";
import { FitRow, type BarItem } from "./FitRow";

export interface CropControls {
  /** Crop mode is on: the bar only finishes or cancels it. */
  active: boolean;
  /** The picture has loaded and may be cropped. */
  ready: boolean;
  start: () => void;
  apply: () => void;
  cancel: () => void;
  /** "Bỏ cắt". */
  reset: () => void;
}

export function ImageBar({ element, patch, crop, occurrenceId = "", onReplaceImage, onCircle, extra = [] }: {
  element: CanvasImage; patch: SelectionBarProps["onPatch"]; crop?: CropControls; extra?: (BarItem | null | false)[];
} & Pick<SelectionBarProps, "occurrenceId" | "onReplaceImage" | "onCircle">) {
  const uncropButton = crop && element.crop ? { id: "uncrop", w: 74, keep: true, node: <Btn label="Bỏ cắt" text="Bỏ cắt" onClick={crop.reset} /> } : null;
  if (crop?.active) {
    // Marked so that pressing them does not count as "a press outside the picture".
    return <div className="ed-canvas-bar__group" data-crop-ui>
      <Btn label="Xong" text="Xong" onClick={crop.apply} />
      <Btn label="Hủy cắt" text="Hủy" onClick={crop.cancel} />
      {uncropButton?.node}
    </div>;
  }
  const radius = element.radius ?? 0;
  return <FitRow items={[
    onCircle ? { id: "circle", w: 128, node: <Tooltip label="Khoanh tròn một chỗ trên ảnh"><button type="button" className="ed-canvas-bar__btn ed-canvas-bar__circle" onClick={onCircle}>◯ Khoanh tròn</button></Tooltip> } : null,
    onReplaceImage ? { id: "replace", w: 112, keep: true, node: (
      <Pop label="Thay ảnh" wide trigger={<><Icon name="replace" /><span className="ed-canvas-bar__txt">Thay ảnh</span></>}>
        {(close) => <ImagePicker occurrenceId={occurrenceId} onPick={(picked) => { const ok = picked.type === "IMAGE" && onReplaceImage(picked); if (ok) close(); return ok; }} />}
      </Pop>
    ) } : null,
    crop ? { id: "crop", w: 36, keep: true, node: <Btn label="Cắt ảnh" icon="crop" unavailable={crop.ready ? undefined : "Chờ ảnh tải xong mới cắt được"} onClick={crop.start} /> } : null,
    uncropButton,
    { id: "flip", w: 36, node: (
      <Pop label="Lật ảnh" chevron={false} trigger={<Icon name="flip" />}>
        <div className="ed-canvas-pop__stack">
          <Btn label="Lật ngang" text="Lật ngang" on={Boolean(element.flip_x)} onClick={() => patch({ flip_x: !element.flip_x })} />
          <Btn label="Lật dọc" text="Lật dọc" on={Boolean(element.flip_y)} onClick={() => patch({ flip_y: !element.flip_y })} />
        </div>
      </Pop>
    ) },
    { id: "radius", w: 36, node: (
      <Pop label="Bo góc" chevron={false} trigger={<Icon name="radius" />}>
        <Slider label="Bo góc" min={0} max={200} step={1} value={radius} shown={String(radius)} onChange={(next) => patch({ radius: next }, `radius:${element.id}`)} />
      </Pop>
    ) },
    { id: "border", w: 36, node: <BorderPop element={element} patch={patch} /> },
    { id: "opacity", w: 36, node: <OpacityPop id={element.id} opacity={element.opacity} onChange={(opacity, mergeKey) => patch({ opacity }, mergeKey)} /> },
    ...extra,
  ]} />;
}
