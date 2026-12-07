// After a deploy, a tab opened earlier can ask for hashed files that are gone (or not yet published).
// Vite reports this as `vite:preloadError`; reloading picks up the current index.html.

const STORAGE_KEY = "stale-asset-reload-at";
const RETRY_WINDOW_MS = 60_000;
const REFRESH_TIMEOUT_MS = 3_000;

interface ReloadOptions {
  target?: Window;
  reload?: () => void;
  now?: () => number;
  fetcher?: typeof fetch;
}

/** The asset address named in Vite's preload or dynamic import error, if any. */
function failedAssetUrl(error: unknown): string | null {
  const message = error instanceof Error ? error.message : "";
  return /(?:https?:\/\/[^\s'"]+|\/assets\/[^\s'"]+)\.(?:css|js)/.exec(message)?.[0] ?? null;
}

/** Records this attempt; false when one was made recently or it cannot be recorded (loop guard). */
function claimReload(target: Window, now: number): boolean {
  try {
    const previous = Number(target.sessionStorage.getItem(STORAGE_KEY));
    if (previous && now - previous < RETRY_WINDOW_MS) return false;
    target.sessionStorage.setItem(STORAGE_KEY, String(now));
    return true;
  } catch {
    return false;
  }
}

/** Overwrites a cached HTML fallback stored under the asset address, without blocking the reload for long. */
async function refreshCachedAsset(url: string, fetcher: typeof fetch): Promise<void> {
  const timeout = new Promise<void>((resolve) => setTimeout(resolve, REFRESH_TIMEOUT_MS));
  const request = Promise.resolve()
    .then(() => fetcher(url, { cache: "reload" }))
    .then(() => undefined, () => undefined);
  await Promise.race([request, timeout]);
}

export function installStaleAssetReload({
  target = window,
  reload = () => target.location.reload(),
  now = Date.now,
  fetcher = (input, init) => fetch(input, init),
}: ReloadOptions = {}): () => void {
  const onPreloadError = (event: Event) => {
    if (!claimReload(target, now())) return;
    const url = failedAssetUrl((event as Event & { payload?: unknown }).payload);
    void (url ? refreshCachedAsset(url, fetcher) : Promise.resolve()).then(reload);
  };
  target.addEventListener("vite:preloadError", onPreloadError);
  return () => target.removeEventListener("vite:preloadError", onPreloadError);
}
