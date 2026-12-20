import { renderHook, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const image = vi.fn();
vi.mock("../../../../shared/api/teacherPresentationApi", () => ({ teacherPresentationApi: { image: (...a: unknown[]) => image(...a) } }));
vi.mock("../../../../shared/guides/usePhotoUrls", () => ({ usePhotoUrls: () => ({ urlOf: () => undefined, want: () => {} }) }));

import { useCanvasImage } from "../useCanvasImage";

let created: HTMLImageElement[] = [];
const OriginalImage = window.Image;

beforeEach(() => {
  created = [];
  image.mockReset();
  URL.createObjectURL = vi.fn(() => "blob:x");
  URL.revokeObjectURL = vi.fn();
  // @ts-expect-error test double
  window.Image = class { onload: (() => void) | null = null; src = ""; constructor() { created.push(this as unknown as HTMLImageElement); } };
});
afterEach(() => { window.Image = OriginalImage; });

describe("useCanvasImage", () => {
  it("returns the decoded image once an asset loads", async () => {
    image.mockResolvedValue(new Blob(["x"]));
    const { result } = renderHook(() => useCanvasImage({ asset_ref: "upl_1" }, "occ"));
    expect(result.current).toBeNull();
    await waitFor(() => expect(created.length).toBe(1));
    created[0].onload?.(new Event("load"));
    await waitFor(() => expect(result.current).toBe(created[0]));
    expect(image).toHaveBeenCalledWith("occ", "upl_1", expect.any(AbortSignal));
  });

  it("stays null when the request fails", async () => {
    image.mockRejectedValue(new Error("no"));
    const { result } = renderHook(() => useCanvasImage({ asset_ref: "upl_1" }, "occ"));
    await new Promise((r) => setTimeout(r, 10));
    expect(result.current).toBeNull();
    expect(created.length).toBe(0);
  });

  it("aborts and revokes the object URL on unmount", async () => {
    image.mockResolvedValue(new Blob(["x"]));
    const { unmount } = renderHook(() => useCanvasImage({ asset_ref: "upl_1" }, "occ"));
    await waitFor(() => expect(URL.createObjectURL).toHaveBeenCalled());
    const signal = image.mock.calls[0][2] as AbortSignal;
    unmount();
    expect(signal.aborted).toBe(true);
    expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:x");
  });

  it("aborts a pending request on unmount without creating a URL", async () => {
    image.mockReturnValue(new Promise(() => {}));
    const { unmount } = renderHook(() => useCanvasImage({ asset_ref: "upl_1" }, "occ"));
    const signal = image.mock.calls[0][2] as AbortSignal;
    unmount();
    expect(signal.aborted).toBe(true);
    expect(URL.createObjectURL).not.toHaveBeenCalled();
  });
});
