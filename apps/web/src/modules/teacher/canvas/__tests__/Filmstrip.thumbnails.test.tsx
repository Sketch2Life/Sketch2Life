import { act, cleanup, render, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("react-konva", () => import("../__mocks__/react-konva"));
vi.mock("../useCanvasImage", () => ({ useCanvasImage: () => null, preloadCanvasImages: vi.fn(async () => {}) }));
vi.mock("../thumbnailRender", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../thumbnailRender")>();
  return { renderSnapshot: vi.fn(actual.renderSnapshot) };
});

import { stageStats } from "../__mocks__/react-konva";
import { Filmstrip, type FilmstripProps } from "../Filmstrip";
import { renderSnapshot } from "../thumbnailRender";
import { resetThumbnailQueueForTests, thumbnailQueue } from "../thumbnailQueue";
import type { CanvasBlock } from "../canvasTypes";

const render_ = vi.mocked(renderSnapshot);
let actualImpl: typeof renderSnapshot;
let urlCount = 0;
beforeEach(async () => {
  urlCount = 0;
  URL.createObjectURL = vi.fn(() => `blob:t${++urlCount}`);
  URL.revokeObjectURL = vi.fn();
  stageStats.reset();
  actualImpl ??= (await vi.importActual<typeof import("../thumbnailRender")>("../thumbnailRender")).renderSnapshot;
  render_.mockReset();
  render_.mockImplementation(actualImpl);
});
afterEach(() => { cleanup(); resetThumbnailQueueForTests(); vi.restoreAllMocks(); });

const canvas: CanvasBlock = {
  type: "CANVAS",
  background: "#FFFFFF",
  elements: [{ id: "e1", type: "TEXT", x: 10, y: 10, w: 200, h: 80, rotation: 0, text: "Chào", font: "SANS", font_size: 32, bold: false, italic: false, align: "left", color: "#000000" }],
};
type S = FilmstripProps["slides"][number];
const free = (n: number, text = `Trang ${n}`): S => ({ slide_id: `s${n}`, position: n, title: `T${n}`, body_text: "", media: null, media_state: null, layout: "FREE", blocks: [{ ...canvas, elements: [{ ...canvas.elements[0], id: `e${n}`, text }] }] }) as S;
const block = (n: number): S => ({ slide_id: `s${n}`, position: n, title: `B${n}`, body_text: "", media: null, media_state: null }) as S;
const props = (slides: S[], selectedId = "s1"): FilmstripProps => ({ slides, selectedId, occurrenceId: "occ", onSelect: vi.fn(), onAdd: vi.fn(), onDuplicate: vi.fn(), onDelete: vi.fn(), onMove: vi.fn(), onRename: vi.fn() });
const snaps = () => Array.from(document.querySelectorAll<HTMLImageElement>('[data-testid="editor-thumbnail"]'));
const tileOf = (id: string) => document.querySelector(`[data-slide="${id}"]`)!;
const srcOf = (id: string) => tileOf(id).querySelector("img")?.getAttribute("src") ?? null;

describe("Filmstrip snapshot thumbnails", () => {
  it("30 FREE slides: never more than 2 live Konva stages, none left in the DOM, every snapshot distinct", async () => {
    render(<Filmstrip {...props(Array.from({ length: 30 }, (_, i) => free(i + 1)))} />);
    await waitFor(() => expect(snaps()).toHaveLength(30), { timeout: 8000 });
    expect(stageStats.max).toBeLessThanOrEqual(2);
    expect(stageStats.live).toBe(0);
    expect(document.querySelectorAll('[data-konva="Stage"]')).toHaveLength(0);
    expect(new Set(snaps().map((i) => i.getAttribute("src"))).size).toBe(30);
    expect(snaps()[0].getAttribute("draggable")).toBe("false");
  }, 15000);

  it("peak concurrent snapshot renders stays at the queue's limit of one", async () => {
    let inFlight = 0;
    let peak = 0;
    render_.mockImplementation(async (...args) => {
      inFlight += 1; peak = Math.max(peak, inFlight);
      try { await new Promise((r) => setTimeout(r, 2)); return await actualImpl(...args); } finally { inFlight -= 1; }
    });
    render(<Filmstrip {...props(Array.from({ length: 30 }, (_, i) => free(i + 1)))} />);
    await waitFor(() => expect(snaps()).toHaveLength(30), { timeout: 8000 });
    expect(render_).toHaveBeenCalledTimes(30);
    expect(peak).toBe(1);
  }, 15000);

  it("renders the selected slide's thumbnail first", async () => {
    render(<Filmstrip {...props(Array.from({ length: 6 }, (_, i) => free(i + 1)), "s5")} />);
    await waitFor(() => expect(snaps()).toHaveLength(6), { timeout: 5000 });
    expect(srcOf("s5")).toBe("blob:t1");
  });

  it("draws block slides too, as they will look once freed", async () => {
    render(<Filmstrip {...props([block(1), free(2), block(3), free(4)], "s2")} />);
    await waitFor(() => expect(snaps()).toHaveLength(4));
    expect(render_).toHaveBeenCalledTimes(4);
  });

  it("a failing render keeps the colour placeholder and the next thumbnail still renders", async () => {
    render_.mockImplementationOnce(async () => { throw new Error("boom"); });
    render(<Filmstrip {...props([free(1), free(2), free(3)], "s1")} />);
    await waitFor(() => expect(snaps()).toHaveLength(2));
    expect(render_).toHaveBeenCalledTimes(3);
    expect(tileOf("s1").querySelector("img")).toBeNull();
    expect(tileOf("s1").querySelector('[data-testid="editor-thumbnail-fill"]')).toBeTruthy();
    expect(tileOf("s2").querySelector("img")).toBeTruthy();
    expect(tileOf("s3").querySelector("img")).toBeTruthy();
  });

  it("a render that yields no image keeps the placeholder", async () => {
    render_.mockImplementationOnce(async () => null);
    render(<Filmstrip {...props([free(1), free(2)], "s1")} />);
    await waitFor(() => expect(srcOf("s2")).not.toBeNull());
    expect(tileOf("s1").querySelector("img")).toBeNull();
    expect(URL.createObjectURL).toHaveBeenCalledTimes(1);
  });

  it("editing slide 3 re-renders only thumbnail 3 (debounced); equal content re-renders nothing", async () => {
    const list = Array.from({ length: 5 }, (_, i) => free(i + 1));
    const p = props(list);
    const { rerender } = render(<Filmstrip {...p} />);
    await waitFor(() => expect(snaps()).toHaveLength(5), { timeout: 5000 });
    const before = srcOf("s3")!;
    const others = ["s1", "s2", "s4", "s5"].map(srcOf);
    const enqueue = vi.spyOn(thumbnailQueue, "enqueue");
    render_.mockClear();

    rerender(<Filmstrip {...p} slides={list.map((s) => structuredClone(s))} />);
    await act(async () => { await new Promise((r) => setTimeout(r, 400)); });
    expect(enqueue).not.toHaveBeenCalled();

    rerender(<Filmstrip {...p} slides={list.map((s, i) => (i === 2 ? free(3, "Đã sửa") : s))} />);
    expect(enqueue).not.toHaveBeenCalled(); // debounce: nothing before the burst ends
    await waitFor(() => expect(enqueue).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(srcOf("s3")).not.toBe(before));
    expect(render_).toHaveBeenCalledTimes(1);
    expect(render_.mock.calls[0][0].elements[0]).toMatchObject({ text: "Đã sửa" });
    expect(["s1", "s2", "s4", "s5"].map(srcOf)).toEqual(others);
  });

  it("a burst of edits renders once, with the last content", async () => {
    const p = props([free(1), free(2)], "s2");
    const { rerender } = render(<Filmstrip {...p} />);
    await waitFor(() => expect(snaps()).toHaveLength(2));
    render_.mockClear();
    for (const t of ["a", "ab", "abc"]) {
      rerender(<Filmstrip {...p} slides={[free(1), free(2, t)]} />);
      await act(async () => { await new Promise((r) => setTimeout(r, 30)); });
    }
    await waitFor(() => expect(render_).toHaveBeenCalled());
    await act(async () => { await new Promise((r) => setTimeout(r, 400)); });
    expect(render_).toHaveBeenCalledTimes(1);
    expect(render_.mock.calls[0][0].elements[0]).toMatchObject({ text: "abc" });
  });

  it("revokes the replaced object URL, and every remaining one on unmount", async () => {
    const list = [free(1), free(2), free(3)];
    const p = props(list);
    const { rerender, unmount } = render(<Filmstrip {...p} />);
    await waitFor(() => expect(snaps()).toHaveLength(3));
    const old = srcOf("s2")!;
    rerender(<Filmstrip {...p} slides={[list[0], free(2, "mới"), list[2]]} />);
    await waitFor(() => expect(srcOf("s2")).not.toBe(old));
    expect(URL.revokeObjectURL).toHaveBeenCalledTimes(1);
    expect(URL.revokeObjectURL).toHaveBeenCalledWith(old);
    unmount();
    const revoked = vi.mocked(URL.revokeObjectURL).mock.calls.map((c) => c[0]).sort();
    expect(revoked).toEqual([old, "blob:t1", "blob:t3", "blob:t4"].sort());
  });

  it("a snapshot that resolves after unmount creates no object URL", async () => {
    const p = props([free(1)]);
    let release!: () => void;
    render_.mockImplementationOnce(async () => { await new Promise<void>((r) => { release = r; }); return new Blob(["x"]); });
    const { rerender, unmount } = render(<Filmstrip {...p} />);
    await waitFor(() => expect(render_).toHaveBeenCalledTimes(1));
    unmount();
    release();
    await act(async () => { await new Promise((r) => setTimeout(r, 50)); });
    expect(URL.createObjectURL).not.toHaveBeenCalled();
    void rerender;
  });
});
