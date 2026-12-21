import { useEffect, useState } from "react";
import { LOADED_FAMILIES } from "./canvasFonts";

const SAMPLE = "Ấ ệ ữ Ắ Ằ Ẳ Ẵ Ặ";

/** Increments once the editor's web fonts have loaded, so Konva (which does not repaint on font arrival) can redraw. */
export function useFontsReady(): number {
  const [ready, setReady] = useState(0);
  useEffect(() => {
    const fonts = typeof document !== "undefined" ? document.fonts : undefined;
    if (!fonts || typeof fonts.load !== "function") return;
    let live = true;
    const bump = () => { if (live) setReady((n) => n + 1); };
    const loads = LOADED_FAMILIES.flatMap((family) => [400, 700].map((weight) => fonts.load(`${weight} 32px "${family}"`, SAMPLE)));
    Promise.all(loads).then(bump, bump);
    return () => { live = false; };
  }, []);
  return ready;
}
