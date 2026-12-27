import { expect, it, vi } from "vitest";

vi.mock("react-konva", () => { throw new Error("The panel, bars and drag engine must stay independent of react-konva"); });
vi.mock("konva", () => { throw new Error("The panel, bars and drag engine must stay independent of konva"); });
vi.mock("../../../../shared/api/teacherPresentationApi", () => ({ teacherPresentationApi: { guideSlideSubjects: async () => [] } }));

const modules = import.meta.glob("../{*,panel/*,bars/*}.{ts,tsx}");

/** konva lives in lazy chunks only. These modules draw on a Konva stage (directly or through one) and may load it. */
const STAGE_SIDE = new Set(["textFit", "CanvasEditor", "CanvasStage", "CanvasSlideEditor", "thumbnailRender", "Filmstrip", "StudioLayouts", "LessonLibrary", "EditorShell", "useSlideThumbnail", "DeckDialog", "WidgetLayer", "TextOverlay", "ImagePicker", "useCanvasImage", "SelectionBar"]);
const FREE = ["AddPanel", "ContextBar", "DragGhost", "DropOverlay", "EmptyState", "OverflowMenu", "PositionPanel", "Tooltip", "UploadProgress", "dropMath", "libraryDrag", "shortcutMap", "useBarDensity", "useCanvasKeys", "useImageIntake", "useLibraryDrag", "useStageDropTarget", "itemActions", "elementClipboard", "useGuideDrawing", "canvasEditorMemory", "deckInsert", "slideClipboard", "TopBar",
  "panel/ElementsTab", "panel/GuideTab", "panel/LessonsTab", "panel/TextTab", "panel/UploadsTab", "panel/HorizontalShelf", "panel/GuideSetShelf", "panel/ActivityShelf", "panel/panelItems", "panel/usePanelSearch",
  "bars/BackgroundBar", "bars/ImageBar", "bars/MultiBar", "bars/ShapeBar", "bars/TextBar", "bars/WidgetBar", "bars/barParts"];

it("finds the modules it is meant to guard", () => {
  const known = new Set(Object.keys(modules).map((path) => path.replace("../", "").replace(/\.tsx?$/, "")));
  for (const name of FREE) expect(known.has(name), name).toBe(true);
});

it.each(FREE)("%s loads without konva or react-konva", async (name) => {
  const load = Object.entries(modules).find(([path]) => path.replace("../", "").replace(/\.tsx?$/, "") === name)![1];
  await expect(load()).resolves.toBeTruthy();
});

it("every module that does need konva is listed as stage-side", async () => {
  const stray: string[] = [];
  for (const [path, load] of Object.entries(modules)) {
    const name = path.replace("../", "").replace(/\.tsx?$/, "");
    if (STAGE_SIDE.has(name) || FREE.includes(name)) continue;
    try { await load(); } catch { stray.push(name); }
  }
  expect(stray).toEqual([]);
});
