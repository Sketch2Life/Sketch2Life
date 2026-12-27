import { useCallback, useEffect, useRef, useState } from "react";
import { guideApi } from "./guideApi";

/** Loads the pictures a guide shows (they need the bearer token) once each, and lets go of them when the screen closes. */
export function usePhotoUrls(): { urlOf: (photoId: string | null | undefined) => string | undefined; want: (photoId: string | null | undefined) => void } {
  const [urls, setUrls] = useState<Record<string, string>>({});
  const loaded = useRef<Record<string, string>>({});
  const asked = useRef<Set<string>>(new Set());

  useEffect(() => () => { Object.values(loaded.current).forEach((url) => URL.revokeObjectURL(url)); }, []);

  const want = useCallback((photoId: string | null | undefined) => {
    if (!photoId || asked.current.has(photoId)) return;
    asked.current.add(photoId);
    guideApi.photoUrl(photoId).then((url) => {
      loaded.current[photoId] = url;
      setUrls({ ...loaded.current });
    }).catch(() => asked.current.delete(photoId));
  }, []);

  return { urlOf: (photoId) => (photoId ? urls[photoId] : undefined), want };
}
