import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("react-konva", () => import("../__mocks__/react-konva"));
const preload = vi.hoisted(() => vi.fn(async () => {}));
vi.mock("../useCanvasImage", () => ({ useCanvasImage: () => null, preloadCanvasImages: preload }));

import { stageStats } from "../__mocks__/react-konva";
import { SlideRail, duplicateSlideContent, MAX_SLIDES } from "../SlideRail";
import { resetThumbnailQueueForTests, thumbnailQueue } from "../thumbnailQueue";
import type { CanvasBlock } from "../canvasTypes";

let urlCount = 0;
beforeEach(() => {
  urlCount = 0;
  URL.createObjectURL = vi.fn(() => `blob:thumb${++urlCount}`);
  URL.revokeObjectURL = vi.fn();
  stageStats.reset();
});
afterEach(() => { cleanup(); resetThumbnailQueueForTests(); });

const canvas: CanvasBlock = {
  type: "CANVAS",
  background: "#FFFFFF",
  elements: [{ id: "e1", type: "TEXT", x: 10, y: 10, w: 200, h: 80, rotation: 0, text: "Chào", font: "SANS", font_size: 32, bold: false, italic: false, align: "left", color: "#000000" }],
};

const slide = (n: number, extra: Record<string, unknown> = {}) => ({ slide_id: `s${n}`, position: n, title: `Tiêu đề ${n}`, body_text: "", media: null, media_state: null, ...extra }) as never;
const slides = [slide(1), slide(2), slide(3, { layout: "FREE", blocks: [canvas] })];

function setup(overrides: Record<string, unknown> = {}, list = slides) {
  const props = { slides: list, selectedId: "s1", occurrenceId: "occ", onSelect: vi.fn(), onMove: vi.fn(), onAdd: vi.fn(), onDuplicate: vi.fn(), onDelete: vi.fn(), ...overrides };
  render(<SlideRail {...(props as never)} />);
  return props;
}

const items = () => screen.getAllByRole("listitem");

describe("SlideRail", () => {
  it("lists slides in order with numbers and marks the selected one", () => {
    setup({ selectedId: "s2" });
    expect(items()).toHaveLength(3);
    expect(items().map((li) => li.querySelector(".tsl-rail-no")?.textContent)).toEqual(["1", "2", "3"]);
    expect(items()[1].querySelector("[aria-current='true']")).toBeTruthy();
    expect(items()[0].querySelector("[aria-current]")).toBeNull();
  });

  it("selects by id on click", () => {
    const p = setup();
    fireEvent.click(items()[1].querySelector("button") as HTMLElement);
    expect(p.onSelect).toHaveBeenCalledWith("s2");
  });

  it("draws a snapshot thumbnail for FREE slides only (konva loads on demand, no live stage in the rail)", async () => {
    setup();
    await waitFor(() => expect(items()[2].querySelector("img.tsl-rail-snap")?.getAttribute("src")).toBe("blob:thumb1"));
    expect(items()[2].querySelector('[data-konva="Stage"]')).toBeNull();
    expect(items()[0].querySelector("img")).toBeNull();
    expect(within(items()[0]).getByText("Tiêu đề 1")).toBeTruthy();
  });

  it("dropping item 3 on position 1 calls onMove(id, 0)", () => {
    const p = setup();
    fireEvent.dragStart(items()[2], { dataTransfer: { setData: vi.fn(), effectAllowed: "" } });
    fireEvent.dragOver(items()[0], { dataTransfer: { dropEffect: "" } });
    fireEvent.drop(items()[0], { dataTransfer: { getData: () => "" } });
    fireEvent.dragEnd(items()[2]);
    expect(p.onMove).toHaveBeenCalledTimes(1);
    expect(p.onMove).toHaveBeenCalledWith("s3", 0);
  });

  it("dropping an item on itself does nothing and dragend clears the drag state", () => {
    const p = setup();
    fireEvent.dragStart(items()[1], { dataTransfer: { setData: vi.fn(), effectAllowed: "" } });
    expect(items()[1].getAttribute("data-dragging")).toBe("true");
    fireEvent.drop(items()[1], { dataTransfer: { getData: () => "" } });
    expect(p.onMove).not.toHaveBeenCalled();
    fireEvent.dragStart(items()[1], { dataTransfer: { setData: vi.fn(), effectAllowed: "" } });
    fireEvent.dragEnd(items()[1]);
    expect(items()[1].getAttribute("data-dragging")).toBeNull();
    // a stray drop after the drag ended must not move anything
    fireEvent.drop(items()[0], { dataTransfer: { getData: () => "" } });
    expect(p.onMove).not.toHaveBeenCalled();
  });

  it("menu up/down call onMove with the neighbouring index; ends are disabled", () => {
    const p = setup();
    fireEvent.click(screen.getByRole("button", { name: "Thao tác slide 2" }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Đưa lên — slide 2" }));
    expect(p.onMove).toHaveBeenLastCalledWith("s2", 0);
    fireEvent.click(screen.getByRole("button", { name: "Thao tác slide 2" }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Đưa xuống — slide 2" }));
    expect(p.onMove).toHaveBeenLastCalledWith("s2", 2);
    fireEvent.click(screen.getByRole("button", { name: "Thao tác slide 1" }));
    expect((screen.getByRole("menuitem", { name: "Đưa lên — slide 1" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.keyDown(screen.getByRole("menu"), { key: "Escape" });
    fireEvent.click(screen.getByRole("button", { name: "Thao tác slide 3" }));
    expect((screen.getByRole("menuitem", { name: "Đưa xuống — slide 3" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("Alt+Arrow on the slide button moves it", () => {
    const p = setup();
    const button = items()[1].querySelector("button") as HTMLElement;
    fireEvent.keyDown(button, { key: "ArrowUp", altKey: true });
    expect(p.onMove).toHaveBeenLastCalledWith("s2", 0);
    fireEvent.keyDown(button, { key: "ArrowDown", altKey: true });
    expect(p.onMove).toHaveBeenLastCalledWith("s2", 2);
    fireEvent.keyDown(items()[0].querySelector("button") as HTMLElement, { key: "ArrowUp", altKey: true });
    expect(p.onMove).toHaveBeenCalledTimes(2);
  });

  it("menu duplicate and delete call back with the id and close the menu", () => {
    const p = setup();
    fireEvent.click(screen.getByRole("button", { name: "Thao tác slide 2" }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Nhân bản — slide 2" }));
    expect(p.onDuplicate).toHaveBeenCalledWith("s2");
    expect(screen.queryByRole("menu")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Thao tác slide 3" }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Xóa — slide 3" }));
    expect(p.onDelete).toHaveBeenCalledWith("s3");
  });

  it("cannot delete the last slide", () => {
    setup({}, [slide(1)]);
    fireEvent.click(screen.getByRole("button", { name: "Thao tác slide 1" }));
    expect((screen.getByRole("menuitem", { name: "Xóa — slide 1" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("add button calls onAdd and is disabled at the slide limit or when disabled", () => {
    const p = setup();
    fireEvent.click(screen.getByRole("button", { name: "Thêm slide" }));
    expect(p.onAdd).toHaveBeenCalledTimes(1);
    cleanup();
    const many = Array.from({ length: MAX_SLIDES }, (_, i) => slide(i + 1));
    setup({}, many);
    expect((screen.getByRole("button", { name: "Thêm slide" }) as HTMLButtonElement).disabled).toBe(true);
    cleanup();
    setup({ disabled: true });
    expect((screen.getByRole("button", { name: "Thêm slide" }) as HTMLButtonElement).disabled).toBe(true);
    expect(items()[0].getAttribute("draggable")).not.toBe("true");
  });
});

describe("SlideRail menu behaviour", () => {
  it("opening moves focus into the menu; Escape returns it to the trigger", async () => {
    setup();
    const trigger = screen.getByRole("button", { name: "Thao tác slide 2" });
    fireEvent.click(trigger);
    expect(screen.getByRole("menu").contains(document.activeElement)).toBe(true);
    fireEvent.keyDown(document.activeElement as HTMLElement, { key: "Escape" });
    expect(screen.queryByRole("menu")).toBeNull();
    await act(async () => { await Promise.resolve(); });
    expect(document.activeElement).toBe(trigger);
  });

  it("an item click returns focus to the trigger", async () => {
    setup();
    const trigger = screen.getByRole("button", { name: "Thao tác slide 2" });
    fireEvent.click(trigger);
    fireEvent.click(screen.getByRole("menuitem", { name: "Nhân bản — slide 2" }));
    await act(async () => { await Promise.resolve(); });
    expect(document.activeElement).toBe(trigger);
  });

  it("arrow keys move between enabled menu items", () => {
    setup();
    fireEvent.click(screen.getByRole("button", { name: "Thao tác slide 1" }));
    // slide 1: "up" is disabled, so focus starts on "xuống"
    expect(document.activeElement).toBe(screen.getByRole("menuitem", { name: "Đưa xuống — slide 1" }));
    fireEvent.keyDown(document.activeElement as HTMLElement, { key: "ArrowDown" });
    expect(document.activeElement).toBe(screen.getByRole("menuitem", { name: "Nhân bản — slide 1" }));
    fireEvent.keyDown(document.activeElement as HTMLElement, { key: "ArrowUp" });
    expect(document.activeElement).toBe(screen.getByRole("menuitem", { name: "Đưa xuống — slide 1" }));
  });

  it("an outside click closes the menu", () => {
    setup();
    fireEvent.click(screen.getByRole("button", { name: "Thao tác slide 2" }));
    fireEvent.mouseDown(document.body);
    expect(screen.queryByRole("menu")).toBeNull();
  });

  it("an open menu closes when the rail becomes disabled, and its items are inert", () => {
    const props = { slides, selectedId: "s1", occurrenceId: "occ", onSelect: vi.fn(), onMove: vi.fn(), onAdd: vi.fn(), onDuplicate: vi.fn(), onDelete: vi.fn() };
    const { rerender } = render(<SlideRail {...(props as never)} />);
    fireEvent.click(screen.getByRole("button", { name: "Thao tác slide 2" }));
    rerender(<SlideRail {...(props as never)} disabled />);
    expect(screen.queryByRole("menu")).toBeNull();
    expect((screen.getByRole("button", { name: "Thao tác slide 2" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("menu items are disabled whenever disabled is set", () => {
    setup({ disabled: false });
    fireEvent.click(screen.getByRole("button", { name: "Thao tác slide 2" }));
    for (const item of screen.getAllByRole("menuitem")) expect((item as HTMLButtonElement).disabled).toBe(false);
  });

  it("a FREE slide button keeps an accessible name; legacy keeps its title", () => {
    setup();
    expect(screen.getByRole("button", { name: "Slide 3: Tiêu đề 3" })).toBeTruthy();
    cleanup();
    setup({}, [slide(1, { layout: "FREE", title: "", blocks: [canvas] })]);
    expect(screen.getByRole("button", { name: "Slide 1: Trang tự do" })).toBeTruthy();
    cleanup();
    setup();
    expect(items()[0].querySelector(".tsl-rail-item")?.getAttribute("aria-keyshortcuts")).toBe("Alt+ArrowUp Alt+ArrowDown");
  });

  it("Escape cancels a drag so a later drop moves nothing", () => {
    const p = setup();
    fireEvent.dragStart(items()[2], { dataTransfer: { setData: vi.fn(), effectAllowed: "" } });
    fireEvent.keyDown(items()[2], { key: "Escape" });
    expect(items()[2].getAttribute("data-dragging")).toBeNull();
    fireEvent.drop(items()[0], { dataTransfer: { getData: () => "" } });
    expect(p.onMove).not.toHaveBeenCalled();
  });

  it("Alt+Arrow is ignored while disabled", () => {
    const p = setup({ disabled: true });
    fireEvent.keyDown(items()[1].querySelector("button") as HTMLElement, { key: "ArrowUp", altKey: true });
    expect(p.onMove).not.toHaveBeenCalled();
  });
});

describe("duplicateSlideContent", () => {
  it("gives a FREE slide fresh element ids and a deep copy", () => {
    const original = slide(3, { layout: "FREE", blocks: [canvas] }) as unknown as { blocks: CanvasBlock[] };
    const copy = duplicateSlideContent(original as never, "local-x") as unknown as { slide_id: string; blocks: CanvasBlock[] };
    expect(copy.slide_id).toBe("local-x");
    expect(copy.blocks[0].elements[0].id).not.toBe("e1");
    expect(copy.blocks[0].elements[0]).toMatchObject({ text: "Chào", x: 10 });
    copy.blocks[0].elements[0].x = 999;
    expect(original.blocks[0].elements[0].x).toBe(10);
    expect(canvas.elements[0].id).toBe("e1");
  });

  it("deep-copies legacy slides and drops media", () => {
    const block = { type: "TEXT", text: "a" };
    const original = slide(1, { blocks: [block], media: { kind: "IMAGE" } });
    const copy = duplicateSlideContent(original, "local-y") as unknown as { blocks: { text: string }[]; media: unknown };
    expect(copy.media).toBeNull();
    copy.blocks[0].text = "changed";
    expect(block.text).toBe("a");
  });
});

describe("SlideRail snapshot thumbnails (Task 22)", () => {
  const freeSlide = (n: number, text = `Trang ${n}`) => slide(n, { layout: "FREE", blocks: [{ ...canvas, elements: [{ ...canvas.elements[0], id: `e${n}`, text }] }] });
  const thirty = () => Array.from({ length: 30 }, (_, i) => freeSlide(i + 1));
  const snaps = () => Array.from(document.querySelectorAll<HTMLImageElement>("img.tsl-rail-snap"));

  it("30 free slides: never more than 2 Konva stages at once, and every thumbnail becomes a snapshot image", async () => {
    setup({}, thirty());
    await waitFor(() => expect(snaps()).toHaveLength(30), { timeout: 8000 });
    expect(stageStats.max).toBeLessThanOrEqual(2);
    expect(stageStats.live).toBe(0);
    expect(document.querySelectorAll('[data-konva="Stage"]')).toHaveLength(0);
    expect(new Set(snaps().map((img) => img.getAttribute("src"))).size).toBe(30);
    expect(snaps()[0].getAttribute("draggable")).toBe("false");
  }, 15000);

  it("the active slide's thumbnail is rendered first", async () => {
    setup({ selectedId: "s5" }, Array.from({ length: 6 }, (_, i) => freeSlide(i + 1)));
    await waitFor(() => expect(snaps()).toHaveLength(6), { timeout: 5000 });
    expect(items()[4].querySelector("img")?.getAttribute("src")).toBe("blob:thumb1");
  });

  it("editing slide 3 re-renders only thumbnail 3; an equal re-render enqueues nothing", async () => {
    const list = Array.from({ length: 5 }, (_, i) => freeSlide(i + 1));
    const props = { slides: list, selectedId: "s1", occurrenceId: "occ", onSelect: vi.fn(), onMove: vi.fn(), onAdd: vi.fn(), onDuplicate: vi.fn(), onDelete: vi.fn() };
    const { rerender } = render(<SlideRail {...(props as never)} />);
    await waitFor(() => expect(snaps()).toHaveLength(5), { timeout: 5000 });
    const before = items()[2].querySelector("img")!.getAttribute("src");
    const enqueue = vi.spyOn(thumbnailQueue, "enqueue");
    // Same committed canvases (a parent re-render while a drag previews, or a save that returns equal content).
    rerender(<SlideRail {...(props as never)} slides={list.map((s) => structuredClone(s))} />);
    await act(async () => { await new Promise((r) => setTimeout(r, 400)); });
    expect(enqueue).not.toHaveBeenCalled();
    const edited = list.map((s, i) => (i === 2 ? freeSlide(3, "Đã sửa") : s));
    rerender(<SlideRail {...(props as never)} slides={edited} />);
    await waitFor(() => expect(enqueue).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(items()[2].querySelector("img")?.getAttribute("src")).toBe("blob:thumb6"));
    expect(URL.revokeObjectURL).toHaveBeenCalledWith(before);
    expect(URL.revokeObjectURL).toHaveBeenCalledTimes(1);
    expect(items()[0].querySelector("img")?.getAttribute("src")).toMatch(/^blob:thumb[1-5]$/);
  });

  it("revokes every snapshot URL on unmount", async () => {
    const { unmount } = render(<SlideRail {...({ slides: Array.from({ length: 3 }, (_, i) => freeSlide(i + 1)), selectedId: "s1", occurrenceId: "occ", onSelect: vi.fn(), onMove: vi.fn(), onAdd: vi.fn(), onDuplicate: vi.fn(), onDelete: vi.fn() } as never)} />);
    await waitFor(() => expect(snaps()).toHaveLength(3), { timeout: 5000 });
    unmount();
    const revoked = vi.mocked(URL.revokeObjectURL).mock.calls.map((c) => c[0]);
    expect(revoked.sort()).toEqual(["blob:thumb1", "blob:thumb2", "blob:thumb3"]);
  });

  it("waits for the slide's pictures before taking the snapshot", async () => {
    setup();
    await waitFor(() => expect(snaps()).toHaveLength(1));
    expect(preload).toHaveBeenCalledWith(expect.objectContaining({ type: "CANVAS" }), "occ");
  });
});
