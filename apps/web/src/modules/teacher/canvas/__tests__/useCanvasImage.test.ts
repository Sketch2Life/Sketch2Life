import { renderHook, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const image = vi.fn();
const photoUrl = vi.fn();
vi.mock("../../../../shared/api/teacherPresentationApi", () => ({ teacherPresentationApi: { image: (...a: unknown[]) => image(...a) } }));
vi.mock("../../../../shared/guides/guideApi", () => ({ guideApi: { photoUrl: (...a: unknown[]) => photoUrl(...a) } }));

import { MAX_IMAGE_SIDE, clearCanvasImageCache, loadCanvasImage, useCanvasImage } from "../useCanvasImage";

import { rememberCanvasUpload } from "../canvasUploadCache";

type FakeImage = { onload: (() => void) | null; onerror: (() => void) | null; src: string; naturalWidth: number; naturalHeight: number };
let created: FakeImage[] = [];
const OriginalImage = window.Image;
let size = { w: 800, h: 600 };

beforeEach(() => {
  created = [];
  size = { w: 800, h: 600 };
  image.mockReset();
  photoUrl.mockReset();
  let n = 0;
  URL.createObjectURL = vi.fn(() => `blob:x${++n}`);
  URL.revokeObjectURL = vi.fn();
  // @ts-expect-error test double
  window.Image = class {
    onload: (() => void) | null = null; onerror: (() => void) | null = null; naturalWidth = size.w; naturalHeight = size.h;
    private value = "";
    get src() { return this.value; }
    set src(v: string) { this.value = v; queueMicrotask(() => this.onload?.()); }
    constructor() { created.push(this as unknown as FakeImage); }
  };
});
afterEach(() => { clearCanvasImageCache(); window.Image = OriginalImage; vi.unstubAllGlobals(); });

describe("useCanvasImage", () => {
  it("draws an uploaded draft file before any saved revision references it", async () => {
    const file = new Blob(["draft"], { type: "image/png" });
    rememberCanvasUpload("occ", "upl_draft", file);
    const { result } = renderHook(() => useCanvasImage({ asset_ref: "upl_draft" }, "occ"));
    await waitFor(() => expect(result.current).toBe(created[0]));
    expect(image).not.toHaveBeenCalled();
    expect(URL.createObjectURL).toHaveBeenCalledWith(file);
  });
  it("returns the decoded image once an asset loads", async () => {
    image.mockResolvedValue(new Blob(["x"]));
    const { result } = renderHook(() => useCanvasImage({ asset_ref: "upl_1" }, "occ"));
    expect(result.current).toBeNull();
    await waitFor(() => expect(result.current).toBe(created[0]));
    expect(image).toHaveBeenCalledWith("occ", "upl_1");
  });

  it("stays null when the request fails, and a later mount tries again", async () => {
    image.mockRejectedValueOnce(new Error("no"));
    const { result, unmount } = renderHook(() => useCanvasImage({ asset_ref: "upl_1" }, "occ"));
    await new Promise((r) => setTimeout(r, 10));
    expect(result.current).toBeNull();
    expect(created.length).toBe(0);
    unmount();
    image.mockResolvedValue(new Blob(["x"]));
    const again = renderHook(() => useCanvasImage({ asset_ref: "upl_1" }, "occ"));
    await waitFor(() => expect(again.result.current).not.toBeNull());
    expect(image).toHaveBeenCalledTimes(2);
  });

  it("two consumers of the same asset share one network load and one decode", async () => {
    image.mockResolvedValue(new Blob(["x"]));
    const a = renderHook(() => useCanvasImage({ asset_ref: "upl_1" }, "occ"));
    const b = renderHook(() => useCanvasImage({ asset_ref: "upl_1" }, "occ"));
    await waitFor(() => expect(a.result.current).not.toBeNull());
    await waitFor(() => expect(b.result.current).toBe(a.result.current));
    expect(image).toHaveBeenCalledTimes(1);
    expect(created).toHaveLength(1);
  });

  it("two consumers of the same guide photo share one load", async () => {
    photoUrl.mockResolvedValue("blob:photo");
    const a = renderHook(() => useCanvasImage({ photo_id: "p1" }, "occ"));
    const b = renderHook(() => useCanvasImage({ photo_id: "p1" }, "other-occ"));
    await waitFor(() => expect(b.result.current).not.toBeNull());
    expect(a.result.current).toBe(b.result.current);
    expect(photoUrl).toHaveBeenCalledTimes(1);
  });

  it("a later mount of a loaded picture has it on its first render (no blank frame)", async () => {
    image.mockResolvedValue(new Blob(["x"]));
    await loadCanvasImage({ asset_ref: "upl_1" }, "occ");
    const first: unknown[] = [];
    renderHook(() => { const value = useCanvasImage({ asset_ref: "upl_1" }, "occ"); first.push(value); return value; });
    expect(first[0]).toBe(created[0]);
  });

  it("unmounting one consumer does not cancel a load another consumer waits for", async () => {
    let resolve: (b: Blob) => void = () => {};
    image.mockReturnValue(new Promise<Blob>((r) => { resolve = r; }));
    const a = renderHook(() => useCanvasImage({ asset_ref: "upl_1" }, "occ"));
    const b = renderHook(() => useCanvasImage({ asset_ref: "upl_1" }, "occ"));
    a.unmount();
    resolve(new Blob(["x"]));
    await waitFor(() => expect(b.result.current).not.toBeNull());
    expect(URL.revokeObjectURL).not.toHaveBeenCalled();
  });

  it("clearing the cache revokes the object URLs it made", async () => {
    image.mockResolvedValue(new Blob(["x"]));
    await loadCanvasImage({ asset_ref: "upl_1" }, "occ");
    clearCanvasImageCache();
    expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:x1");
  });

  it(`draws a large upload at most ${2048} px on the long side when createImageBitmap is available`, async () => {
    expect(MAX_IMAGE_SIDE).toBe(2048);
    size = { w: 4096, h: 3072 };
    const bitmap = { width: 2048, height: 1536, close: vi.fn() };
    const create = vi.fn(async () => bitmap);
    vi.stubGlobal("createImageBitmap", create);
    image.mockResolvedValue(new Blob(["x"]));
    const picture = await loadCanvasImage({ asset_ref: "big" }, "occ");
    expect(picture).toBe(bitmap);
    expect(create).toHaveBeenCalledWith(created[0], expect.objectContaining({ resizeWidth: 2048, resizeHeight: 1536 }));
  });

  it("keeps a large image as is without createImageBitmap, and never resizes a small one", async () => {
    vi.stubGlobal("createImageBitmap", undefined);
    size = { w: 4096, h: 3072 };
    image.mockResolvedValue(new Blob(["x"]));
    expect(await loadCanvasImage({ asset_ref: "big" }, "occ")).toBe(created[0]);
    const create = vi.fn();
    vi.stubGlobal("createImageBitmap", create);
    size = { w: 1000, h: 500 };
    expect(await loadCanvasImage({ asset_ref: "small" }, "occ")).toBe(created[1]);
    expect(create).not.toHaveBeenCalled();
  });
});
