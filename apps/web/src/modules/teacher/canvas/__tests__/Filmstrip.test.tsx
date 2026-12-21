import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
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

  it("drag reorder calls onMove with the target index and arrow keys move selection", () => {
    const { props, rerender } = setup();
    const items = within(strip()).getAllByRole("listitem");
    fireEvent.dragStart(items[0]);
    fireEvent.dragOver(items[2]);
    expect(items[2].getAttribute("data-over")).toBe("true");
    fireEvent.drop(items[2]);
    expect(props.onMove).toHaveBeenCalledWith("s1", 2);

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
    // Alt+arrow moves the slide itself.
    fireEvent.keyDown(tiles()[2], { key: "ArrowLeft", altKey: true });
    expect(props.onMove).toHaveBeenLastCalledWith("s3", 1);
  });

  it("a save in progress makes the strip inert", () => {
    const { props } = setup({ disabled: true });
    expect((within(strip()).getByRole("button", { name: "Thêm slide" }) as HTMLButtonElement).disabled).toBe(true);
    expect((within(strip()).getByRole("button", { name: "Thao tác slide 1" }) as HTMLButtonElement).disabled).toBe(true);
    const items = within(strip()).getAllByRole("listitem");
    fireEvent.dragStart(items[0]);
    fireEvent.drop(items[2]);
    expect(props.onMove).not.toHaveBeenCalled();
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
