import { cleanup, createEvent, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("react-konva", () => import("../__mocks__/react-konva"));
vi.mock("../useCanvasImage", () => ({ useCanvasImage: () => null, preloadCanvasImages: vi.fn(async () => {}) }));

import { stageStats } from "../__mocks__/react-konva";
import { Filmstrip } from "../Filmstrip";
import { MAX_SLIDES } from "../SlideRail";
import { resetThumbnailQueueForTests } from "../thumbnailQueue";
import type { CanvasBlock } from "../canvasTypes";

let urlCount = 0;
beforeEach(() => {
  urlCount = 0;
  URL.createObjectURL = vi.fn(() => `blob:strip${++urlCount}`);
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
const free = (n: number) => slide(n, { layout: "FREE", blocks: [canvas], title: n === 3 ? "" : `Trang ${n}` });
const deck = [slide(1), free(2), free(3), slide(4)];

function setup(overrides: Record<string, unknown> = {}, list = deck) {
  const props = { slides: list, selectedId: "s2", occurrenceId: "occ", onSelect: vi.fn(), onAdd: vi.fn(), onDuplicate: vi.fn(), onDelete: vi.fn(), onMove: vi.fn(), ...overrides };
  const view = render(<Filmstrip {...(props as never)} />);
  return { props, ...view };
}
const strip = () => screen.getByRole("complementary", { name: "Danh sách slide" });
const tiles = () => within(strip()).getAllByRole("button", { name: /^Slide \d+:/ });

describe("Filmstrip", () => {
  it("filmstrip lists block and free slides and selecting one calls onSelect", () => {
    const { props } = setup();
    expect(tiles().map((tile) => tile.getAttribute("aria-label"))).toEqual(["Slide 1: Tiêu đề 1", "Slide 2: Trang 2", "Slide 3: Trang tự do", "Slide 4: Tiêu đề 4"]);
    expect(tiles().map((tile) => tile.querySelector(".fst-no")?.textContent)).toEqual(["1", "2", "3", "4"]);
    expect(tiles()[1].getAttribute("aria-current")).toBe("true");
    expect(tiles().filter((tile) => tile.hasAttribute("aria-current"))).toHaveLength(1);
    // Roving focus: only the selected tile is in the tab order.
    expect(tiles().map((tile) => tile.tabIndex)).toEqual([-1, 0, -1, -1]);
    fireEvent.click(tiles()[3]);
    expect(props.onSelect).toHaveBeenCalledWith("s4");
  });

  it("filmstrip + adds after the selected slide", () => {
    const { props } = setup();
    fireEvent.click(within(strip()).getByRole("button", { name: "Thêm slide" }));
    expect(props.onAdd).toHaveBeenCalledWith("s2");
    cleanup();
    const full = setup({}, Array.from({ length: MAX_SLIDES }, (_, i) => slide(i + 1)));
    expect((within(strip()).getByRole("button", { name: "Thêm slide" }) as HTMLButtonElement).disabled).toBe(true);
    expect(full.props.onAdd).not.toHaveBeenCalled();
  });

  it("duplicate and delete via the menu call the callbacks and keep a sensible selection", () => {
    const { props, rerender } = setup();
    fireEvent.click(within(strip()).getByRole("button", { name: "Thao tác slide 3" }));
    const menu = screen.getByRole("menu", { name: "Thao tác slide 3" });
    expect(within(menu).getAllByRole("menuitem").map((item) => item.textContent)).toEqual(["Nhân đôi", "Thêm slide sau", "Xóa"]);
    expect(document.activeElement).toBe(within(menu).getAllByRole("menuitem")[0]);
    fireEvent.click(within(menu).getByRole("menuitem", { name: "Nhân đôi — slide 3" }));
    expect(props.onDuplicate).toHaveBeenCalledWith("s3");
    expect(screen.queryByRole("menu")).toBeNull();

    // Right-click opens the same menu.
    fireEvent.contextMenu(tiles()[1]);
    fireEvent.click(screen.getByRole("menuitem", { name: "Thêm slide sau — slide 2" }));
    expect(props.onAdd).toHaveBeenCalledWith("s2");

    fireEvent.contextMenu(tiles()[1]);
    fireEvent.click(screen.getByRole("menuitem", { name: "Xóa — slide 2" }));
    expect(props.onDelete).toHaveBeenCalledWith("s2");
    // The page drops the slide and selects its neighbour: focus follows the new selection.
    rerender(<Filmstrip {...(props as never)} slides={[slide(1), free(3), slide(4)]} selectedId="s3" />);
    expect(document.activeElement).toBe(screen.getByRole("button", { name: "Slide 2: Trang tự do" }));

    // Escape closes the menu and gives focus back to its button; a single slide cannot be deleted.
    rerender(<Filmstrip {...(props as never)} slides={[slide(1)]} selectedId="s1" />);
    fireEvent.click(within(strip()).getByRole("button", { name: "Thao tác slide 1" }));
    expect((screen.getByRole("menuitem", { name: "Xóa — slide 1" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.keyDown(screen.getByRole("menu"), { key: "Escape" });
    expect(screen.queryByRole("menu")).toBeNull();
  });

  /** Tiles laid out 128px wide with 12px gaps, so the pointer half of a tile can be computed. */
  const layOut = () => within(strip()).getAllByRole("listitem").forEach((li, index) => {
    li.getBoundingClientRect = () => ({ left: index * 140, width: 128, top: 0, height: 72, right: index * 140 + 128, bottom: 72, x: index * 140, y: 0, toJSON: () => ({}) }) as DOMRect;
  });
  /** jsdom has no DragEvent: the pointer position is put on the event by hand. */
  const at = (kind: "dragOver" | "drop", el: Element, clientX: number) => {
    const event = createEvent[kind](el);
    Object.defineProperty(event, "clientX", { value: clientX });
    fireEvent(el, event);
  };
  const drag = (from: number, over: number, side: "left" | "right") => {
    const items = within(strip()).getAllByRole("listitem");
    const clientX = over * 140 + (side === "left" ? 20 : 110);
    fireEvent.dragStart(items[from]);
    at("dragOver", items[over], clientX);
    return { items, drop: () => at("drop", items[over], clientX) };
  };

  it("drag forward onto the right half of a tile lands after it, with the bar on that side", () => {
    const { props } = setup();
    layOut();
    const { items, drop } = drag(0, 2, "right");
    expect(items[2].getAttribute("data-drop")).toBe("after");
    // A forward move: s1 goes after s3, which is index 2 once s1 has left index 0.
    drop();
    expect(props.onMove).toHaveBeenCalledWith("s1", 2);
    expect(items[2].hasAttribute("data-drop")).toBe(false);
  });

  it("drag forward onto the left half lands before the tile (one less once the slide leaves its place)", () => {
    const { props } = setup();
    layOut();
    const { items, drop } = drag(0, 2, "left");
    expect(items[2].getAttribute("data-drop")).toBe("before");
    drop();
    expect(props.onMove).toHaveBeenCalledWith("s1", 1);
  });

  it("drag backward onto the left half of the first tile moves the slide to the start", () => {
    const { props } = setup();
    layOut();
    const { items, drop } = drag(3, 0, "left");
    expect(items[0].getAttribute("data-drop")).toBe("before");
    drop();
    expect(props.onMove).toHaveBeenCalledWith("s4", 0);
  });

  it("drag can drop after the last tile (its right half, or the + tile)", () => {
    const { props } = setup();
    layOut();
    const { items, drop } = drag(0, 3, "right");
    expect(items[3].getAttribute("data-drop")).toBe("after");
    drop();
    expect(props.onMove).toHaveBeenLastCalledWith("s1", 3);
    fireEvent.dragStart(items[1]);
    fireEvent.dragOver(items[4]);
    expect(items[4].getAttribute("data-drop")).toBe("before");
    fireEvent.drop(items[4]);
    expect(props.onMove).toHaveBeenLastCalledWith("s2", 3);
  });

  it("dropping a slide next to itself does nothing and shows no bar", () => {
    const { props } = setup();
    layOut();
    const { items, drop } = drag(1, 1, "right");
    expect(items[1].hasAttribute("data-drop")).toBe(false);
    expect(items[2].hasAttribute("data-drop")).toBe(false);
    drop();
    expect(props.onMove).not.toHaveBeenCalled();
  });

  it("arrow keys move the selection; Alt+arrow moves the slide and keeps it in view and focused", () => {
    const scroll = vi.fn();
    Element.prototype.scrollIntoView = scroll;
    const { props, rerender } = setup();
    fireEvent.keyDown(tiles()[1], { key: "ArrowRight" });
    expect(props.onSelect).toHaveBeenLastCalledWith("s3");
    rerender(<Filmstrip {...(props as never)} selectedId="s3" />);
    expect(document.activeElement).toBe(tiles()[2]);
    fireEvent.keyDown(tiles()[2], { key: "ArrowLeft" });
    expect(props.onSelect).toHaveBeenLastCalledWith("s2");
    fireEvent.keyDown(tiles()[2], { key: "End" });
    expect(props.onSelect).toHaveBeenLastCalledWith("s4");
    fireEvent.keyDown(tiles()[2], { key: "Home" });
    expect(props.onSelect).toHaveBeenLastCalledWith("s1");
    // Alt+arrow moves the slide itself; the moved tile is scrolled into view and keeps focus.
    fireEvent.keyDown(tiles()[2], { key: "ArrowLeft", altKey: true });
    expect(props.onMove).toHaveBeenLastCalledWith("s3", 1);
    scroll.mockClear();
    const moved = [deck[0], deck[2], deck[1], deck[3]];
    rerender(<Filmstrip {...(props as never)} slides={moved} selectedId="s3" />);
    expect(scroll.mock.contexts.at(-1)).toBe(tiles()[1].closest("li"));
    expect(document.activeElement).toBe(tiles()[1]);
    // Nothing left pending: an unrelated re-render does not pull focus back.
    (document.activeElement as HTMLElement).blur();
    rerender(<Filmstrip {...(props as never)} slides={moved} selectedId="s3" disabled={false} />);
    expect(document.activeElement).toBe(document.body);
    delete (Element.prototype as { scrollIntoView?: unknown }).scrollIntoView;
  });

  it("a save in progress makes the strip fully inert: no select, no keys, no menu, no add, no drag", () => {
    const { props } = setup({ disabled: true });
    expect((within(strip()).getByRole("button", { name: "Thêm slide" }) as HTMLButtonElement).disabled).toBe(true);
    expect((within(strip()).getByRole("button", { name: "Thao tác slide 1" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(tiles()[3]);
    fireEvent.keyDown(tiles()[1], { key: "ArrowRight" });
    fireEvent.keyDown(tiles()[1], { key: "ArrowRight", altKey: true });
    fireEvent.contextMenu(tiles()[1]);
    expect(screen.queryByRole("menu")).toBeNull();
    const items = within(strip()).getAllByRole("listitem");
    fireEvent.dragStart(items[0]);
    fireEvent.dragOver(items[2]);
    fireEvent.drop(items[2]);
    expect(props.onSelect).not.toHaveBeenCalled();
    expect(props.onMove).not.toHaveBeenCalled();
  });

  it("the ⋯ menu closes when focus leaves it (Tab out)", () => {
    setup();
    fireEvent.click(within(strip()).getByRole("button", { name: "Thao tác slide 2" }));
    const first = screen.getAllByRole("menuitem")[0];
    fireEvent.blur(first, { relatedTarget: screen.getAllByRole("menuitem")[1] });
    expect(screen.getByRole("menu")).toBeTruthy();
    fireEvent.blur(first, { relatedTarget: tiles()[0] });
    expect(screen.queryByRole("menu")).toBeNull();
  });

  it("can be collapsed to a thin bar and shown again", () => {
    setup();
    fireEvent.click(within(strip()).getByRole("button", { name: "Ẩn danh sách slide" }));
    expect(within(strip()).queryAllByRole("button", { name: /^Slide \d+:/ })).toHaveLength(0);
    expect(within(strip()).getByText("Slide 2 / 4")).toBeTruthy();
    const show = within(strip()).getByRole("button", { name: "Hiện danh sách slide" });
    expect(show.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(show);
    expect(tiles()).toHaveLength(4);
  });

  it("auto-scrolls the selected thumbnail into view", () => {
    const scroll = vi.fn();
    Element.prototype.scrollIntoView = scroll;
    const { props, rerender } = setup();
    scroll.mockClear();
    rerender(<Filmstrip {...(props as never)} selectedId="s4" />);
    expect(scroll).toHaveBeenCalled();
    expect(scroll.mock.contexts.at(-1)).toBe(tiles()[3].closest("li"));
    delete (Element.prototype as { scrollIntoView?: unknown }).scrollIntoView;
  });

  it("filmstrip mounts no live Stage per slide", async () => {
    setup({}, Array.from({ length: 12 }, (_, i) => free(i + 1)));
    await waitFor(() => expect(strip().querySelectorAll("img.fst-snap")).toHaveLength(12));
    expect(strip().querySelector('[data-konva="Stage"]')).toBeNull();
    expect(stageStats.max).toBeLessThanOrEqual(1);
    expect(stageStats.live).toBe(0);
  });

  it("thumbnails render again after collapse and expand (the observer follows the new list)", async () => {
    const observers: { root: Element | null; observed: Element[]; callback: (entries: Partial<IntersectionObserverEntry>[]) => void }[] = [];
    class FakeObserver {
      record: (typeof observers)[number];
      constructor(callback: (entries: Partial<IntersectionObserverEntry>[]) => void, options?: IntersectionObserverInit) {
        this.record = { root: (options?.root as Element) ?? null, observed: [], callback };
        observers.push(this.record);
      }
      observe(el: Element) { this.record.observed.push(el); }
      unobserve() {}
      disconnect() {}
    }
    vi.stubGlobal("IntersectionObserver", FakeObserver);
    try {
      setup({}, Array.from({ length: 6 }, (_, i) => free(i + 1)));
      const firstList = strip().querySelector("ol");
      expect(observers.at(-1)!.root).toBe(firstList);
      fireEvent.click(within(strip()).getByRole("button", { name: "Ẩn danh sách slide" }));
      fireEvent.click(within(strip()).getByRole("button", { name: "Hiện danh sách slide" }));
      const list = strip().querySelector("ol")!;
      expect(list).not.toBe(firstList);
      const live = observers.at(-1)!;
      // The observer in use is rooted on the list that is in the document, and watches the new tiles.
      expect(live.root).toBe(list);
      expect(live.root!.isConnected).toBe(true);
      expect(live.observed.filter((el) => el.isConnected)).toHaveLength(6);
      expect(strip().querySelectorAll(".fst-thumb-wait")).toHaveLength(6);
      live.callback(live.observed.filter((el) => el.isConnected).map((target) => ({ target, isIntersecting: true })));
      await waitFor(() => expect(strip().querySelectorAll("img.fst-snap")).toHaveLength(6));
    } finally { vi.unstubAllGlobals(); }
  });

  it("renders thumbnails only for tiles near the visible part of the strip", () => {
    const observed: Element[] = [];
    let trigger: ((entries: Partial<IntersectionObserverEntry>[]) => void) | null = null;
    class FakeObserver {
      constructor(callback: (entries: Partial<IntersectionObserverEntry>[]) => void) { trigger = callback; }
      observe(el: Element) { observed.push(el); }
      unobserve() {}
      disconnect() {}
    }
    vi.stubGlobal("IntersectionObserver", FakeObserver);
    setup({}, Array.from({ length: 30 }, (_, i) => free(i + 1)));
    expect(strip().querySelectorAll(".fst-thumb-wait")).toHaveLength(30);
    expect(observed.length).toBe(30);
    trigger!([{ target: observed[0], isIntersecting: true }, { target: observed[1], isIntersecting: true }]);
    return waitFor(() => expect(strip().querySelectorAll(".fst-thumb-wait")).toHaveLength(28)).finally(() => vi.unstubAllGlobals());
  });
});
