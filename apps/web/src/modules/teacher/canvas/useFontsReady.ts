import { useEffect, useState } from "react";
import "./canvasFontFaces";

/** Characters from both subset files (latin and vietnamese): a load fetches only the files its sample needs. */
const SAMPLE = "Ag 1? Ấ ệ ữ Ắ Ằ Ẳ Ẵ Ặ";
const loaded = new Set<string>();
const pending = new Map<string, Promise<void>>();

export function resetFontsLoadedForTests() { loaded.clear(); pending.clear(); }

const loader = () => (typeof document !== "undefined" && typeof document.fonts?.load === "function" ? document.fonts : null);

/** Loads one face once. A failure resolves too (the fallback face is drawn) and is retried next time. */
function loadFace(fonts: FontFaceSet, spec: string): Promise<void> {
  if (loaded.has(spec)) return Promise.resolve();
  let load = pending.get(spec);
  if (!load) {
    load = fonts.load(spec, SAMPLE).then(() => { loaded.add(spec); }, () => {}).finally(() => { pending.delete(spec); });
    pending.set(spec, load);
  }
  return load;
}

/** True when nothing has to be waited for before measuring with these faces. */
export const fontsLoaded = (specs: readonly string[]) => !loader() || specs.every((spec) => loaded.has(spec));

/** Resolves when the faces of `specs` (see `fontSpecs`) are loaded, or after `timeoutMs`. Never rejects. */
export function whenFontsLoaded(specs: readonly string[], timeoutMs = 2000): Promise<void> {
  const fonts = loader();
  if (!fonts) return Promise.resolve();
  let timer: ReturnType<typeof setTimeout> | undefined;
  return Promise.race([
    Promise.all(specs.map((spec) => loadFace(fonts, spec))).then(() => {}),
    new Promise<void>((resolve) => { timer = setTimeout(resolve, timeoutMs); }),
  ]).finally(() => clearTimeout(timer));
}

/** Counts up each time faces this caller was waiting for have arrived, so it can measure and draw again. */
export function useFontsReady(specs: readonly string[]): number {
  const [version, setVersion] = useState(0);
  const key = specs.join("|");
  useEffect(() => {
    const fonts = loader();
    const missing = key.split("|").filter((spec) => spec && !loaded.has(spec));
    if (!fonts || !missing.length) return;
    let live = true;
    void Promise.all(missing.map((spec) => loadFace(fonts, spec))).then(() => { if (live) setVersion((v) => v + 1); });
    return () => { live = false; };
  }, [key]);
  return version;
}
