import { act, cleanup, createEvent, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

const registry = vi.hoisted(() => ({ props: {} as Record<string, Record<string, unknown>> }));
vi.mock("react-konva", () => {
  const node = (kind: string) => {
    const Node = ({ children, ...props }: Record<string, unknown> & { children?: ReactNode }) => {
      if (typeof props.id === "string") registry.props[props.id] = props;
      return <div data-konva={kind}>{children}</div>;
    };
    return Node;
  };
  return Object.fromEntries(["Stage", "Layer", "Group", "Rect", "Ellipse", "Line", "Arrow", "Star", "RegularPolygon", "Text", "Image", "Transformer"].map((k) => [k, node(k)]));
});
vi.mock("../useCanvasImage", () => ({ useCanvasImage: () => null }));
vi.mock("../ImagePicker", async (importOriginal) => ({
  ...await importOriginal<typeof import("../ImagePicker")>(),
  readAspect: vi.fn(async (_file: File, onSize?: (size: { w: number; h: number }) => void) => { onSize?.({ w: 400, h: 200 }); return 2; }),
}));

import { teacherPresentationApi } from "../../../../shared/api/teacherPresentationApi";
import { CanvasSlideEditor, type CanvasSlide } from "../CanvasSlideEditor";
import { clearEditorMemory, ELEMENT_CLIPBOARD_TYPE } from "../canvasEditorMemory";
import { ELEMENT_CLIPBOARD_MESSAGES, writeElementClipboard } from "../elementClipboard";
import { forgetViews } from "../canvasZoom";
import { newImage, newShape } from "../canvasModel";
import { PASTE_NEEDS_FREE_NOTICE, type CanvasBlock, type CanvasElement } from "../canvasTypes";

/* The workspace is a 1000x600 box at client (100, 50): jsdom has no layout (same technique as the drop-geometry suite). */
const WORK = { left: 100, top: 50, w: 1000, h: 600 };
const rect = (left: number, top: number, width: number, height: number) => ({ left, top, width, height, right: left + width, bottom: top + height, x: left, y: top, toJSON: () => ({}) }) as DOMRect;
const panOf = () => {
  const box = document.querySelector('[data-testid="editor-stage-box"]') as HTMLElement;
  const m = /translate\((-?[\d.]+)px,\s*(-?[\d.]+)px\)/.exec(box.style.transform);
  return m ? { x: Number(m[1]), y: Number(m[2]) } : { x: 0, y: 0 };
};
const saved = {
  rect: Element.prototype.getBoundingClientRect,
  cw: Object.getOwnPropertyDescriptor(HTMLElement.prototype, "clientWidth"),
  ch: Object.getOwnPropertyDescriptor(HTMLElement.prototype, "clientHeight"),
};
beforeAll(() => {
  Object.defineProperty(HTMLElement.prototype, "clientWidth", { configurable: true, get(this: HTMLElement) { return this.dataset.testid === "editor-workspace" ? WORK.w : 0; } });
  Object.defineProperty(HTMLElement.prototype, "clientHeight", { configurable: true, get(this: HTMLElement) { return this.dataset.testid === "editor-workspace" ? WORK.h : 0; } });
  Element.prototype.getBoundingClientRect = function (this: Element) {
    if (this.getAttribute("data-testid") === "editor-workspace") return rect(WORK.left, WORK.top, WORK.w, WORK.h);
    if (this.getAttribute("data-testid") === "editor-stage") {
      const pan = panOf();
      return rect(WORK.left + pan.x, WORK.top + pan.y, parseFloat((this as HTMLElement).style.width) || 0, parseFloat((this as HTMLElement).style.height) || 0);
    }
    return rect(0, 0, 0, 0);
  };
});
afterAll(() => {
  Element.prototype.getBoundingClientRect = saved.rect;
  if (saved.cw) Object.defineProperty(HTMLElement.prototype, "clientWidth", saved.cw);
  if (saved.ch) Object.defineProperty(HTMLElement.prototype, "clientHeight", saved.ch);
});
beforeEach(() => { registry.props = {}; clearEditorMemory(); forgetViews(); });
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

const shape = (id: string, x = 100): CanvasElement => ({ ...newShape("RECT"), id, x, y: 100, w: 100, h: 100 });
const slideOf = (elements: CanvasElement[], layout = "FREE"): CanvasSlide => ({ slide_id: "s-1", title: "Trang", layout, blocks: [{ type: "CANVAS", background: "#FFFFFF", elements } as CanvasBlock] });
const elementsOf = (patch: { blocks?: unknown[] }) => (patch.blocks?.[0] as CanvasBlock).elements;
const work = () => document.querySelector('[data-testid="editor-workspace"]') as HTMLElement;
const stageEl = () => document.querySelector('[data-testid="editor-stage"]') as HTMLElement;
const shell = () => screen.getByTestId("editor-canvas-shell");
const scale = () => (parseFloat(stageEl().style.width) || 0) / 1280;
const stageAt = (clientX: number, clientY: number) => ({ x: (clientX - WORK.left - panOf().x) / scale(), y: (clientY - WORK.top - panOf().y) / scale() });
const notice = () => screen.getByRole("status", { name: "Thông báo trang tự do" });
const overlay = () => screen.getByTestId("editor-drop-overlay");
const select = (id: string) => act(() => (registry.props[`hit:${id}`].onClick as (e: unknown) => void)({ evt: { shiftKey: false } }));
const png = (name = "mèo.png") => new File(["x"], name, { type: "image/png" });
function mount(slide: CanvasSlide, occurrenceId = "o", showTitle = true) {
  const onChange = vi.fn();
  const utils = render(<CanvasSlideEditor slide={slide} occurrenceId={occurrenceId} layout="fill" showTitle={showTitle} onChange={onChange} />);
  return { ...utils, onChange };
}
const clipboardData = (types: Record<string, string>, files: File[] = []) => ({
  files, types: Object.keys(types), getData: (type: string) => types[type] ?? "", setData: vi.fn(),
});

describe("file-drop overlay", () => {
  const dragWith = (types: string[]) => ({ dataTransfer: { types, files: [] } });

  it("shows on dragenter with Files, stays steady across child enter/leave pairs and hides once the pointer leaves", () => {
    mount(slideOf([]));
    expect(overlay().hidden).toBe(true);
    fireEvent.dragEnter(shell(), dragWith(["Files"]));
    expect(overlay().hidden).toBe(false);
    expect(overlay().textContent).toContain("Thả ảnh vào đây");
    // The browser fires enter(child) before leave(parent): the overlay must not blink off between them.
    fireEvent.dragEnter(stageEl(), dragWith(["Files"]));
    fireEvent.dragLeave(shell(), dragWith(["Files"]));
    expect(overlay().hidden).toBe(false);
    fireEvent.dragLeave(stageEl(), dragWith(["Files"]));
    expect(overlay().hidden).toBe(true);
  });

  it("ignores drags that carry no files (library drags and text)", () => {
    mount(slideOf([]));
    fireEvent.dragEnter(shell(), dragWith(["text/plain"]));
    expect(overlay().hidden).toBe(true);
  });

  it("hides on drop and on Escape, and Escape does not also clear the selection", () => {
    mount(slideOf([shape("a")]));
    select("a");
    fireEvent.dragEnter(shell(), dragWith(["Files"]));
    fireEvent.keyDown(window, { key: "Escape" });
    expect(overlay().hidden).toBe(true);
    expect(document.querySelector('[data-testid="editor-ctxbar"]')?.getAttribute("data-kind")).toBe("shape");
    fireEvent.dragEnter(shell(), dragWith(["Files"]));
    fireEvent.drop(work(), { dataTransfer: { types: ["Files"], files: [] } });
    expect(overlay().hidden).toBe(true);
  });

  it("is announced politely, never blocks the pointer, and says what is accepted", () => {
    mount(slideOf([]));
    fireEvent.dragEnter(shell(), dragWith(["Files"]));
    expect(overlay().getAttribute("aria-live")).toBe("polite");
    expect(overlay().textContent).toContain("JPG, PNG hoặc WebP, tối đa 20 MB mỗi ảnh");
  });
});

describe("pasting and dropping pictures in the editor", () => {
  it("pastes an image at the last pointer position inside the stage, named anh-da-dan with the alt text Ảnh đã dán", async () => {
    const upload = vi.spyOn(teacherPresentationApi, "uploadImage").mockResolvedValue("asset-1");
    const { onChange } = mount(slideOf([]));
    const target = { x: WORK.left + 300, y: WORK.top + 200 };
    fireEvent.pointerMove(work(), { clientX: target.x, clientY: target.y });
    fireEvent.paste(stageEl(), { clipboardData: clipboardData({}, [png("image.png")]) });
    await waitFor(() => expect(onChange).toHaveBeenCalledTimes(1));
    expect(upload.mock.calls[0][0].name).toBe("anh-da-dan.png");
    const [image] = elementsOf(onChange.mock.calls[0][0]);
    expect(image).toMatchObject({ type: "IMAGE", alt_text: "Ảnh đã dán", asset_ref: "asset-1" });
    const expected = stageAt(target.x, target.y);
    expect(Math.abs(image.x + image.w / 2 - expected.x)).toBeLessThanOrEqual(1);
    expect(Math.abs(image.y + image.h / 2 - expected.y)).toBeLessThanOrEqual(1);
  });

  it("pastes an image at the centre of the view when the pointer is not over the stage", async () => {
    vi.spyOn(teacherPresentationApi, "uploadImage").mockResolvedValue("asset-1");
    const { onChange } = mount(slideOf([]));
    fireEvent.pointerMove(work(), { clientX: WORK.left + 300, clientY: WORK.top + 200 });
    fireEvent.pointerLeave(work());
    fireEvent.paste(stageEl(), { clipboardData: clipboardData({}, [png()]) });
    await waitFor(() => expect(onChange).toHaveBeenCalledTimes(1));
    const [image] = elementsOf(onChange.mock.calls[0][0]);
    const centre = stageAt(WORK.left + WORK.w / 2, WORK.top + WORK.h / 2);
    expect(Math.abs(image.x + image.w / 2 - centre.x)).toBeLessThanOrEqual(1);
    expect(Math.abs(image.y + image.h / 2 - centre.y)).toBeLessThanOrEqual(1);
  });

  it("drops several pictures with a +24px cascade, one history entry, and announces how many were added", async () => {
    vi.spyOn(teacherPresentationApi, "uploadImage").mockImplementation(async (file) => `asset-${file.name}`);
    const { onChange } = mount(slideOf([]));
    const target = { x: WORK.left + 500, y: WORK.top + 300 };
    const event = createEvent.drop(work(), { dataTransfer: { files: [png("a.png"), png("b.png")], types: ["Files"] } });
    Object.defineProperty(event, "clientX", { value: target.x });
    Object.defineProperty(event, "clientY", { value: target.y });
    fireEvent(work(), event);
    await waitFor(() => expect(onChange).toHaveBeenCalledTimes(1));
    const [first, second] = elementsOf(onChange.mock.calls[0][0]);
    expect(second.x - first.x).toBeCloseTo(24);
    expect(second.y - first.y).toBeCloseTo(24);
    await waitFor(() => expect(notice().textContent).toMatch(/Đã thêm 2 ảnh/));
  });

  it("a 58-element slide takes 2 of 5 dropped pictures and names the 3 it left out", async () => {
    const upload = vi.spyOn(teacherPresentationApi, "uploadImage").mockImplementation(async (file) => `asset-${file.name}`);
    const filler = Array.from({ length: 58 }, (_, i) => ({ ...shape(`f${i}`), x: (i % 10) * 20, y: Math.floor(i / 10) * 20, w: 16, h: 16 }));
    const { onChange } = mount(slideOf(filler));
    const files = ["a", "b", "c", "d", "e"].map((name) => png(`${name}.png`));
    fireEvent.drop(work(), { dataTransfer: { files, types: ["Files"] } });
    await waitFor(() => expect(onChange).toHaveBeenCalledTimes(1));
    expect(upload).toHaveBeenCalledTimes(2);
    expect(elementsOf(onChange.mock.calls[0][0])).toHaveLength(60);
    for (const name of ["c.png", "d.png", "e.png"]) expect(notice().textContent).toContain(name);
  });

  it("shows a placeholder frame on the slide while a picture uploads, then removes it", async () => {
    let finish!: (asset: string) => void;
    vi.spyOn(teacherPresentationApi, "uploadImage").mockImplementation(() => new Promise<string>((resolve) => { finish = resolve; }));
    const { onChange } = mount(slideOf([]));
    fireEvent.drop(work(), { dataTransfer: { files: [png()], types: ["Files"] } });
    const frame = await screen.findByTestId("editor-upload-placeholder");
    expect(frame.getAttribute("data-state")).toBe("uploading");
    expect(screen.getByRole("progressbar", { name: /Tiến độ tải mèo\.png/ })).toBeTruthy();
    await act(async () => { finish("asset-1"); });
    await waitFor(() => expect(onChange).toHaveBeenCalledTimes(1));
    expect(screen.queryByTestId("editor-upload-placeholder")).toBeNull();
  });
});

describe("the element clipboard in the editor", () => {
  const copiedImage = (source: { asset_ref: string } | { photo_id: string }) => newImage(source, "Ảnh", 1);

  it("refuses the whole paste into another lesson when one image is an upload (asset_ref) and says why", () => {
    writeElementClipboard({ v: 1, kind: "sketch2life-elements", occurrenceId: "lesson-A", slideId: "s-9", copiedAt: 1,
      elements: [shape("a"), copiedImage({ asset_ref: "upl_1" })] });
    const { onChange } = mount(slideOf([]), "lesson-B");
    fireEvent.paste(stageEl(), { clipboardData: clipboardData({ [ELEMENT_CLIPBOARD_TYPE]: "1" }) });
    expect(notice().textContent).toBe(ELEMENT_CLIPBOARD_MESSAGES.FOREIGN_ASSET);
    expect(onChange).not.toHaveBeenCalled();
  });

  it("pastes photo_id images into another lesson at identical coordinates on another slide", () => {
    const image = { ...copiedImage({ photo_id: "photo-1" }), x: 321, y: 123 };
    writeElementClipboard({ v: 1, kind: "sketch2life-elements", occurrenceId: "lesson-A", slideId: "s-9", copiedAt: 1, elements: [image] });
    const { onChange } = mount(slideOf([]), "lesson-B");
    fireEvent.paste(stageEl(), { clipboardData: clipboardData({ [ELEMENT_CLIPBOARD_TYPE]: "1" }) });
    expect(onChange).toHaveBeenCalledTimes(1);
    expect(elementsOf(onChange.mock.calls[0][0])[0]).toMatchObject({ photo_id: "photo-1", x: 321, y: 123 });
  });

  it.each([
    ["corrupt", "{not json", ELEMENT_CLIPBOARD_MESSAGES.CORRUPT],
    ["newer", JSON.stringify({ v: 2, kind: "sketch2life-elements" }), ELEMENT_CLIPBOARD_MESSAGES.NEWER_VERSION],
    ["oversize", "x".repeat(300 * 1024), ELEMENT_CLIPBOARD_MESSAGES.TOO_LARGE],
  ])("refuses a %s payload with a visible message", (_name, raw, message) => {
    localStorage.setItem("sketch2life.elements.clipboard", raw);
    const { onChange } = mount(slideOf([]));
    fireEvent.paste(stageEl(), { clipboardData: clipboardData({ [ELEMENT_CLIPBOARD_TYPE]: "1" }) });
    expect(notice().textContent).toBe(message);
    expect(onChange).not.toHaveBeenCalled();
  });

  it("survives a remount: copy, unmount, mount again, paste with +20 on the same slide", () => {
    const first = mount(slideOf([shape("a", 100)]));
    select("a");
    fireEvent.copy(stageEl(), { clipboardData: clipboardData({}) });
    first.unmount();
    registry.props = {};
    const second = mount(slideOf([shape("a", 100)]));
    fireEvent.paste(stageEl(), { clipboardData: clipboardData({ [ELEMENT_CLIPBOARD_TYPE]: "1" }) });
    expect(second.onChange).toHaveBeenCalledTimes(1);
    const pasted = elementsOf(second.onChange.mock.calls[0][0]);
    expect(pasted).toHaveLength(2);
    expect(pasted[1].x).toBe(120);
    expect(pasted[1].y).toBe(120);
  });

  it("a block slide refuses the paste with the free-slide notice", () => {
    writeElementClipboard({ v: 1, kind: "sketch2life-elements", occurrenceId: "o", slideId: "s-9", copiedAt: 1, elements: [shape("a")] });
    const { onChange } = mount(slideOf([], "TEXT"));
    fireEvent.paste(stageEl(), { clipboardData: clipboardData({ [ELEMENT_CLIPBOARD_TYPE]: "1" }) });
    expect(notice().textContent).toContain(PASTE_NEEDS_FREE_NOTICE);
    expect(onChange).not.toHaveBeenCalled();
  });
});

describe("Dán tại vị trí con trỏ", () => {
  it("pastes the copied elements centred on the last pointer position inside the stage", () => {
    writeElementClipboard({ v: 1, kind: "sketch2life-elements", occurrenceId: "o", slideId: "s-1", copiedAt: 1, elements: [shape("a", 0)] });
    const { onChange } = mount(slideOf([shape("b", 700)]), "o", false);
    select("b");
    const target = { x: WORK.left + 400, y: WORK.top + 250 };
    fireEvent.pointerMove(work(), { clientX: target.x, clientY: target.y });
    fireEvent.click(screen.getByRole("button", { name: "Thao tác phần tử" }));
    fireEvent.click(within(screen.getByRole("menu")).getByRole("menuitem", { name: "Dán tại vị trí con trỏ" }));
    expect(onChange).toHaveBeenCalledTimes(1);
    const pasted = elementsOf(onChange.mock.calls[0][0]).find(({ id }) => id !== "b" && id !== "a")!;
    const expected = stageAt(target.x, target.y);
    expect(Math.abs(pasted.x + pasted.w / 2 - expected.x)).toBeLessThanOrEqual(1);
    expect(Math.abs(pasted.y + pasted.h / 2 - expected.y)).toBeLessThanOrEqual(1);
  });
});
