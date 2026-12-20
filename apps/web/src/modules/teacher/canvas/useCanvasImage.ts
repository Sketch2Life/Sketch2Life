import { useEffect, useState } from "react";
import { usePhotoUrls } from "../../../shared/guides/usePhotoUrls";
import { teacherPresentationApi } from "../../../shared/api/teacherPresentationApi";

function load(url: string, onLoad: (image: HTMLImageElement) => void): () => void {
  const image = new window.Image();
  let live = true;
  image.onload = () => { if (live) onLoad(image); };
  image.src = url;
  return () => { live = false; image.onload = null; };
}

/** The picture of an IMAGE element as a decoded <img>, or null while it loads or if it cannot be loaded. */
export function useCanvasImage(src: { asset_ref?: string; photo_id?: string }, occurrenceId: string): HTMLImageElement | null {
  const [asset, setAsset] = useState<{ ref: string; image: HTMLImageElement } | null>(null);
  const [photo, setPhoto] = useState<{ url: string; image: HTMLImageElement } | null>(null);
  const { urlOf, want } = usePhotoUrls();
  const { asset_ref: assetRef, photo_id: photoId } = src;

  useEffect(() => {
    if (!assetRef) return;
    const controller = new AbortController();
    let objectUrl: string | null = null;
    let stop = () => {};
    teacherPresentationApi.image(occurrenceId, assetRef, controller.signal).then((blob) => {
      if (controller.signal.aborted) return;
      objectUrl = URL.createObjectURL(blob);
      stop = load(objectUrl, (image) => setAsset({ ref: assetRef, image }));
    }).catch(() => {});
    return () => { controller.abort(); stop(); if (objectUrl) URL.revokeObjectURL(objectUrl); };
  }, [assetRef, occurrenceId]);

  useEffect(() => { if (photoId) want(photoId); }, [photoId, want]);
  const photoUrl = urlOf(photoId);
  useEffect(() => {
    if (!photoUrl) return;
    return load(photoUrl, (image) => setPhoto({ url: photoUrl, image }));
  }, [photoUrl]);

  if (assetRef) return asset?.ref === assetRef ? asset.image : null;
  if (photoId && photoUrl) return photo?.url === photoUrl ? photo.image : null;
  return null;
}
