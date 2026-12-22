/// <reference types="node" />
import { readFileSync } from "node:fs";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const registry = vi.hoisted(() => ({ props: {} as Record<string, Record<string, unknown>>, stages: [] as Record<string, unknown>[], textFaces: [] as string[] }));
vi.mock("react-konva", () => {
  const node = (kind: string) => {
    const Node = ({ children, ...props }: Record<string, unknown> & { children?: ReactNode }) => {
      if (typeof props.id === "string") registry.props[props.id] = props;
      if (kind === "Stage") registry.stages.push(props);
      if (kind === "Text" && typeof props.fontFamily === "string") registry.textFaces.push(props.fontFamily);
      return <div data-konva={kind}>{children}</div>;
    };
    return Node;
  };
  return Object.fromEntries(["Stage", "Layer", "Group", "Rect", "Ellipse", "Line", "Arrow", "Star", "RegularPolygon", "Text", "Image", "Transformer"].map((k) => [k, node(k)]));
});
vi.mock("../useCanvasImage", () => ({ useCanvasImage: () => null }));
// Real measuring is covered by textFit.test.ts; here a changed text needs 300 units.
vi.mock("../textFit", () => ({
  fitTexts: (before: { elements: { id: string; font_family?: string }[] }, after: { elements: { id: string; font_family?: string; h: number }[] }) => ({
    ...after, elements: after.elements.map((el) => (before.elements.some((old) => old.id === el.id && old.font_family !== el.font_family) ? { ...el, h: 300 } : el)),
  }),
}));
vi.mock("../ImagePicker", async (importOriginal) => ({
  ...await importOriginal<typeof import("../ImagePicker")>(),
  readAspect: vi.fn(async () => 1),
}));

import { teacherPresentationApi } from "../../../../shared/api/teacherPresentationApi";
import { CanvasSlideEditor, replacedImage, type CanvasSlide } from "../CanvasSlideEditor";
import { clearEditorMemory } from "../canvasEditorMemory";
import { forgetViews } from "../canvasZoom";
import { CANVAS_FULL_NOTICE, type CanvasBlock, type CanvasElement, type CanvasImage } from "../canvasTypes";

const text = (id: string, x = 100): CanvasElement => ({ id, type: "TEXT", x, y: 100, w: 200, h: 80, rotation: 0, text: "Chào", font: "SANS", font_size: 40, bold: false, italic: false, align: "left", color: "#1F2937" });
const shape: CanvasElement = { id: "s1", type: "SHAPE", shape: "RECT", x: 700, y: 400, w: 100, h: 100, rotation: 0, fill: "#CCCCCC", stroke: "none", stroke_width: 0, radius: 0 };
const slideWith = (elements: CanvasElement[], background = "#FFFFFF"): CanvasSlide => ({ slide_id: "s-1", title: "Trang", layout: "FREE", blocks: [{ type: "CANVAS", background, elements } as CanvasBlock] });

function mount(slide = slideWith([text("t1"), text("t2", 600), shape]), extra: Record<string, unknown> = {}) {
  const onChange = vi.fn();
  const onBackgroundAll = vi.fn((_color: string) => 2);
  const utils = render(<CanvasSlideEditor slide={slide} occurrenceId="o" onChange={onChange} onBackgroundAll={onBackgroundAll} {...extra} />);
  return { ...utils, onChange, onBackgroundAll };
}
const click = (id: string, shift = false) => act(() => (registry.props[`hit:${id}`].onClick as (e: unknown) => void)({ evt: { shiftKey: shift } }));
const lastStage = () => registry.stages.at(-1)!;
const ctx = () => document.querySelector('[data-testid="editor-ctxbar"]') as HTMLElement;

beforeEach(() => { registry.props = {}; registry.stages = []; registry.textFaces = []; clearEditorMemory(); forgetViews(); });
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

describe("CanvasSlideEditor: paste and keyboard tools", () => {
  it.each(['[data-testid="editor-workspace"]', '[data-testid="editor-stage"]'])("pastes text from %s outside the slide", (selector) => {
    const { onChange } = mount(slideWith([]));
    fireEvent.paste(document.querySelector(selector)!, { clipboardData: { files: [], getData: (type: string) => type === "text/plain" ? "Vẽ cá" : "" } });
    expect(onChange).toHaveBeenCalledTimes(1);
  });

  it("leaves paste to the title field and ignores paste during composition", () => {
    const { onChange } = mount(slideWith([]));
    const title = screen.getByRole("textbox", { name: "Tên slide" });
    const root = document.querySelector('[data-testid="editor-stage"]')!;
    const clipboardData = { files: [], getData: (type: string) => type === "text/plain" ? "Vẽ cá" : "" };
    expect(fireEvent.paste(title, { clipboardData })).toBe(true);
    fireEvent.compositionStart(root);
    expect(fireEvent.paste(root, { clipboardData })).toBe(true);
    expect(onChange).not.toHaveBeenCalled();
    fireEvent.compositionEnd(root);
    fireEvent.paste(root, { clipboardData });
    expect(onChange).toHaveBeenCalledTimes(1);
  });

  it("creates one text element from native paste and applies the text length limit", () => {
    const { onChange } = mount(slideWith([]));
    const root = document.querySelector('[data-testid="editor-stage"]') as HTMLElement;
    const value = "Cá dùng vây để bơi. ".repeat(40);
    fireEvent.paste(root, { clipboardData: { files: [], getData: (type: string) => type === "text/plain" ? value : "" } });
    expect(onChange).toHaveBeenCalledTimes(1);
    const result = onChange.mock.calls[0][0].blocks[0] as CanvasBlock;
    expect(result.elements).toHaveLength(1);
    expect(result.elements[0]).toMatchObject({ type: "TEXT", text: value.slice(0, 600) });
    expect(screen.getByRole("status", { name: "Thông báo trang tự do" }).textContent).toMatch(/600 ký tự/);
  });

  it("adds a shape with R and leaves typing in the title field alone", () => {
    const { onChange } = mount(slideWith([]));
    fireEvent.keyDown(screen.getByRole("textbox", { name: "Tên slide" }), { key: "r" });
    expect(onChange).not.toHaveBeenCalled();
    fireEvent.keyDown(document.querySelector('[data-testid="editor-stage"]') as HTMLElement, { key: "r" });
    expect(onChange).toHaveBeenCalledTimes(1);
    expect((onChange.mock.calls[0][0].blocks[0] as CanvasBlock).elements[0]).toMatchObject({ type: "SHAPE", shape: "RECT" });
  });

  it("refuses unsupported dropped files without starting a slide change", async () => {
    const { onChange } = mount(slideWith([]));
    fireEvent.drop(document.querySelector('[data-testid="editor-workspace"]')!, {
      dataTransfer: { files: [new File(["demo"], "demo.txt", { type: "text/plain" })] },
    });
    await waitFor(() => expect(screen.getByRole("status", { name: "Thông báo trang tự do" }).textContent).toMatch(/demo\.txt: định dạng không hỗ trợ/));
    expect(onChange).not.toHaveBeenCalled();
  });

  it.each(["wrong type", "oversize"])("refuses image paste with %s and a visible message", async (reason) => {
    const { onChange } = mount(slideWith([]));
    const upload = vi.spyOn(teacherPresentationApi, "uploadImage");
    const file = reason === "oversize"
      ? new File([new Uint8Array(20 * 1024 * 1024 + 1)], "big.png", { type: "image/png" })
      : new File(["demo"], "bad.gif", { type: "image/gif" });
    fireEvent.paste(document.querySelector('[data-testid="editor-stage"]')!, { clipboardData: { files: [file], getData: () => "" } });
    expect(await screen.findByText(/định dạng không hỗ trợ|lớn hơn 20 MB/)).toBeTruthy();
    expect(upload).not.toHaveBeenCalled();
    expect(onChange).not.toHaveBeenCalled();
  });

  it("drops five of six files in one edit and reports the limit", async () => {
    const { onChange } = mount(slideWith([]));
    const upload = vi.spyOn(teacherPresentationApi, "uploadImage").mockImplementation(async (file) => file.name);
    const files = Array.from({ length: 6 }, (_, index) => new File(["image"], `image-${index}.png`, { type: "image/png" }));
    fireEvent.drop(document.querySelector('[data-testid="editor-workspace"]')!, { dataTransfer: { files } });
    expect(await screen.findByText(/chỉ thêm tối đa 5 ảnh mỗi lần/)).toBeTruthy();
    expect(upload).toHaveBeenCalledTimes(5);
    expect(onChange).toHaveBeenCalledTimes(1);
    expect((onChange.mock.calls[0][0].blocks[0] as CanvasBlock).elements.map((element) => element.type)).toEqual(Array(5).fill("IMAGE"));
  });

  it("refuses image paste and drop on a full slide without uploading", () => {
    const { onChange } = mount(slideWith(Array.from({ length: 60 }, (_, index) => text(`t${index}`))));
    const upload = vi.spyOn(teacherPresentationApi, "uploadImage");
    const files = [new File(["image"], "image.png", { type: "image/png" })];
    const root = document.querySelector('[data-testid="editor-stage"]')!;
    expect(fireEvent.paste(root, { clipboardData: { files, getData: () => "" } })).toBe(false);
    expect(fireEvent.drop(root, { dataTransfer: { files } })).toBe(false);
    expect(screen.getByRole("status", { name: "Thông báo trang tự do" }).textContent).toContain(CANVAS_FULL_NOTICE);
    expect(upload).not.toHaveBeenCalled();
    expect(onChange).not.toHaveBeenCalled();
  });

  it.each([
    { key: "t" }, { key: "o" }, { key: "l" }, { key: "i" }, { key: "h" }, { key: "v" }, { key: "Enter" },
    { key: "l", ctrlKey: true }, { key: "c", ctrlKey: true, altKey: true }, { key: "v", ctrlKey: true, altKey: true },
  ])("leaves $key with modifiers ctrl=$ctrlKey alt=$altKey to an input", (event) => {
    const { onChange } = mount();
    click("t1");
    const root = document.querySelector('[data-testid="editor-stage"]')!;
    const input = root.appendChild(document.createElement("input"));
    expect(fireEvent.keyDown(input, event)).toBe(true);
    expect(onChange).not.toHaveBeenCalled();
    expect(screen.queryByLabelText("Nội dung chữ")).toBeNull();
    expect(screen.getByRole("button", { name: "Công cụ bàn tay (H)" }).getAttribute("aria-pressed")).toBe("false");
  });
});

describe("CanvasSlideEditor: contextual bar (Task 21)", () => {
  it("one fixed-height bar root whose controls swap with the selection kind: none, text, shape, multi", () => {
    mount();
    const root = ctx();
    expect(root).toBe(screen.getByTestId("editor-ctxbar"));
    expect(within(root).getByRole("toolbar", { name: "Chỉnh nền slide" })).toBeTruthy();
    expect(within(root).queryByLabelText("Tăng cỡ chữ")).toBeNull();

    click("t1");
    expect(ctx()).toBe(root);
    expect(within(root).getByRole("toolbar", { name: "Chỉnh phần tử đang chọn" })).toBeTruthy();
    expect(within(root).getByLabelText("Tăng cỡ chữ")).toBeTruthy();
    expect(within(root).queryByRole("toolbar", { name: "Chỉnh nền slide" })).toBeNull();

    click("s1");
    expect(within(root).getByLabelText("Viền")).toBeTruthy();
    expect(within(root).queryByLabelText("Tăng cỡ chữ")).toBeNull();

    click("t1", true);
    expect(within(root).getByRole("toolbar", { name: "Chỉnh 2 phần tử đang chọn" })).toBeTruthy();
    expect(within(root).queryByLabelText("Viền")).toBeNull();
    expect(ctx()).toBe(root);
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

  it("the notice is a toast over the bottom of the workspace: outside the footer and the slide box, and it never catches the pointer", () => {
    mount();
    const status = screen.getByRole("status", { name: "Thông báo trang tự do" });
    expect(status.closest('[data-testid="editor-footer"]')).toBeNull();
    expect(status.closest('[data-testid="editor-stage-box"]')).toBeNull();
    expect(status.closest('[data-testid="editor-stage-dropzone"]')).toBeTruthy();
    expect(status.className).toContain("ed-canvas-notice");
    expect(readFileSync("src/modules/teacher/canvas/editor-chrome.css", "utf8")).toMatch(/\.ed-canvas-notice\s*\{[^}]*position:\s*absolute[^}]*pointer-events:\s*none/);
  });

  it("the footer keeps the slide name, the shortcuts and the zoom only", () => {
    mount();
    const footer = screen.getByTestId("editor-footer");
    expect(within(footer).getByRole("textbox", { name: "Tên slide" })).toBeTruthy();
    expect(within(footer).getByRole("button", { name: "Phím tắt" })).toBeTruthy();
    expect(within(footer).getByRole("group", { name: "Thu phóng" })).toBeTruthy();
    expect(within(footer).queryByRole("status")).toBeNull();
  });

  it("Escape with a colour panel open closes the panel and keeps the element selected", () => {
    mount();
    click("t1");
    fireEvent.click(screen.getByRole("button", { name: "Màu chữ" }));
    expect(screen.getByRole("group", { name: "Màu chữ" })).toBeTruthy();
    fireEvent.keyDown(document.querySelector('[data-testid="editor-stage"]') as HTMLElement, { key: "Escape" });
    expect(screen.queryByRole("group", { name: "Màu chữ" })).toBeNull();
    expect(screen.getByRole("toolbar", { name: "Chỉnh phần tử đang chọn" })).toBeTruthy();
    // A second Escape, with no panel open, deselects as before.
    fireEvent.keyDown(document.querySelector('[data-testid="editor-stage"]') as HTMLElement, { key: "Escape" });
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

  it("Ctrl+wheel on the workspace zooms and keeps the page from zooming; at fit a plain wheel scrolls the page", async () => {
    mount();
    const work = document.querySelector('[data-testid="editor-workspace"]') as HTMLElement;
    const up = new WheelEvent("wheel", { deltaY: -100, ctrlKey: true, bubbles: true, cancelable: true });
    act(() => { work.dispatchEvent(up); });
    expect(up.defaultPrevented).toBe(true);
    await waitFor(() => expect(lastStage().scaleX).toBeGreaterThan(0.5625));
    const zoomed = lastStage().scaleX as number;
    act(() => { work.dispatchEvent(new WheelEvent("wheel", { deltaY: 100, ctrlKey: true, bubbles: true, cancelable: true })); });
    await waitFor(() => expect(lastStage().scaleX).toBeLessThan(zoomed));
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
    const root = document.querySelector('[data-testid="editor-stage"]') as HTMLElement;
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

describe("CanvasSlideEditor: font menu", () => {
  const openMenu = () => fireEvent.click(screen.getByRole("button", { name: "Chọn phông chữ" }));

  it("hover shows the face on the slide without an edit; leaving restores; picking writes one edit", () => {
    vi.useFakeTimers();
    const { onChange } = mount(slideWith([text("t1")]), { usedFonts: ["MALI"] });
    click("t1");
    const drawn = () => registry.textFaces.at(-1)!;
    openMenu();
    expect(within(screen.getByRole("group", { name: "Đang dùng trong bài" })).getByRole("option", { name: "Mali" })).toBeTruthy();
    fireEvent.mouseEnter(screen.getAllByRole("option", { name: "Lora" })[0]);
    act(() => { vi.advanceTimersByTime(150); });
    expect(drawn()).toContain("Lora");
    fireEvent.mouseLeave(screen.getByRole("listbox"));
    expect(drawn()).toContain("Be Vietnam Pro");
    expect(onChange).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("option", { name: "Lora" }));
    expect(onChange).toHaveBeenCalledTimes(1);
    expect((onChange.mock.calls[0][0].blocks[0] as CanvasBlock).elements[0]).toMatchObject({ font_family: "LORA", font: "SERIF" });
    vi.useRealTimers();
  });
});

describe("CanvasSlideEditor: text styling", () => {
  const elements = (onChange: ReturnType<typeof vi.fn>) => (onChange.mock.calls.at(-1)![0].blocks[0] as CanvasBlock).elements;

  it("a font change grows the box in the same edit", () => {
    const { onChange } = mount(slideWith([text("t1")]));
    click("t1");
    fireEvent.click(screen.getByRole("button", { name: "Chọn phông chữ" }));
    fireEvent.click(screen.getByRole("option", { name: "Lora" }));
    expect(onChange).toHaveBeenCalledTimes(1);
    expect(elements(onChange)[0]).toMatchObject({ font_family: "LORA", h: 300, w: 200 });
  });

  it("two selected texts are styled together in one edit", () => {
    const { onChange } = mount(slideWith([text("t1"), text("t2", 600)]));
    click("t1");
    click("t2", true);
    fireEvent.click(screen.getByRole("button", { name: "Gạch ngang" }));
    expect(onChange).toHaveBeenCalledTimes(1);
    expect(elements(onChange)).toMatchObject([{ strike: true }, { strike: true }]);
  });

  it("Ctrl+A selects the slide's elements even when focus is nowhere, but not while typing", () => {
    mount(slideWith([text("t1"), shape]));
    const inField = fireEvent.keyDown(screen.getByRole("textbox", { name: "Tên slide" }), { key: "a", ctrlKey: true });
    expect(inField).toBe(true);
    let prevented = false;
    act(() => { prevented = !fireEvent.keyDown(document.body, { key: "a", ctrlKey: true }); });
    expect(prevented).toBe(true);
    expect(screen.getByRole("toolbar", { name: "Chỉnh 2 phần tử đang chọn" })).toBeTruthy();
  });
});
