import type { CSSProperties } from "react";
import { Icon } from "./canvasIcons";
import { Tooltip } from "./Tooltip";
import { shortcutKeys } from "./shortcutMap";
import { LOCK_HINT, type CanvasElement, type CanvasFontFamily } from "./canvasTypes";
import { Arrange, Btn, PositionPop, Sep, barClass, keepFocus, type SelectionBarProps } from "./bars/barParts";
import { ImageBar, type CropControls } from "./bars/ImageBar";
import { ShapeBar } from "./bars/ShapeBar";
import { TextBar } from "./bars/TextBar";
import { WidgetBar } from "./bars/WidgetBar";
import { OverflowMenu, type OverflowAction } from "./OverflowMenu";
import type { BarItem } from "./bars/FitRow";

export { BackgroundBar, type BackgroundBarProps } from "./bars/BackgroundBar";
export { MultiSelectionBar, type MultiSelectionBarProps } from "./bars/MultiBar";
export { barDensity, type BarDensity, type SelectionBarProps } from "./bars/barParts";

export function SelectionBar({ element, onPatch, onReorder, onAlign, locked = false, occurrenceId = "", onReplaceImage, onCircle, density = "full", externalPosition = false, usedFonts, onFontPreview, onNotice, crop, brush }: SelectionBarProps & {
  crop?: CropControls;
  /** "Sao chép kiểu": the copy-style brush. */
  brush?: { active: boolean; toggle: () => void };
  onNotice?: (message: string) => void;
  /** Fonts already used in the lesson (listed first in the font menu). */
  usedFonts?: readonly CanvasFontFamily[];
  /** A font hovered in the menu (null: back to the real one). Draw only: never an edit. */
  onFontPreview?: (family: CanvasFontFamily | null) => void;
}) {
  const patch = (p: Partial<CanvasElement>, mergeKey?: string) => (mergeKey ? onPatch(p, mergeKey) : onPatch(p));
  const tight = density === "min";
  const pageAlign = onAlign && !locked ? onAlign : undefined;
  // What every kind of element ends its row with: the brush, then layer order and page alignment.
  const extra: (BarItem | null)[] = [
    brush ? { id: "brush", w: 36, node: <Btn label="Sao chép kiểu" icon="brush" on={brush.active} onClick={brush.toggle} /> } : null,
    externalPosition ? null : { id: "sep-tail", w: 9, sep: true, node: <Sep /> },
    externalPosition ? null : tight ? { id: "position", w: 90, node: <PositionPop onAlign={pageAlign}><Arrange onReorder={onReorder} /></PositionPop> }
      : { id: "arrange", w: 74, node: <Arrange onReorder={onReorder} /> },
    !externalPosition && !tight && pageAlign ? { id: "position", w: 90, node: <PositionPop onAlign={pageAlign} /> } : null,
  ];
  return (
    <div className={barClass(density)} role="toolbar" aria-label="Chỉnh phần tử đang chọn">
      {element.type === "TEXT" && <TextBar elements={[element]} apply={(change, mergeKey) => patch(change(element) as Partial<CanvasElement>, mergeKey)} usedFonts={usedFonts} onFontPreview={onFontPreview} onNotice={onNotice} extra={extra} />}
      {element.type === "SHAPE" && <ShapeBar element={element} patch={patch} extra={extra} />}
      {element.type === "IMAGE" && <ImageBar element={element} patch={patch} crop={crop} occurrenceId={occurrenceId} onReplaceImage={onReplaceImage} onCircle={onCircle} extra={extra} />}
      {(element.type === "WIDGET" || element.type === "VIDEO") && <><WidgetBar element={element} patch={patch} locked={locked} />{pageAlign && !externalPosition && <><Sep /><PositionPop onAlign={pageAlign} /></>}</>}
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
  actions?: OverflowAction[];
}

/** The small floating bar next to the selection: duplicate, lock, delete. */
export function MiniBar({ locked, onDuplicate, onToggleLock, onDelete, style, actions }: MiniBarProps) {
  return (
    <div data-testid="editor-minibar" className="ed-root ed-canvas-mini" role="toolbar" aria-label="Thao tác nhanh" style={style}>
      <Btn label="Nhân đôi" shortcut="duplicate" icon="copy" onClick={onDuplicate} />
      <Tooltip label={LOCK_HINT} shortcut={shortcutKeys("lock")}>
        <button type="button" className={`ed-canvas-bar__btn${locked ? " is-on" : ""}`} aria-label={locked ? "Mở khóa" : "Khóa"} aria-pressed={locked} onMouseDown={keepFocus} onClick={onToggleLock}>
          <Icon name={locked ? "lock" : "unlock"} />
        </button>
      </Tooltip>
      <Btn label="Xóa" shortcut="delete" icon="trash" onClick={onDelete} />
      {actions && <OverflowMenu label="Thao tác phần tử" icon={<span aria-hidden="true">…</span>} items={actions} />}
    </div>
  );
}
