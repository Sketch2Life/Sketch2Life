import { clampBox, selectionBounds, snapBox } from "./canvasModel";
import { STAGE_W, type CanvasElement } from "./canvasTypes";
import type { LibraryItem, StagePoint } from "./panel/panelItems";

export type GuideLine = { axis: "x" | "y"; value: number };
export interface DropPlacement { w: number; pan: StagePoint }
type Bounds = Pick<DOMRect, "left" | "right" | "top" | "bottom">;

export function pointerToStage(client: StagePoint, rect: Bounds, placed: DropPlacement): StagePoint | null {
  const zoom = placed.w / STAGE_W;
  if (zoom <= 0 || client.x < rect.left || client.x >= rect.right || client.y < rect.top || client.y >= rect.bottom) return null;
  return { x: (client.x - rect.left - placed.pan.x) / zoom, y: (client.y - rect.top - placed.pan.y) / zoom };
}

export function libraryBounds(elements: CanvasElement[]) {
  return selectionBounds(elements, elements.map(({ id }) => id));
}

export function sizeDropElements(elements: CanvasElement[]): CanvasElement[] {
  const [element] = elements;
  if (elements.length !== 1 || element.type !== "IMAGE" || element.w <= STAGE_W / 2) return elements;
  const w = STAGE_W / 2;
  return [{ ...element, w, h: element.h * w / element.w }];
}

export function defaultDropSize(item: LibraryItem): { w: number; h: number } {
  const built = item.build(null);
  if ("refusal" in built) return { w: 0, h: 0 };
  const box = libraryBounds(sizeDropElements(built.elements));
  return { w: box?.w ?? 0, h: box?.h ?? 0 };
}

export function placeOnDrop(elements: CanvasElement[], point: StagePoint, others: CanvasElement[], zoom: number) {
  const box = libraryBounds(elements);
  if (!box) return { elements, guides: [] as GuideLine[] };
  const centred = { ...box, x: point.x - box.w / 2, y: point.y - box.h / 2 };
  const snapped = snapBox(centred, others, 5 / zoom);
  return {
    elements: elements.map((element) => ({
      ...element,
      ...clampBox({ ...element, x: element.x + snapped.x - box.x, y: element.y + snapped.y - box.y }),
    })),
    guides: [
      ...snapped.guides.vertical.map((value): GuideLine => ({ axis: "x", value })),
      ...snapped.guides.horizontal.map((value): GuideLine => ({ axis: "y", value })),
    ],
  };
}
