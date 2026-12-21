import { useEffect, useState } from "react";
import { guideApi } from "../../../shared/guides/guideApi";
import { teacherPresentationApi } from "../../../shared/api/teacherPresentationApi";
import type { CanvasBlock } from "./canvasTypes";

/** What Konva draws: the decoded <img>, or a smaller bitmap of it when the picture is very large. */
export type CanvasPicture = HTMLImageElement | ImageBitmap;
export interface CanvasImageSource { asset_ref?: string; photo_id?: string }

/** Uploaded pictures are drawn at most this many pixels on the long side. */
export const MAX_IMAGE_SIDE = 2048;

/**
 * One load and one decode per picture for the whole page: the editor, the slide snapshots and the read-only views
 * share it. Keyed by source (an upload is per occurrence; a guide photo is global). A failed load is forgotten so a
 * later mount tries again.
 */
const cache = new Map<string, Promise<CanvasPicture>>();
/** Pictures that finished loading, so a later mount draws them on its first render. */
const ready = new Map<string, CanvasPicture>();
/** Object URLs the cache made, revoked when it is cleared. */
const objectUrls = new Map<string, string>();

export function imageKey(src: CanvasImageSource, occurrenceId: string): string | null {
  if (src.asset_ref) return `asset:${occurrenceId}:${src.asset_ref}`;
  if (src.photo_id) return `photo:${src.photo_id}`;
  return null;
}

function decode(url: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const image = new window.Image();
    image.onload = () => resolve(image);
    image.onerror = () => reject(new Error("IMAGE_DECODE"));
    image.src = url;
  });
}

/** A picture longer than MAX_IMAGE_SIDE becomes a resized bitmap when the browser can make one; otherwise as is. */
async function downscale(image: HTMLImageElement): Promise<CanvasPicture> {
  const w = image.naturalWidth || image.width;
  const h = image.naturalHeight || image.height;
  const long = Math.max(w, h);
  const make = (globalThis as { createImageBitmap?: typeof createImageBitmap }).createImageBitmap;
  if (long <= MAX_IMAGE_SIDE || typeof make !== "function") return image;
  const ratio = MAX_IMAGE_SIDE / long;
  try {
    return await make(image, { resizeWidth: Math.round(w * ratio), resizeHeight: Math.round(h * ratio), resizeQuality: "high" });
  } catch {
    return image;
  }
}

async function fetchUrl(src: CanvasImageSource, occurrenceId: string): Promise<string> {
  if (src.asset_ref) return URL.createObjectURL(await teacherPresentationApi.image(occurrenceId, src.asset_ref));
  return guideApi.photoUrl(src.photo_id as string);
}

/** The shared load of one picture (started on first ask), or null for an element without a source. */
export function loadCanvasImage(src: CanvasImageSource, occurrenceId: string): Promise<CanvasPicture> | null {
  const key = imageKey(src, occurrenceId);
  if (!key) return null;
  const known = cache.get(key);
  if (known) return known;
  const job: Promise<CanvasPicture> = (async () => {
    const url = await fetchUrl(src, occurrenceId);
    // A load that outlived clearCanvasImageCache still answers its waiters but keeps nothing.
    const current = () => cache.get(key) === job;
    if (current()) objectUrls.set(key, url);
    try {
      const picture = await downscale(await decode(url));
      if (current()) ready.set(key, picture);
      return picture;
    } finally {
      if (!current()) URL.revokeObjectURL(url);
    }
  })();
  cache.set(key, job);
  job.catch(() => {
    if (cache.get(key) !== job) return;
    cache.delete(key);
    const url = objectUrls.get(key);
    if (url) { URL.revokeObjectURL(url); objectUrls.delete(key); }
  });
  return job;
}

export function peekCanvasImage(src: CanvasImageSource, occurrenceId: string): CanvasPicture | null {
  const key = imageKey(src, occurrenceId);
  return key ? ready.get(key) ?? null : null;
}

/** Starts (or joins) the load of every picture on a canvas and waits until each has loaded or failed. */
export async function preloadCanvasImages(canvas: CanvasBlock, occurrenceId: string): Promise<void> {
  const loads = (canvas.elements ?? []).flatMap((el) => (el.type === "IMAGE" ? [loadCanvasImage(el, occurrenceId)] : []));
  await Promise.allSettled(loads.filter(Boolean));
}

/** Forgets every picture and revokes the object URLs (the slides page calls this when it closes). */
export function clearCanvasImageCache(): void {
  for (const url of objectUrls.values()) URL.revokeObjectURL(url);
  for (const picture of ready.values()) if (typeof (picture as ImageBitmap).close === "function") (picture as ImageBitmap).close();
  objectUrls.clear();
  ready.clear();
  cache.clear();
}

/** The picture of an IMAGE element, or null while it loads or if it cannot be loaded. */
export function useCanvasImage(src: CanvasImageSource, occurrenceId: string): CanvasPicture | null {
  const key = imageKey(src, occurrenceId);
  const [loaded, setLoaded] = useState<{ key: string; picture: CanvasPicture } | null>(null);
  const { asset_ref: assetRef, photo_id: photoId } = src;

  useEffect(() => {
    if (!key) return undefined;
    let live = true;
    loadCanvasImage({ asset_ref: assetRef, photo_id: photoId }, occurrenceId)?.then(
      (picture) => { if (live) setLoaded((cur) => (cur?.key === key && cur.picture === picture ? cur : { key, picture })); },
      () => {},
    );
    return () => { live = false; };
  }, [key, assetRef, photoId, occurrenceId]);

  if (!key) return null;
  if (loaded?.key === key) return loaded.picture;
  return ready.get(key) ?? null;
}
