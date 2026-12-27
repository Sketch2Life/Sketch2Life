import { useLayoutEffect, useRef, type RefObject } from "react";
import { getDragSession, subscribeDrag } from "./libraryDrag";
import { libraryBounds, placeOnDrop, pointerToStage, type DropPlacement, type GuideLine } from "./dropMath";
import { CANVAS_FULL_NOTICE, MAX_ELEMENTS, PASTE_NEEDS_FREE_NOTICE, STAGE_H, STAGE_W, type CanvasElement } from "./canvasTypes";
import { findImageSlot } from "./canvasTemplates";
import type { Box } from "./canvasModel";
import type { LibraryItem, StagePoint } from "./panel/panelItems";

export interface DropHint { kind: "free" | "slot"; slotId?: string; guides: GuideLine[]; rect: Box }

interface StageDropOptions {
  workRef: RefObject<HTMLElement | null>;
  current(): DropPlacement;
  elements: CanvasElement[];
  slideKind: string;
  disabled?: boolean;
  onDropItem(item: LibraryItem, point: StagePoint | "slot", slotId?: string): void;
  onRefuse(message: string): void;
  onPreview?(hint: DropHint | null): void;
}

export function useStageDropTarget(options: StageDropOptions) {
  const live = useRef(options);
  live.current = options;
  const hint = useRef<DropHint | null>(null);
  useLayoutEffect(() => subscribeDrag(() => {
    const { workRef, current, elements, slideKind, disabled, onDropItem, onRefuse, onPreview } = live.current;
    const session = getDragSession();
    const work = workRef.current;
    const clear = () => {
      hint.current = null;
      onPreview?.(null);
    };
    if (!work || !session || disabled) { clear(); return; }
    const placed = current();
    const point = pointerToStage(session.point, work.getBoundingClientRect(), placed);
    if (!point || (slideKind === "FREE" && (point.x < 0 || point.x > STAGE_W || point.y < 0 || point.y > STAGE_H))) {
      clear();
      return;
    }
    session.zoom = placed.w / STAGE_W;
    const slot = session.elements.length === 1 && session.elements[0].type === "IMAGE" ? findImageSlot(elements, point) : null;
    const refusal = slideKind !== "FREE" ? PASTE_NEEDS_FREE_NOTICE
      : elements.length + session.elements.length > MAX_ELEMENTS && !slot ? CANVAS_FULL_NOTICE
      : null;
    if (session.phase === "drop") {
      clear();
      if (refusal) onRefuse(refusal);
      else if (slot) onDropItem(session.item, "slot", slot.id);
      else onDropItem(session.item, point);
      return;
    }
    if (refusal) { clear(); return; }
    const dropped = placeOnDrop(session.elements, point, elements, session.zoom);
    const rect = slot ?? libraryBounds(dropped.elements);
    hint.current = rect ? { kind: slot ? "slot" : "free", slotId: slot?.id, guides: slot ? [] : dropped.guides, rect } : null;
    onPreview?.(hint.current);
  }), []);
  return { hint };
}
