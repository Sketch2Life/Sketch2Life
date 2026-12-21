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
