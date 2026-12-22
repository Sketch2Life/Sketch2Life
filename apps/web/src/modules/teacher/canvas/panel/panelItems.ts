import type { CanvasElement, CanvasShapeKind } from "../canvasTypes";
import type { LessonPick } from "../LessonLibrary";
import type { TemplateChoice } from "../templateChoice";
import type { DrawingBox } from "../useGuideDrawing";

export const PANEL_TABS = [
  { id: "lessons", label: "Mẫu", icon: "decks" },
  { id: "elements", label: "Thành phần", icon: "shapes" },
  { id: "text", label: "Văn bản", icon: "text" },
  { id: "uploads", label: "Tải lên", icon: "image" },
  { id: "guide", label: "Hướng dẫn vẽ", icon: "widget" },
] as const;
export const PANEL_TITLE = "Thêm vào slide";
export type PanelTabId = typeof PANEL_TABS[number]["id"];
export type LibraryItemKind = "TEXT" | "SHAPE" | "IMAGE" | "WIDGET" | "VIDEO" | "GUIDE_STEP";
export interface StagePoint { x: number; y: number }
export type PanelPreview = { shape?: CanvasShapeKind; src?: string; text?: string };
export type LibraryBuild = { elements: CanvasElement[] } | { refusal: string };
export interface LibraryItem {
  id: string;
  kind: LibraryItemKind;
  label: string;
  keywords: readonly string[];
  preview: PanelPreview;
  build(at: StagePoint | null): LibraryBuild;
  /** Content that has to be fetched first: a drop only says where it goes; `build`'s elements stand in for its size. */
  later?(slideId: string, box: DrawingBox): void;
}
export type SlideCard =
  | { kind: "LESSON"; pick: LessonPick }
  | { kind: "LAYOUT" | "TEMPLATE"; choice: TemplateChoice };

export const PANEL_TAB_KEY = "sketch2life.editor.panelTab";
export function readPanelTab(): PanelTabId {
  try {
    const saved = sessionStorage.getItem(PANEL_TAB_KEY);
    return PANEL_TABS.find(({ id }) => id === saved)?.id ?? "elements";
  } catch {
    return "elements";
  }
}

export function elementItem(
  id: string, kind: LibraryItemKind, label: string, build: () => CanvasElement,
  preview: PanelPreview = {}, keywords: readonly string[] = [],
): LibraryItem {
  return { id, kind, label, preview, keywords, build(at) {
    const element = build();
    return { elements: [at ? { ...element, x: at.x - element.w / 2, y: at.y - element.h / 2 } : element] };
  } };
}
