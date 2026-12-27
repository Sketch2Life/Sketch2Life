import { useEffect, useRef, useState } from "react";
import { normalizeCanvas, type CanvasBlock } from "./canvasTypes";
import { thumbnailQueue } from "./thumbnailQueue";

/** Edits come in bursts (typing commits per key): wait this long after the last commit before re-rendering. */
export const THUMBNAIL_DEBOUNCE_MS = 250;

const contentKeys = new WeakMap<object, string>();

/** FNV-1a over the JSON of the canvas: equal content gives an equal key. */
function hash(text: string): string {
  let h = 0x811c9dc5;
  for (let i = 0; i < text.length; i += 1) {
    h ^= text.charCodeAt(i);
    h = Math.imul(h, 0x01000193);
  }
  return (h >>> 0).toString(36);
}

/**
 * The revision key of a committed canvas: computed once per canvas object (identity), and equal for equal content,
 * so a save that returns the same slides, or a parent re-render during a drag preview, never re-renders a thumbnail.
 */
export function canvasRevisionKey(slideId: string, canvas: CanvasBlock): string {
  let key = contentKeys.get(canvas);
  if (key === undefined) {
    const json = JSON.stringify(normalizeCanvas(canvas));
    key = `${hash(json)}:${json.length}`;
    contentKeys.set(canvas, key);
  }
  return `${slideId}:${key}`;
}

/**
 * An object URL of a small JPEG snapshot of a canvas slide, or null until the first one is ready. Re-rendered only when
 * `revisionKey` changes (debounced, through the one-at-a-time thumbnail queue; `active` goes first). The previous URL
 * is revoked when a new one arrives and the last one on unmount. konva loads only inside the queued task.
 */
export function useSlideThumbnail(canvas: CanvasBlock, occurrenceId: string, revisionKey: string, active = false): string | null {
  const [url, setUrl] = useState<string | null>(null);
  const urlRef = useRef<string | null>(null);
  const canvasRef = useRef(canvas);
  canvasRef.current = canvas;
  const activeRef = useRef(active);
  activeRef.current = active;

  useEffect(() => {
    let live = true;
    let cancel = () => {};
    const start = () => {
      cancel = thumbnailQueue.enqueue({
        priority: activeRef.current,
        run: async () => {
          if (!live) return;
          const { renderSnapshot } = await import("./thumbnailRender");
          if (!live) return;
          const blob = await renderSnapshot(canvasRef.current, occurrenceId);
          if (!live || !blob) return;
          const next = URL.createObjectURL(blob);
          if (urlRef.current) URL.revokeObjectURL(urlRef.current);
          urlRef.current = next;
          setUrl(next);
        },
      });
    };
    // The first snapshot is wanted now; later ones wait for the edit burst to end.
    const timer = urlRef.current === null ? null : setTimeout(start, THUMBNAIL_DEBOUNCE_MS);
    if (timer === null) start();
    return () => {
      live = false;
      if (timer !== null) clearTimeout(timer);
      cancel();
    };
  }, [revisionKey, occurrenceId]);

  useEffect(() => () => {
    if (urlRef.current) URL.revokeObjectURL(urlRef.current);
    urlRef.current = null;
  }, []);

  return url;
}
