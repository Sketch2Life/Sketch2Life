import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const registry = vi.hoisted(() => ({ props: {} as Record<string, Record<string, unknown>>, stages: [] as Record<string, unknown>[] }));
vi.mock("react-konva", () => {
  const node = (kind: string) => {
    const Node = ({ children, ...props }: Record<string, unknown> & { children?: ReactNode }) => {
      if (typeof props.id === "string") registry.props[props.id] = props;
      if (kind === "Stage") registry.stages.push(props);
      return <div data-konva={kind}>{children}</div>;
    };
    return Node;
  };
  return Object.fromEntries(["Stage", "Layer", "Group", "Rect", "Ellipse", "Line", "Arrow", "Star", "RegularPolygon", "Text", "Image", "Transformer"].map((k) => [k, node(k)]));
});
vi.mock("../useCanvasImage", () => ({ useCanvasImage: () => null }));

import { CanvasSlideEditor, replacedImage, type CanvasSlide } from "../CanvasSlideEditor";
import { clearEditorMemory } from "../canvasEditorMemory";
import { forgetViews } from "../canvasZoom";
import type { CanvasBlock, CanvasElement, CanvasImage } from "../canvasTypes";

const text = (id: string, x = 100): CanvasElement => ({ id, type: "TEXT", x, y: 100, w: 200, h: 80, rotation: 0, text: "Chào", font: "SANS", font_size: 40, bold: false, italic: false, align: "left", color: "#1F2937" });
const shape: CanvasElement = { id: "s1", type: "SHAPE", shape: "RECT", x: 700, y: 400, w: 100, h: 100, rotation: 0, fill: "#CCCCCC", stroke: "none", stroke_width: 0, radius: 0 };
const slideWith = (elements: CanvasElement[], background = "#FFFFFF"): CanvasSlide => ({ slide_id: "s-1", title: "Trang", layout: "FREE", blocks: [{ type: "CANVAS", background, elements } as CanvasBlock] });

function mount(slide = slideWith([text("t1"), text("t2", 600), shape]), extra: Record<string, unknown> = {}) {
  const onChange = vi.fn();
  const onBackgroundAll = vi.fn((_color: string) => 2);
  const onOpenDecks = vi.fn();
  const utils = render(<CanvasSlideEditor slide={slide} occurrenceId="o" onChange={onChange} onBackgroundAll={onBackgroundAll} onOpenDecks={onOpenDecks} {...extra} />);
  return { ...utils, onChange, onBackgroundAll, onOpenDecks };
}
const click = (id: string, shift = false) => act(() => (registry.props[`hit:${id}`].onClick as (e: unknown) => void)({ evt: { shiftKey: shift } }));
const lastStage = () => registry.stages.at(-1)!;
const ctx = () => document.querySelector(".cvs-ctx") as HTMLElement;

beforeEach(() => { registry.props = {}; registry.stages = []; clearEditorMemory(); forgetViews(); });
afterEach(cleanup);

describe("CanvasSlideEditor: contextual bar (Task 21)", () => {
  it("one fixed-height bar root whose controls swap with the selection kind: none, text, shape, multi", () => {
    mount();
    const root = ctx();
    expect(root.className).toContain("cvs-ctx");
    expect(within(root).getByRole("toolbar", { name: "Chỉnh nền slide" })).toBeTruthy();
    expect(within(root).queryByLabelText("Tăng cỡ chữ")).toBeNull();

    click("t1");
    expect(ctx()).toBe(root);
    expect(within(root).getByRole("toolbar", { name: "Chỉnh phần tử đang chọn" })).toBeTruthy();
    expect(within(root).getByLabelText("Tăng cỡ chữ")).toBeTruthy();
    expect(within(root).queryByRole("toolbar", { name: "Chỉnh nền slide" })).toBeNull();

    click("s1");
    expect(within(root).getByLabelText("Độ dày viền")).toBeTruthy();
    expect(within(root).queryByLabelText("Tăng cỡ chữ")).toBeNull();

    click("t1", true);
    expect(within(root).getByRole("toolbar", { name: "Chỉnh 2 phần tử đang chọn" })).toBeTruthy();
    expect(within(root).queryByLabelText("Độ dày viền")).toBeNull();
    expect(ctx()).toBe(root);
  });

  it("the tab order is rail, top bar, stage", () => {
    mount();
    const rail = screen.getByRole("toolbar", { name: "Thêm vào slide" });
    const bar = ctx();
    const stage = document.querySelector(".cvs") as HTMLElement;
    expect(rail.compareDocumentPosition(bar) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(bar.compareDocumentPosition(stage) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("the rail's Bài có sẵn asks the page to open the lesson decks", () => {
    const { onOpenDecks } = mount();
    fireEvent.click(within(screen.getByRole("toolbar", { name: "Thêm vào slide" })).getByRole("button", { name: "Bài có sẵn" }));
    expect(onOpenDecks).toHaveBeenCalledTimes(1);
  });
});

describe("CanvasSlideEditor: slide background (Task 21)", () => {
  it("a background colour changes only the current slide", () => {
    const { onChange, onBackgroundAll } = mount();
    fireEvent.click(screen.getByRole("button", { name: "Màu nền slide" }));
    fireEvent.click(screen.getByLabelText("Màu nền slide vàng"));
    expect(onBackgroundAll).not.toHaveBeenCalled();
    const [patch, key] = onChange.mock.calls.at(-1)!;
    expect(key).toBeUndefined();
    expect(patch.blocks[0].background).toBe("#FACC15");
    expect(patch.blocks[0].elements).toHaveLength(3);
  });

  it("Áp dụng màu này cho mọi slide is one explicit action that says how many slides changed", () => {
    const { onChange, onBackgroundAll } = mount(slideWith([text("t1")], "#EEE8FD"));
    expect(screen.queryByRole("checkbox")).toBeNull();
    // Picking a colour never spreads it: only this slide.
    fireEvent.click(screen.getByRole("button", { name: "Màu nền slide" }));
    fireEvent.click(screen.getByLabelText("Màu nền slide xanh dương"));
    expect(onBackgroundAll).not.toHaveBeenCalled();
    expect(onChange).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "Áp dụng màu này cho mọi slide" }));
    expect(onBackgroundAll).toHaveBeenCalledWith("#EEE8FD");
    expect(screen.getByRole("status", { name: "Thông báo trang tự do" }).textContent).toBe("Đã áp dụng cho 2 slide. Hoàn tác để quay lại.");
    onBackgroundAll.mockReturnValueOnce(0);
    fireEvent.click(screen.getByRole("button", { name: "Áp dụng màu này cho mọi slide" }));
    expect(screen.getByRole("status", { name: "Thông báo trang tự do" }).textContent).toBe("Mọi slide tự do đã có màu nền này.");
  });

  it("a busy editor changes no background", () => {
    const { onChange, onBackgroundAll } = mount(undefined, { disabled: true });
    fireEvent.click(screen.getByRole("button", { name: "Áp dụng màu này cho mọi slide" }));
    fireEvent.click(screen.getByRole("button", { name: "Màu nền slide" }));
    fireEvent.click(screen.getByLabelText("Màu nền slide vàng"));
    expect(onChange).not.toHaveBeenCalled();
    expect(onBackgroundAll).not.toHaveBeenCalled();
  });

  it("the notice sits in the bottom row, outside the slide box", () => {
    mount();
    const status = screen.getByRole("status", { name: "Thông báo trang tự do" });
    expect(status.closest(".cvs-foot")).toBeTruthy();
    expect(status.closest(".cvs-stagebox")).toBeNull();
  });

  it("Escape with a colour panel open closes the panel and keeps the element selected", () => {
    mount();
    click("t1");
    fireEvent.click(screen.getByRole("button", { name: "Màu chữ" }));
    expect(screen.getByRole("group", { name: "Màu chữ" })).toBeTruthy();
    fireEvent.keyDown(document.querySelector(".cvs") as HTMLElement, { key: "Escape" });
    expect(screen.queryByRole("group", { name: "Màu chữ" })).toBeNull();
    expect(screen.getByRole("toolbar", { name: "Chỉnh phần tử đang chọn" })).toBeTruthy();
    // A second Escape, with no panel open, deselects as before.
    fireEvent.keyDown(document.querySelector(".cvs") as HTMLElement, { key: "Escape" });
    expect(screen.getByRole("toolbar", { name: "Chỉnh nền slide" })).toBeTruthy();
  });
});

describe("replacedImage (Task 21)", () => {
  const old: CanvasImage = { id: "i1", type: "IMAGE", x: 100, y: 100, w: 400, h: 200, rotation: 15, asset_ref: "upl_old", alt_text: "Cũ" };
  const picked = (source: Partial<CanvasImage>, w = 300, h = 300): CanvasImage => ({ id: "new", type: "IMAGE", x: 0, y: 0, w, h, rotation: 0, alt_text: "Mới", ...source });

  it("keeps id, x, width, rotation and centre; the height follows the new picture", () => {
    const next = replacedImage(old, picked({ asset_ref: "upl_new" }));
    expect(next).toMatchObject({ id: "i1", x: 100, w: 400, h: 400, rotation: 15, asset_ref: "upl_new", alt_text: "Mới" });
    expect(next.y + next.h / 2).toBe(old.y + old.h / 2);
  });

  it("sets exactly one of asset_ref or photo_id", () => {
    const photo = replacedImage(old, picked({ photo_id: "ill_cat" }, 400, 100));
    expect(photo.photo_id).toBe("ill_cat");
    expect("asset_ref" in photo).toBe(false);
    expect(photo.h).toBe(100);
    const upload = replacedImage({ ...photo }, picked({ asset_ref: "upl_2" }));
    expect(upload.asset_ref).toBe("upl_2");
    expect("photo_id" in upload).toBe(false);
  });
});

describe("CanvasSlideEditor: zoom (Task 21, presets since Task 25)", () => {
  // jsdom has no layout: "fit" falls back to a 720px wide stage (scale 0.5625).
  it("+ and − walk the zoom presets; Vừa khung goes back to fit", () => {
    mount();
    expect(lastStage().scaleX).toBeCloseTo(0.5625);
    expect(screen.getByLabelText("Mức thu phóng").textContent).toBe("56%");
    fireEvent.click(screen.getByRole("button", { name: "Phóng to" }));
    expect(lastStage().scaleX).toBeCloseTo(0.75);
    fireEvent.click(screen.getByRole("button", { name: "Phóng to" }));
    expect(lastStage().scaleX).toBeCloseTo(1);
    expect(screen.getByLabelText("Mức thu phóng").textContent).toBe("100%");
    fireEvent.click(screen.getByRole("button", { name: "Thu nhỏ" }));
    expect(lastStage().scaleX).toBeCloseTo(0.75);
    fireEvent.click(screen.getByRole("button", { name: "Vừa khung" }));
    expect(lastStage().scaleX).toBeCloseTo(0.5625);
  });

  it("stays within 10% to 400%, and the buttons say so", () => {
    mount();
    for (let i = 0; i < 20; i += 1) fireEvent.click(screen.getByRole("button", { name: "Phóng to" }));
    expect(lastStage().scaleX).toBeCloseTo(4);
    expect((screen.getByRole("button", { name: "Phóng to" }) as HTMLButtonElement).disabled).toBe(true);
    for (let i = 0; i < 20; i += 1) fireEvent.click(screen.getByRole("button", { name: "Thu nhỏ" }));
    expect(lastStage().scaleX).toBeCloseTo(0.1);
    expect((screen.getByRole("button", { name: "Thu nhỏ" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("Ctrl+wheel on the workspace zooms and keeps the page from zooming; at fit a plain wheel scrolls the page", () => {
    mount();
    const work = document.querySelector(".cvs-work") as HTMLElement;
    const up = new WheelEvent("wheel", { deltaY: -100, ctrlKey: true, bubbles: true, cancelable: true });
    act(() => { work.dispatchEvent(up); });
    expect(up.defaultPrevented).toBe(true);
    const zoomed = lastStage().scaleX as number;
    expect(zoomed).toBeGreaterThan(0.5625);
    act(() => { work.dispatchEvent(new WheelEvent("wheel", { deltaY: 100, ctrlKey: true, bubbles: true, cancelable: true })); });
    expect(lastStage().scaleX).toBeLessThan(zoomed);
    fireEvent.click(screen.getByRole("button", { name: "Vừa khung" }));
    const plain = new WheelEvent("wheel", { deltaY: 100, bubbles: true, cancelable: true });
    act(() => { work.dispatchEvent(plain); });
    expect(plain.defaultPrevented).toBe(false);
    expect(lastStage().scaleX).toBeCloseTo(0.5625);
  });
});

describe("CanvasSlideEditor: zoom keys (Task 21)", () => {
  it("Ctrl+= zooms in, Ctrl+- zooms out, Ctrl+0 fits; not while typing in a field", () => {
    mount();
    const root = document.querySelector(".cvs") as HTMLElement;
    fireEvent.keyDown(root, { key: "=", ctrlKey: true });
    expect(lastStage().scaleX).toBeCloseTo(0.75);
    fireEvent.keyDown(root, { key: "=", ctrlKey: true });
    expect(lastStage().scaleX).toBeCloseTo(1);
    fireEvent.keyDown(root, { key: "-", ctrlKey: true });
    expect(lastStage().scaleX).toBeCloseTo(0.75);
    fireEvent.keyDown(root, { key: "0", ctrlKey: true });
    expect(lastStage().scaleX).toBeCloseTo(0.5625);
    fireEvent.keyDown(screen.getByLabelText("Tên slide"), { key: "=", ctrlKey: true });
    expect(lastStage().scaleX).toBeCloseTo(0.5625);
  });
});

describe("CanvasSlideEditor: floating mini bar (Task 21)", () => {
  it("follows the zoom: at 100% it sits above the selection's centre, clear of the rotate handle", () => {
    mount();
    for (let i = 0; i < 2; i += 1) fireEvent.click(screen.getByRole("button", { name: "Phóng to" }));
    expect(lastStage().scaleX).toBeCloseTo(1);
    click("s1"); // x 700..800, y 400
    const mini = screen.getByRole("toolbar", { name: "Thao tác nhanh" }) as HTMLElement;
    expect(parseFloat(mini.style.left)).toBe(750);
    expect(parseFloat(mini.style.top)).toBe(400 - 56 - 46 - 10);
  });

  it("shows Nhân đôi, Khóa and Xóa above a selection and acts on it", () => {
    const { onChange } = mount();
    expect(screen.queryByRole("toolbar", { name: "Thao tác nhanh" })).toBeNull();
    click("t1");
    const mini = screen.getByRole("toolbar", { name: "Thao tác nhanh" });
    fireEvent.click(within(mini).getByRole("button", { name: "Nhân đôi" }));
    expect(onChange.mock.calls.at(-1)![0].blocks[0].elements).toHaveLength(4);
    // onChange is a spy here, so the copy never lands and its selection drops: pick t1 again.
    click("t1");
    fireEvent.click(within(screen.getByRole("toolbar", { name: "Thao tác nhanh" })).getByRole("button", { name: "Khóa" }));
    expect(registry.props["hit:t1"].draggable).toBe(false);
    expect(within(screen.getByRole("toolbar", { name: "Thao tác nhanh" })).getByRole("button", { name: "Mở khóa" })).toBeTruthy();
  });

  it("sits above the selection, or below it when the selection touches the top", () => {
    mount();
    click("s1"); // y 400 at scale 0.5625 = 225px
    const mini = screen.getByRole("toolbar", { name: "Thao tác nhanh" }) as HTMLElement;
    expect(parseFloat(mini.style.top)).toBeLessThan(225);
    cleanup();
    registry.props = {};
    mount(slideWith([{ ...text("top"), y: 0 }]));
    click("top");
    const below = screen.getByRole("toolbar", { name: "Thao tác nhanh" }) as HTMLElement;
    expect(parseFloat(below.style.top)).toBeGreaterThan(80 * 0.5625);
  });

  it("is hidden while the page is busy", () => {
    mount(undefined, { disabled: true });
    click("t1");
    expect(screen.queryByRole("toolbar", { name: "Thao tác nhanh" })).toBeNull();
  });
});
