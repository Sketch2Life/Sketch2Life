import type Konva from "konva";
import { flushSync } from "react-dom";
import { createRoot } from "react-dom/client";
import { fontSpecs } from "./canvasFonts";
import { CanvasStage } from "./CanvasStage";
import type { CanvasBlock } from "./canvasTypes";
import { preloadCanvasImages } from "./useCanvasImage";
import { whenFontsLoaded } from "./useFontsReady";

/** Snapshot width in CSS pixels (the rail shows it at 160): about 200 x 112. */
export const SNAPSHOT_W = 200;
const JPEG_QUALITY = 0.7;

/**
 * Draws one canvas slide in a detached, short-lived Konva stage and returns it as a small JPEG. Pictures and fonts are
 * loaded first (from the shared caches), so the snapshot is never taken with a blank image or a fallback face. The
 * stage is unmounted before this returns: at most one hidden stage exists while the queue runs.
 */
export async function renderSnapshot(canvas: CanvasBlock, occurrenceId: string, width = SNAPSHOT_W): Promise<Blob | null> {
  await Promise.all([preloadCanvasImages(canvas, occurrenceId), whenFontsLoaded(fontSpecs(canvas.elements))]);
  const host = document.createElement("div");
  const root = createRoot(host);
  let stage: Konva.Stage | null = null;
  try {
    flushSync(() => {
      root.render(<CanvasStage canvas={canvas} occurrenceId={occurrenceId} width={width} onStage={(node) => { stage = node; }} />);
    });
    const ready = stage as Konva.Stage | null;
    if (!ready) return null;
    return (await ready.toBlob({ mimeType: "image/jpeg", quality: JPEG_QUALITY, pixelRatio: 1 })) as Blob | null;
  } finally {
    root.unmount();
  }
}
