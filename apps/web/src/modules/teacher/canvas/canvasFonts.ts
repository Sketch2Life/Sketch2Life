import type { CanvasText } from "./canvasTypes";
/** Families shipped with the editor (their CSS lives in canvasFontFaces.ts, imported only by the lazy canvas chunk). */
export const BUNDLED_FAMILIES = ["Be Vietnam Pro", "Baloo 2"] as const;

/** Shared by the Konva stage and the textarea overlay so edit and display wrap identically (phone: CanvasSlide.tsx). */
export const CANVAS_LINE_HEIGHT = 1.25;

export const CANVAS_FONT_FAMILIES: Record<CanvasText["font"], string> = {
  SANS: "'Be Vietnam Pro', system-ui, -apple-system, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif",
  ROUNDED: "'Baloo 2', 'Be Vietnam Pro', ui-rounded, 'Varela Round', 'Segoe UI', system-ui, sans-serif",
  SERIF: "'Noto Serif', Georgia, 'Times New Roman', Times, serif",
};
export const FONT_STACK = CANVAS_FONT_FAMILIES;

/** First family of a stack, unquoted. */
export const firstFamily = (stack: string): string => stack.split(",")[0].trim().replace(/^['"]|['"]$/g, "");

/** Families the editor loads before redrawing (the bundled ones; serif stays a system face). */
export const LOADED_FAMILIES: readonly string[] = BUNDLED_FAMILIES;
/** Serif is a system stack; these are the faces we accept as Vietnamese-capable for it. */
export const VIETNAMESE_SYSTEM_SERIFS = ["Noto Serif", "Georgia"] as const;

export const TEXT_PRESETS = {
  heading: { font_size: 64, bold: true },
  subheading: { font_size: 40, bold: true },
  body: { font_size: 28, bold: false },
} as const;
export type TextPreset = keyof typeof TEXT_PRESETS;
