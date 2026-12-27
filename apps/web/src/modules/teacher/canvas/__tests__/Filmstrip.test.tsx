/// <reference types="node" />
import { readFileSync } from "node:fs";
import { cleanup, createEvent, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("react-konva", () => import("../__mocks__/react-konva"));
vi.mock("../useCanvasImage", () => ({ useCanvasImage: () => null, preloadCanvasImages: vi.fn(async () => {}) }));

import { stageStats } from "../__mocks__/react-konva";
import type { FilmstripProps } from "../Filmstrip";
import { Filmstrip } from "../Filmstrip";
import { MAX_SLIDES } from "../slideDeckModel";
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
const slide = (n: number, extra: Partial<FilmstripProps["slides"][number]> = {}) => ({ slide_id: `s${n}`, position: n, title: `Tiêu đề ${n}`, body_text: "", media: null, media_state: null, ...extra }) satisfies FilmstripProps["slides"][number];
const free = (n: number) => slide(n, { layout: "FREE", blocks: [canvas], title: n === 3 ? "" : `Trang ${n}` });
const deck = [slide(1), free(2), free(3), slide(4)];

function setup(overrides: Partial<FilmstripProps> = {}, list = deck) {
  const props = { slides: list, selectedId: "s2", occurrenceId: "occ", onSelect: vi.fn(), onAdd: vi.fn(), onDuplicate: vi.fn(), onDelete: vi.fn(), onMove: vi.fn(), onRename: vi.fn(), ...overrides };
  const view = render(<Filmstrip {...props} />);
  return { props, ...view };
}
const strip = () => screen.getByRole("complementary", { name: "Danh sách slide" });
const tiles = () => within(strip()).getAllByRole("button", { name: /^Slide \d+:/ });

describe("Filmstrip", () => {
  it("identifies the slide number in copy and paste menu labels", () => {
    const { props } = setup({ onCopy: vi.fn(), onPaste: vi.fn() });
    fireEvent.contextMenu(tiles()[1]);
    fireEvent.click(screen.getByRole("menuitem", { name: "Sao chép slide 2" }));
    expect(props.onCopy).toHaveBeenCalledWith("s2");
    fireEvent.contextMenu(tiles()[2]);
    fireEvent.click(screen.getByRole("menuitem", { name: "Dán slide sau slide 3" }));
    expect(props.onPaste).toHaveBeenCalledWith("s3");
  });
  it("filmstrip lists block and free slides and selecting one calls onSelect", () => {
    const { props } = setup();
    expect(tiles().map((tile) => tile.getAttribute("aria-label"))).toEqual(["Slide 1: Tiêu đề 1", "Slide 2: Trang 2", "Slide 3: Trang tự do", "Slide 4: Tiêu đề 4"]);
    expect(tiles().map((tile) => tile.querySelector('[data-testid="editor-slide-number"]')?.textContent)).toEqual(["1", "2", "3", "4"]);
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
    expect(within(menu).getAllByRole("menuitem").map((item) => item.textContent)).toEqual(["Đổi tên", "Nhân đôi", "Thêm slide sau", "Xóa"]);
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
    rerender(<Filmstrip {...props} slides={[slide(1), free(3), slide(4)]} selectedId="s3" />);
    expect(document.activeElement).toBe(screen.getByRole("button", { name: "Slide 2: Trang tự do" }));

    // Escape closes the menu and gives focus back to its button; a single slide cannot be deleted.
    rerender(<Filmstrip {...props} slides={[slide(1)]} selectedId="s1" />);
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
    rerender(<Filmstrip {...props} selectedId="s3" />);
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
    rerender(<Filmstrip {...props} slides={moved} selectedId="s3" />);
    expect(scroll.mock.contexts.at(-1)).toBe(tiles()[1].closest("li"));
    expect(document.activeElement).toBe(tiles()[1]);
    // Nothing left pending: an unrelated re-render does not pull focus back.
    (document.activeElement as HTMLElement).blur();
    rerender(<Filmstrip {...props} slides={moved} selectedId="s3" disabled={false} />);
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
    rerender(<Filmstrip {...props} selectedId="s4" />);
    expect(scroll).toHaveBeenCalled();
    expect(scroll.mock.contexts.at(-1)).toBe(tiles()[3].closest("li"));
    delete (Element.prototype as { scrollIntoView?: unknown }).scrollIntoView;
  });

  it("filmstrip mounts no live Stage per slide", async () => {
    setup({}, Array.from({ length: 12 }, (_, i) => free(i + 1)));
    await waitFor(() => expect(strip().querySelectorAll('[data-testid="editor-thumbnail"]')).toHaveLength(12));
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
      expect(strip().querySelectorAll('[data-thumbnail-pending]')).toHaveLength(6);
      live.callback(live.observed.filter((el) => el.isConnected).map((target) => ({ target, isIntersecting: true })));
      await waitFor(() => expect(strip().querySelectorAll('[data-testid="editor-thumbnail"]')).toHaveLength(6));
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
    expect(strip().querySelectorAll('[data-thumbnail-pending]')).toHaveLength(30);
    expect(observed.length).toBe(30);
    trigger!([{ target: observed[0], isIntersecting: true }, { target: observed[1], isIntersecting: true }]);
    return waitFor(() => expect(strip().querySelectorAll('[data-thumbnail-pending]')).toHaveLength(28)).finally(() => vi.unstubAllGlobals());
  });
});

describe("Filmstrip: the + between tiles (Task 33)", () => {
  const gapAdd = (n: number) => within(strip()).getByRole("button", { name: `Thêm sau slide ${n}` }) as HTMLButtonElement;

  it("every tile has a + that adds a slide right after it, at that index", () => {
    const { props } = setup();
    expect(within(strip()).getAllByRole("button", { name: /^Thêm sau slide \d+$/ })).toHaveLength(4);
    fireEvent.click(gapAdd(1));
    expect(props.onAdd).toHaveBeenLastCalledWith("s1");
    fireEvent.click(gapAdd(3));
    expect(props.onAdd).toHaveBeenLastCalledWith("s3");
  });

  it("is hidden until the tile is hovered or the + has focus (so the strip stays calm), and while dragging", () => {
    const css = readFileSync("src/modules/teacher/canvas/editor-chrome.css", "utf8");
    expect(css).toMatch(/\.ed-filmstrip-gap-add\s*\{[^}]*opacity:\s*0[^}]*pointer-events:\s*none/);
    expect(css).toMatch(/\.ed-filmstrip-item:hover \.ed-filmstrip-gap-add,\s*\.ed-filmstrip-gap-add:focus-visible\s*\{[^}]*opacity:\s*1/);
    expect(css).toMatch(/\.ed-filmstrip-item\[data-dragging\] \.ed-filmstrip-gap-add[^{]*\{[^}]*opacity:\s*0/);
  });

  it("is a 36px target, only the selected tile's + is in the tab order, and a full or busy strip disables it", () => {
    setup();
    expect([1, 2, 3, 4].map((n) => gapAdd(n).tabIndex)).toEqual([-1, 0, -1, -1]);
    cleanup();
    setup({}, Array.from({ length: MAX_SLIDES }, (_, i) => slide(i + 1)));
    expect(gapAdd(1).disabled).toBe(true);
    cleanup();
    const busy = setup({ disabled: true });
    expect(gapAdd(2).disabled).toBe(true);
    fireEvent.click(gapAdd(2));
    expect(busy.props.onAdd).not.toHaveBeenCalled();
    expect(readFileSync("src/modules/teacher/canvas/editor-chrome.css", "utf8")).toMatch(/\.ed-filmstrip-gap-add\s*\{[^}]*width:\s*var\(--ed-hit-s\)/);
  });

  it("keeps the ⋯ menu with Nhân đôi and Xóa on every tile", () => {
    setup();
    fireEvent.click(within(strip()).getByRole("button", { name: "Thao tác slide 2" }));
    const menu = within(screen.getByRole("menu", { name: "Thao tác slide 2" }));
    expect(menu.getByRole("menuitem", { name: /Nhân đôi/ })).toBeTruthy();
    expect(menu.getByRole("menuitem", { name: /Xóa/ })).toBeTruthy();
  });
});

describe("Filmstrip: the slide name under each thumbnail", () => {
  const nameOf = (id: string) => screen.getByTestId(`editor-filmstrip-name-${id}`);
  const field = () => screen.queryByRole("textbox", { name: "Tên slide" }) as HTMLInputElement | null;
  const startOn = (id: string) => { fireEvent.doubleClick(nameOf(id)); return field()!; };

  it("shows every name under its tile, and a single click on it selects the slide", () => {
    const { props } = setup();
    expect(["s1", "s2", "s3", "s4"].map((id) => nameOf(id).textContent)).toEqual(["Tiêu đề 1", "Trang 2", "Trang tự do", "Tiêu đề 4"]);
    fireEvent.click(nameOf("s4"));
    expect(props.onSelect).toHaveBeenCalledWith("s4");
    expect(field()).toBeNull();
  });

  it("double-click opens the field with the whole name selected; Enter saves it trimmed and returns focus", async () => {
    const { props } = setup();
    const input = startOn("s2");
    expect(input.value).toBe("Trang 2");
    expect(document.activeElement).toBe(input);
    expect([input.selectionStart, input.selectionEnd]).toEqual([0, 7]);
    expect(input.maxLength).toBe(200);
    expect(input.closest("li")!.getAttribute("draggable")).toBe("false");
    fireEvent.change(input, { target: { value: "  Con mèo  " } });
    fireEvent.keyDown(input, { key: "Enter" });
    expect(props.onRename).toHaveBeenCalledTimes(1);
    expect(props.onRename).toHaveBeenCalledWith("s2", "Con mèo");
    expect(field()).toBeNull();
    await waitFor(() => expect(document.activeElement).toBe(tiles()[1]));
  });

  it("leaving the field saves; Esc and an unchanged name save nothing", () => {
    const { props } = setup();
    let input = startOn("s2");
    fireEvent.change(input, { target: { value: "Bỏ đi" } });
    fireEvent.keyDown(input, { key: "Escape" });
    expect(field()).toBeNull();
    input = startOn("s2");
    fireEvent.change(input, { target: { value: " Trang 2 " } });
    fireEvent.blur(input);
    input = startOn("s3");
    expect(input.value).toBe("");
    fireEvent.blur(input);
    expect(props.onRename).not.toHaveBeenCalled();
    input = startOn("s1");
    fireEvent.change(input, { target: { value: "Mở bài" } });
    fireEvent.blur(input);
    expect(props.onRename).toHaveBeenCalledWith("s1", "Mở bài");
  });

  it("a blank name keeps the old one and saves nothing", () => {
    const { props } = setup();
    const input = startOn("s2");
    fireEvent.change(input, { target: { value: "    " } });
    fireEvent.keyDown(input, { key: "Enter" });
    expect(props.onRename).not.toHaveBeenCalled();
    expect(nameOf("s2").textContent).toBe("Trang 2");
    fireEvent.change(startOn("s1"), { target: { value: "" } });
    fireEvent.blur(field()!);
    expect(props.onRename).not.toHaveBeenCalled();
  });

  it("F2 on a focused tile and ⋯ → Đổi tên open the same field", () => {
    setup();
    fireEvent.keyDown(tiles()[1], { key: "F2" });
    expect(field()!.value).toBe("Trang 2");
    fireEvent.keyDown(field()!, { key: "Escape" });
    fireEvent.click(within(strip()).getByRole("button", { name: "Thao tác slide 4" }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Đổi tên — slide 4" }));
    expect(screen.queryByRole("menu")).toBeNull();
    expect(field()!.value).toBe("Tiêu đề 4");
    expect(document.activeElement).toBe(field());
  });

  it("keys typed in the field stay there: no delete, move, select or undo outside", () => {
    const outside = vi.fn();
    document.addEventListener("keydown", outside);
    const { props } = setup();
    const input = startOn("s2");
    for (const key of ["Delete", "Backspace", "ArrowLeft", "ArrowRight", "Home", "End"]) fireEvent.keyDown(input, { key });
    fireEvent.keyDown(input, { key: "ArrowRight", altKey: true });
    fireEvent.keyDown(input, { key: "z", ctrlKey: true });
    expect(outside).not.toHaveBeenCalled();
    for (const fn of [props.onDelete, props.onMove, props.onSelect]) expect(fn).not.toHaveBeenCalled();
    expect(fireEvent.dragStart(input)).toBe(false);
    expect(input.closest("li")!.hasAttribute("data-dragging")).toBe(false);
    expect(field()).toBe(input);
    document.removeEventListener("keydown", outside);
  });

  it("an Enter that only ends an IME composition does not close the field", () => {
    const { props } = setup();
    const input = startOn("s2");
    fireEvent.keyDown(input, { key: "Enter", isComposing: true });
    expect(field()).toBe(input);
    expect(props.onRename).not.toHaveBeenCalled();
  });

  it("a strip busy saving cannot start a rename", () => {
    setup({ disabled: true });
    fireEvent.doubleClick(nameOf("s2"));
    fireEvent.keyDown(tiles()[1], { key: "F2" });
    expect(field()).toBeNull();
  });
});

describe("Filmstrip empty state", () => {
  it("explains an empty deck and still offers the + button with a tooltip name", () => {
    setup({ selectedId: undefined }, []);
    expect(screen.getByText("Chưa có slide nào.")).toBeTruthy();
    expect(screen.getByText("Bấm dấu + để thêm slide đầu tiên.")).toBeTruthy();
    const add = screen.getByRole("button", { name: "Thêm slide" });
    expect(add.hasAttribute("title")).toBe(false);
  });
});
