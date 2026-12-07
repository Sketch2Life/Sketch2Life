import { afterEach, describe, expect, it, vi } from "vitest";
import { installStaleAssetReload } from "../staleAssetReload";

let remove: (() => void) | undefined;

afterEach(() => {
  remove?.();
  window.sessionStorage.clear();
  vi.restoreAllMocks();
});

function preloadError(message: string): Event {
  return Object.assign(new Event("vite:preloadError", { cancelable: true }), { payload: new Error(message) });
}

describe("installStaleAssetReload", () => {
  it("refreshes the cached file and reloads when a preload fails", async () => {
    const reload = vi.fn();
    const fetcher = vi.fn().mockResolvedValue(new Response(""));
    remove = installStaleAssetReload({ reload, fetcher });

    window.dispatchEvent(preloadError("Unable to preload CSS for /assets/SvgDrawing-U3wT_A06.css"));

    await vi.waitFor(() => expect(reload).toHaveBeenCalledTimes(1));
    expect(fetcher).toHaveBeenCalledWith("/assets/SvgDrawing-U3wT_A06.css", { cache: "reload" });
  });

  it("does not reload again within a minute, and does after it", async () => {
    const reload = vi.fn();
    let time = 1_000_000;
    remove = installStaleAssetReload({ reload, now: () => time });

    window.dispatchEvent(preloadError("failed"));
    await vi.waitFor(() => expect(reload).toHaveBeenCalledTimes(1));
    time += 30_000;
    window.dispatchEvent(preloadError("failed"));
    time += 31_000;
    window.dispatchEvent(preloadError("failed"));

    await vi.waitFor(() => expect(reload).toHaveBeenCalledTimes(2));
  });

  it("still reloads when the file cannot be fetched", async () => {
    const reload = vi.fn();
    const fetcher = vi.fn().mockRejectedValue(new TypeError("offline"));
    remove = installStaleAssetReload({ reload, fetcher });

    window.dispatchEvent(preloadError("Failed to fetch dynamically imported module: https://example.test/assets/App-1.js"));

    await vi.waitFor(() => expect(reload).toHaveBeenCalledTimes(1));
  });

  it("stays put when the attempt cannot be recorded", async () => {
    const reload = vi.fn();
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    remove = installStaleAssetReload({ reload });

    window.dispatchEvent(preloadError("failed"));
    await Promise.resolve();

    expect(reload).not.toHaveBeenCalled();
  });
});
