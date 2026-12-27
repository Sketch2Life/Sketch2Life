import { act, cleanup, renderHook, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { useImageIntake } from "../useImageIntake";
import { teacherPresentationApi } from "../../../../shared/api/teacherPresentationApi";

vi.mock("react-konva", () => { throw new Error("Image intake must stay independent of Konva"); });
const sizes = vi.hoisted(() => ({ byName: {} as Record<string, { w: number; h: number }> }));
vi.mock("../ImagePicker", async (original) => ({
  ...await original<typeof import("../ImagePicker")>(),
  readAspect: vi.fn(async (file: File, onSize?: (size: { w: number; h: number }) => void) => {
    const size = sizes.byName[file.name];
    if (size) onSize?.(size);
    return size ? size.w / size.h : 2;
  }),
}));
afterEach(() => { cleanup(); vi.restoreAllMocks(); sizes.byName = {}; });

it("validates and uploads files independently, then appends successes in one ordered batch", async () => {
  const upload = vi.spyOn(teacherPresentationApi, "uploadImage").mockImplementation(async (file, _id, _keys, progress) => {
    progress?.(1, 2);
    if (file.name === "error.png") throw new Error("offline");
    return `upl_${file.name}`;
  });
  const onImportImages = vi.fn((images: unknown[]) => images.length);
  const { result } = renderHook(() => useImageIntake({
    occurrenceId: "occ", slideId: "s", freeSlots: 10, onImportImages, toStage: () => null,
  }));
  const files = ["a.png", "b.png", "bad.pdf", "error.png", "c.png", "d.png"].map((name) =>
    new File(["test"], name, { type: name.endsWith("pdf") ? "application/pdf" : "image/png" }));
  files.push(new File([new Uint8Array(25 * 1024 * 1024)], "large.png", { type: "image/png" }));
  act(() => result.current.ingest(files, { x: 640, y: 360 }, "drop"));
  await waitFor(() => expect(onImportImages).toHaveBeenCalledTimes(1));
  expect(upload).toHaveBeenCalledTimes(5);
  expect(onImportImages.mock.calls[0][0]).toHaveLength(4);
  expect(result.current.items.filter(({ state }) => state === "error").map(({ name }) => name)).toEqual(["bad.pdf", "error.png", "large.png"]);
});

const png = (name: string) => new File(["test"], name, { type: "image/png" });
const setup = (freeSlots = 10, extra: Partial<Parameters<typeof useImageIntake>[0]> = {}) => {
  const onImportImages = vi.fn((images: unknown[]) => images.length);
  const onNotice = vi.fn();
  const hook = renderHook(() => useImageIntake({ occurrenceId: "occ", slideId: "s", freeSlots, onImportImages, onNotice, toStage: () => null, ...extra }));
  return { ...hook, onImportImages, onNotice };
};

it("shows two files at different progress values at the same time", async () => {
  const callbacks = new Map<string, (done: number, total: number) => void>();
  const finish = new Map<string, (asset: string) => void>();
  vi.spyOn(teacherPresentationApi, "uploadImage").mockImplementation((file, _id, _keys, progress) => new Promise<string>((resolve) => {
    callbacks.set(file.name, progress!);
    finish.set(file.name, resolve);
  }));
  const { result, onImportImages } = setup();
  act(() => result.current.ingest([png("a.png"), png("b.png")], null, "drop"));
  await waitFor(() => expect(callbacks.size).toBe(2));
  act(() => { callbacks.get("a.png")!(1, 4); callbacks.get("b.png")!(3, 4); });
  const progress = Object.fromEntries(result.current.items.map(({ name, progress: value }) => [name, value]));
  expect(progress).toEqual({ "a.png": 25, "b.png": 75 });
  expect(result.current.items.every(({ state }) => state === "uploading")).toBe(true);
  await act(async () => { finish.get("a.png")!("upl_a"); finish.get("b.png")!("upl_b"); });
  await waitFor(() => expect(onImportImages).toHaveBeenCalledTimes(1));
  expect(result.current.items.map(({ state }) => state)).toEqual(["done", "done"]);
});

it("retries only the failed file and reuses its idempotency keys", async () => {
  let failOnce = true;
  const upload = vi.spyOn(teacherPresentationApi, "uploadImage").mockImplementation(async (file) => {
    if (file.name === "bad.png" && failOnce) { failOnce = false; throw new Error("offline"); }
    return `upl_${file.name}`;
  });
  const { result, onImportImages } = setup();
  act(() => result.current.ingest([png("good.png"), png("bad.png")], null, "drop"));
  await waitFor(() => expect(onImportImages).toHaveBeenCalledTimes(1));
  expect(upload).toHaveBeenCalledTimes(2);
  const failed = result.current.items.find(({ name }) => name === "bad.png")!;
  expect(failed).toMatchObject({ state: "error", retryable: true });
  expect(failed.message).toContain("bad.png");
  const firstKeys = upload.mock.calls.find(([file]) => file.name === "bad.png")![2];
  act(() => result.current.retry(failed.id));
  await waitFor(() => expect(onImportImages).toHaveBeenCalledTimes(2));
  expect(upload).toHaveBeenCalledTimes(3);
  const last = upload.mock.calls[2];
  expect(last[0].name).toBe("bad.png");
  expect(last[2]).toEqual(firstKeys);
  expect(onImportImages.mock.calls[1][0]).toHaveLength(1);
  expect(result.current.items.find(({ name }) => name === "good.png")!.state).toBe("done");
  expect(result.current.items.find(({ name }) => name === "bad.png")!.state).toBe("done");
});

it("caps a batch by free slots (58 elements + 5 images adds 2) and names the three left over", async () => {
  const upload = vi.spyOn(teacherPresentationApi, "uploadImage").mockImplementation(async (file) => `upl_${file.name}`);
  const { result, onImportImages, onNotice } = setup(2);
  act(() => result.current.ingest(["a", "b", "c", "d", "e"].map((name) => png(`${name}.png`)), null, "drop"));
  await waitFor(() => expect(onImportImages).toHaveBeenCalledTimes(1));
  expect(upload).toHaveBeenCalledTimes(2);
  expect(onImportImages.mock.calls[0][0]).toHaveLength(2);
  const last = onNotice.mock.calls.at(-1)![0] as string;
  for (const name of ["c.png", "d.png", "e.png"]) expect(last).toContain(name);
  expect(last).not.toContain("a.png");
  expect(result.current.items.filter(({ state }) => state === "error")).toHaveLength(3);
});

it("cascades images +24px from the drop point, scales to at most 60% of the stage and never upscales", async () => {
  sizes.byName = { "small.png": { w: 400, h: 200 }, "huge.png": { w: 4000, h: 3000 }, "wide.png": { w: 2000, h: 500 } };
  vi.spyOn(teacherPresentationApi, "uploadImage").mockImplementation(async (file) => `upl_${file.name}`);
  const { result, onImportImages } = setup();
  act(() => result.current.ingest([png("small.png"), png("huge.png"), png("wide.png")], { x: 640, y: 360 }, "drop"));
  await waitFor(() => expect(onImportImages).toHaveBeenCalledTimes(1));
  const [small, huge, wide] = onImportImages.mock.calls[0][0] as { x: number; y: number; w: number; h: number }[];
  expect([small.w, small.h]).toEqual([400, 200]);            // never upscaled
  expect(huge.w).toBeCloseTo(576); expect(huge.h).toBeCloseTo(432);   // 60% of 720
  expect(wide.w).toBeCloseTo(768); expect(wide.h).toBeCloseTo(192);   // 60% of 1280
  expect(small.x).toBeCloseTo(640 - 200); expect(small.y).toBeCloseTo(360 - 100);
  expect(huge.x).toBeCloseTo(640 - 288 + 24); expect(huge.y).toBeCloseTo(360 - 216 + 24);
  expect(wide.x).toBeCloseTo(640 - 384 + 48); expect(wide.y).toBeCloseTo(360 - 96 + 48);
});

it("pasted images are renamed anh-da-dan.<ext> with the alt text Ảnh đã dán", async () => {
  vi.spyOn(teacherPresentationApi, "uploadImage").mockImplementation(async (file) => `upl_${file.name}`);
  const { result, onImportImages } = setup();
  act(() => result.current.ingest([new File(["x"], "image.png", { type: "image/png" })], null, "paste"));
  await waitFor(() => expect(onImportImages).toHaveBeenCalledTimes(1));
  expect(result.current.items[0].name).toBe("anh-da-dan.png");
  expect(onImportImages.mock.calls[0][0][0]).toMatchObject({ alt_text: "Ảnh đã dán" });
});

it("an offline upload leaves an error row with Thử lại, never a half-finished row", async () => {
  vi.spyOn(teacherPresentationApi, "uploadImage").mockRejectedValue(new Error("offline"));
  const { result, onImportImages } = setup();
  act(() => result.current.ingest([png("a.png")], null, "drop"));
  await waitFor(() => expect(result.current.items[0].state).toBe("error"));
  expect(result.current.items[0]).toMatchObject({ retryable: true });
  expect(result.current.items.some(({ state }) => state === "queued" || state === "uploading")).toBe(false);
  expect(onImportImages).not.toHaveBeenCalled();
});

it("keeps a thumbnail for each accepted file so the row can show it", async () => {
  vi.spyOn(teacherPresentationApi, "uploadImage").mockImplementation(async (file) => `upl_${file.name}`);
  const created = vi.fn((file: Blob) => `blob:${(file as File).name}`);
  const revoked = vi.fn();
  vi.stubGlobal("URL", Object.assign(URL, { createObjectURL: created, revokeObjectURL: revoked }));
  const { result, onImportImages } = setup();
  act(() => result.current.ingest([png("a.png")], null, "drop"));
  await waitFor(() => expect(onImportImages).toHaveBeenCalledTimes(1));
  expect(result.current.items[0].thumbnail).toBe("blob:a.png");
  act(() => result.current.dismiss(result.current.items[0].id));
  expect(revoked).toHaveBeenCalledWith("blob:a.png");
  vi.unstubAllGlobals();
});
