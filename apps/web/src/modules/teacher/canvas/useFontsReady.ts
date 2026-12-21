import "./canvasFontFaces";
import { useEffect, useState } from "react";
import { LOADED_FAMILIES } from "./canvasFonts";

const SAMPLE = "Ấ ệ ữ Ắ Ằ Ẳ Ẵ Ặ";
const WEIGHTS = [400, 700];

/** Set after the first successful load: later mounts start ready and never bump. */
let loaded = false;
/** Test hook. */
export const resetFontsLoadedForTests = () => { loaded = false; };

/**
 * Resolves once the editor's web fonts have loaded or failed (at most `timeoutMs`), so a snapshot measures text with
 * the real faces. Resolves at once when the fonts already loaded or the browser has no font loading API.
 */
export function whenFontsLoaded(timeoutMs = 2000): Promise<void> {
  if (loaded) return Promise.resolve();
  const fonts = typeof document !== "undefined" ? document.fonts : undefined;
  if (!fonts || typeof fonts.load !== "function") return Promise.resolve();
  const loads = LOADED_FAMILIES.flatMap((family) => WEIGHTS.map((weight) => fonts.load(`${weight} 32px "${family}"`, SAMPLE)));
  const all = Promise.all(loads).then(() => { loaded = true; }, () => {});
  return Promise.race([all, new Promise<void>((resolve) => { setTimeout(resolve, timeoutMs); })]);
}

/**
 * Returns 0 until the editor's web fonts have loaded, then 1 (once). Konva does not repaint when a font arrives,
 * so the stage redraws when this changes. Mounts after the first load see 0 and never change (no extra render).
 */
export function useFontsReady(): number {
  const [ready, setReady] = useState(0);
  useEffect(() => {
    if (loaded) return;
    const fonts = typeof document !== "undefined" ? document.fonts : undefined;
    if (!fonts || typeof fonts.load !== "function") return;
    let live = true;
    const done = () => { loaded = true; if (live) setReady(1); };
    const loads = LOADED_FAMILIES.flatMap((family) => WEIGHTS.map((weight) => fonts.load(`${weight} 32px "${family}"`, SAMPLE)));
    Promise.all(loads).then(done, () => { if (live) setReady(1); });
    return () => { live = false; };
  }, []);
  return ready;
}
