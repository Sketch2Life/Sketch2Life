import type { DragEvent, PointerEvent } from "react";
import type { LibraryItem, SlideCard, StagePoint } from "./panel/panelItems";
import { libraryBounds, sizeDropElements } from "./dropMath";
import type { CanvasElement } from "./canvasTypes";

export const LIBRARY_DRAG_MIME = "application/x-sketch2life-library";

export interface DragSession {
  item: LibraryItem;
  pointerId: number;
  ghostSize: { w: number; h: number } | null;
  startedAt: number;
  point: StagePoint;
  elements: CanvasElement[];
  phase: "move" | "drop";
  zoom: number;
}

let session: DragSession | null = null;
const listeners = new Set<() => void>();
const publish = () => listeners.forEach((listener) => listener());
export const getDragSession = () => session;
export const subscribeDrag = (listener: () => void) => {
  listeners.add(listener);
  return () => { listeners.delete(listener); };
};

export function beginLibraryDrag(item: LibraryItem, event: Pick<PointerEvent, "pointerId" | "clientX" | "clientY">): void {
  const built = item.build(null);
  const elements = "elements" in built ? sizeDropElements(built.elements) : [];
  const box = libraryBounds(elements);
  session = {
    item, pointerId: event.pointerId, startedAt: Date.now(), ghostSize: box ? { w: box.w, h: box.h } : null,
    point: { x: event.clientX, y: event.clientY }, elements, phase: "move", zoom: 1,
  };
  publish();
}

export function updateLibraryDrag(event: Pick<PointerEvent, "pointerId" | "clientX" | "clientY">, drop = false): void {
  if (!session || session.pointerId !== event.pointerId) return;
  session.point = { x: event.clientX, y: event.clientY };
  session.phase = drop ? "drop" : "move";
  publish();
  if (drop) endLibraryDrag();
}

export function endLibraryDrag(): void {
  if (!session) return;
  session = null;
  publish();
}

let slideCard: SlideCard | null = null;
export function markSlideCardDrag(card: SlideCard | null) { slideCard = card; }
export function getSlideCardDrag() { return slideCard; }

export function slideCardDragProps(build: () => SlideCard, disabled?: boolean) {
  return {
    draggable: !disabled,
    onDragStart(event: DragEvent<HTMLElement>) {
      if (disabled) { event.preventDefault(); return; }
      markSlideCardDrag(build());
      event.dataTransfer.setData(LIBRARY_DRAG_MIME, "slide-card");
      event.dataTransfer.effectAllowed = "copy";
    },
    onDragEnd() { markSlideCardDrag(null); },
  };
}
