import { cleanup, createEvent, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("react-konva", () => import("../__mocks__/react-konva"));
vi.mock("../useCanvasImage", () => ({ useCanvasImage: () => null, preloadCanvasImages: vi.fn(async () => {}) }));

import { stageStats } from "../__mocks__/react-konva";
import { Filmstrip, type FilmstripProps } from "../Filmstrip";
import { LIBRARY_DRAG_MIME, getSlideCardDrag, slideCardDragProps } from "../libraryDrag";
import { resetThumbnailQueueForTests } from "../thumbnailQueue";
import type { CanvasBlock } from "../canvasTypes";
import type { SlideCard } from "../panel/panelItems";

beforeEach(() => {
  URL.createObjectURL = vi.fn(() => "blob:strip");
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


const card: SlideCard = { kind: "LAYOUT", choice: { kind: "BLOCKS" } };
const lesson: SlideCard = { kind: "LESSON", pick: { slides: [canvas, canvas], notes: ["", ""], afterId: null, lessonId: "ready-cat" } };

function setup(overrides: Partial<FilmstripProps> = {}, cardToDrag: SlideCard = card, disabledCard = false) {
  const props = { slides: deck, selectedId: "s2", occurrenceId: "occ", onSelect: vi.fn(), onAdd: vi.fn(), onDuplicate: vi.fn(), onDelete: vi.fn(), onMove: vi.fn(), onRename: vi.fn(), onDropCard: vi.fn(), ...overrides };
  render(<>
    <div data-testid="card" {...slideCardDragProps(() => cardToDrag, disabledCard)}>Thẻ</div>
    <Filmstrip {...props} />
  </>);
  within(screen.getByRole("complementary", { name: "Danh sách slide" })).getAllByRole("listitem").forEach((li, index) => {
    li.getBoundingClientRect = () => ({ left: index * 140, width: 128, top: 0, height: 72, right: index * 140 + 128, bottom: 72, x: index * 140, y: 0, toJSON: () => ({}) }) as DOMRect;
  });
  return props;
}
const items = () => within(screen.getByRole("complementary", { name: "Danh sách slide" })).getAllByRole("listitem");
/** jsdom has no DragEvent: the pointer position and the data transfer are put on the event by hand. */
const send = (kind: "dragOver" | "drop", el: Element, clientX: number) => {
  const event = createEvent[kind](el);
  Object.defineProperty(event, "clientX", { value: clientX });
  Object.defineProperty(event, "dataTransfer", { value: { types: [LIBRARY_DRAG_MIME], dropEffect: "none", effectAllowed: "copy", setData: () => {} } });
  fireEvent(el, event);
};

describe("dropping a library slide card on the filmstrip", () => {
  it.each([[0, 20, 0], [1, 110, 2], [2, 20, 2], [3, 110, 4]])("on tile %i at x=%i it inserts at gap %i, with an insertion marker while hovering", (tile, x, gap) => {
    const props = setup();
    fireEvent.dragStart(screen.getByTestId("card"), { dataTransfer: { setData: () => {}, effectAllowed: "" } });
    expect(getSlideCardDrag()).toEqual(card);
    send("dragOver", items()[tile], tile * 140 + x);
    expect(items()[tile].getAttribute("data-drop")).toBe(x < 64 ? "before" : "after");
    send("drop", items()[tile], tile * 140 + x);
    expect(props.onDropCard).toHaveBeenCalledTimes(1);
    expect(props.onDropCard).toHaveBeenCalledWith(card, gap);
    expect(items()[tile].hasAttribute("data-drop")).toBe(false);
    expect(getSlideCardDrag()).toBeNull();
    expect(props.onMove).not.toHaveBeenCalled();
  });

  it("hands a lesson card over untouched", () => {
    const props = setup({}, lesson);
    fireEvent.dragStart(screen.getByTestId("card"), { dataTransfer: { setData: () => {}, effectAllowed: "" } });
    send("dragOver", items()[1], 140 + 20);
    send("drop", items()[1], 140 + 20);
    expect(props.onDropCard).toHaveBeenCalledWith(lesson, 1);
  });

  it("does nothing while the editor is disabled, and a disabled card cannot start a drag", () => {
    const props = setup({ disabled: true });
    fireEvent.dragStart(screen.getByTestId("card"), { dataTransfer: { setData: () => {}, effectAllowed: "" } });
    send("dragOver", items()[1], 140 + 20);
    expect(items()[1].hasAttribute("data-drop")).toBe(false);
    send("drop", items()[1], 140 + 20);
    expect(props.onDropCard).not.toHaveBeenCalled();
    cleanup();
    const second = setup({}, card, true);
    expect(screen.getByTestId("card").getAttribute("draggable")).toBe("false");
    expect(second.onDropCard).not.toHaveBeenCalled();
  });

  it("ignores a drop that is not a library card (an ordinary file or text drag)", () => {
    const props = setup();
    const target = items()[1];
    const event = createEvent.drop(target);
    Object.defineProperty(event, "dataTransfer", { value: { types: ["text/plain"] } });
    fireEvent(target, event);
    expect(props.onDropCard).not.toHaveBeenCalled();
    expect(props.onMove).not.toHaveBeenCalled();
  });
});
