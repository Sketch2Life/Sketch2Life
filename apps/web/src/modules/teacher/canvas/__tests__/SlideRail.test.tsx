import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("react-konva", () => import("../__mocks__/react-konva"));
vi.mock("../useCanvasImage", () => ({ useCanvasImage: () => null }));

import { SlideRail, duplicateSlideContent, MAX_SLIDES } from "../SlideRail";
import type { CanvasBlock } from "../canvasTypes";

afterEach(cleanup);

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

  it("draws a canvas thumbnail for FREE slides only", () => {
    setup();
    expect(items()[2].querySelector('[data-konva="Stage"]')?.getAttribute("data-width")).toBe("160");
    expect(items()[0].querySelector('[data-konva="Stage"]')).toBeNull();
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
    fireEvent.click(screen.getByRole("menuitem", { name: "Đưa slide 2 lên" }));
    expect(p.onMove).toHaveBeenLastCalledWith("s2", 0);
    fireEvent.click(screen.getByRole("button", { name: "Thao tác slide 2" }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Đưa slide 2 xuống" }));
    expect(p.onMove).toHaveBeenLastCalledWith("s2", 2);
    fireEvent.click(screen.getByRole("button", { name: "Thao tác slide 1" }));
    expect((screen.getByRole("menuitem", { name: "Đưa slide 1 lên" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.keyDown(screen.getByRole("menu"), { key: "Escape" });
    fireEvent.click(screen.getByRole("button", { name: "Thao tác slide 3" }));
    expect((screen.getByRole("menuitem", { name: "Đưa slide 3 xuống" }) as HTMLButtonElement).disabled).toBe(true);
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
    fireEvent.click(screen.getByRole("menuitem", { name: "Nhân bản slide 2" }));
    expect(p.onDuplicate).toHaveBeenCalledWith("s2");
    expect(screen.queryByRole("menu")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Thao tác slide 3" }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Xóa slide 3" }));
    expect(p.onDelete).toHaveBeenCalledWith("s3");
  });

  it("cannot delete the last slide", () => {
    setup({}, [slide(1)]);
    fireEvent.click(screen.getByRole("button", { name: "Thao tác slide 1" }));
    expect((screen.getByRole("menuitem", { name: "Xóa slide 1" }) as HTMLButtonElement).disabled).toBe(true);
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
