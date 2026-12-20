import type { CanvasText } from "./canvasTypes";

export const FONT_STACK: Record<CanvasText["font"], string> = {
  SANS: "system-ui, -apple-system, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif",
  ROUNDED: "Nunito, ui-rounded, 'Varela Round', 'Segoe UI', system-ui, sans-serif",
  SERIF: "Georgia, 'Times New Roman', Times, serif",
};
