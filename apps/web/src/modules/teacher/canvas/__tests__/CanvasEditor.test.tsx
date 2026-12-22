import { act, fireEvent, render, waitFor, within } from "@testing-library/react";
import { useState, type ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

type FakeKonva = { position: ReturnType<typeof vi.fn>; points: ReturnType<typeof vi.fn>; visible: ReturnType<typeof vi.fn>; batchDraw: ReturnType<typeof vi.fn>; getLayer: () => { batchDraw: ReturnType<typeof vi.fn> } };
const registry = vi.hoisted(() => ({ props: {} as Record<string, Record<string, unknown>>, transformer: {} as Record<string, unknown>, nodes: {} as Record<string, FakeKonva>, renders: {} as Record<string, number> }));
vi.mock("react-konva", async () => {
  const { useLayoutEffect } = await import("react");
  const node = (kind: string) => {
    const Node = ({ children, ref, ...props }: Record<string, unknown> & { children?: ReactNode; ref?: unknown }) => {
      if (typeof props.id === "string") registry.props[props.id] = { ...props, ref };
      if (kind === "Transformer") registry.transformer = props;
      registry.renders[kind] = (registry.renders[kind] ?? 0) + 1;
      // Drawn groups and guide lines get a fake Konva node so imperative updates can be observed.
      useLayoutEffect(() => {
        if ((kind !== "Group" && kind !== "Line") || !ref || typeof props.id !== "string") return undefined;
        const batchDraw = vi.fn();
        const fake = { position: vi.fn(), points: vi.fn(), visible: vi.fn(), batchDraw, getLayer: () => ({ batchDraw }) };
        registry.nodes[props.id] = fake;
        const assign = (n: unknown) => { if (typeof ref === "function") ref(n); else (ref as { current: unknown }).current = n; };
        assign(fake);
        return () => assign(null);
        // eslint-disable-next-line react-hooks/exhaustive-deps
      }, []);
      return <div data-konva={kind} data-id={props.id as string} data-listening={props.listening === false ? "false" : undefined}>{children}</div>;
    };
    return Node;
  };
  return Object.fromEntries(["Stage", "Layer", "Group", "Rect", "Ellipse", "Line", "Arrow", "Star", "RegularPolygon", "Text", "Image", "Transformer"].map((k) => [k, node(k)]));
});
vi.mock("../useCanvasImage", () => ({ useCanvasImage: () => null }));
vi.mock("../thumbnailRender", () => ({ renderSnapshot: async () => new Blob(["jpeg"], { type: "image/jpeg" }) }));

import { CanvasEditor } from "../CanvasEditor";
import { Filmstrip } from "../Filmstrip";
import { resetThumbnailQueueForTests, thumbnailQueue } from "../thumbnailQueue";
import { clearEditorMemory, copyToClipboard } from "../canvasEditorMemory";
import type { CanvasBlock } from "../canvasTypes";

const canvas: CanvasBlock = {
  type: "CANVAS", background: "#FFFFFF",
  elements: [
    { id: "t1", type: "TEXT", x: 100, y: 100, w: 200, h: 100, rotation: 0, text: "a", font: "SANS", font_size: 32, bold: false, italic: false, align: "left", color: "#000000" },
    { id: "i1", type: "IMAGE", x: 500, y: 300, w: 200, h: 100, rotation: 0, asset_ref: "upl_1", alt_text: "" },
    { id: "w1", type: "WIDGET", x: 700, y: 50, w: 300, h: 200, rotation: 0, block: { type: "PHOTO", photo_id: "p" } as never },
  ],
};

function mount(selected: string | string[] | null = null, extra: Record<string, unknown> = {}) {
  const selectedIds = selected === null ? [] : Array.isArray(selected) ? selected : [selected];
  const onChange = vi.fn();
  const onSelect = vi.fn();
  const onEditText = vi.fn();
  const utils = render(
    <CanvasEditor canvas={canvas} occurrenceId="o" width={1280} onChange={onChange} selectedIds={selectedIds} onSelect={onSelect} renderWidget={() => <span>wd</span>} onEditText={onEditText} {...extra} />,
  );
  return { ...utils, onChange, onSelect, onEditText };
}
const hit = (id: string) => registry.props[`hit:${id}`] as Record<string, (e: unknown) => void>;
const fakeNode = (o: Record<string, number>) => {
  const n = { ...o, scaleSet: [] as number[], x: () => o.x, y: () => o.y, scaleX: (v?: number) => { if (v !== undefined) n.scaleSet.push(v); return o.scaleX ?? 1; }, scaleY: (v?: number) => { if (v !== undefined) n.scaleSet.push(v); return o.scaleY ?? 1; }, rotation: (v?: number) => { if (v !== undefined) n.rotationSet.push(v); return o.rotation ?? 0; }, rotationSet: [] as number[], position: vi.fn() };
  return n;
};

describe("CanvasEditor", () => {
  beforeEach(() => { registry.props = {}; registry.transformer = {}; registry.nodes = {}; registry.renders = {}; clearEditorMemory(); });

  it("click selects an element and background click clears", () => {
    const { onSelect } = mount();
    hit("t1").onClick({});
    expect(onSelect).toHaveBeenCalledWith(["t1"]);
    (registry.props["canvas-bg"] as Record<string, (e: unknown) => void>).onClick({});
    expect(onSelect).toHaveBeenLastCalledWith([]);
  });

  it("drag end writes the snapped clamped box with merge key move:<id>", () => {
    const { onChange } = mount("t1");
    // centre x 743 => left edge 643, within 8 of the stage centre line 640
    const node = fakeNode({ x: 1280 / 2 + 3 + 100, y: 150 });
    hit("t1").onDragEnd({ target: node });
    const [next, key] = onChange.mock.calls[0];
    expect(key).toBe("move:t1");
    const el = next.elements.find((e: { id: string }) => e.id === "t1");
    expect(el.x).toBe(640);
    expect(el.y).toBe(100);
    expect(el.w).toBe(200);
  });

  it("drag end puts the dragged node back on the committed (snapped or clamped) centre", () => {
    // When the committed value equals the old prop, React does not re-apply x/y, so the node must be moved by hand.
    mount("t1");
    const snapped = fakeNode({ x: 1280 / 2 + 3 + 100, y: 150 });
    hit("t1").onDragEnd({ target: snapped });
    expect(snapped.position).toHaveBeenLastCalledWith({ x: 740, y: 150 });
    const clamped = fakeNode({ x: 99999, y: -99999 });
    hit("t1").onDragEnd({ target: clamped });
    expect(clamped.position).toHaveBeenLastCalledWith({ x: 2660, y: -1230 });
  });

  it("transform end puts the node on the committed (clamped) centre and rotation, even when the box did not change", () => {
    // Shrunk below the 8-unit minimum: the clamped box differs from the node's own centre and rotation.
    mount("t1");
    const node = fakeNode({ x: 200, y: 150, scaleX: 0.01, scaleY: 0.01, rotation: 370 });
    hit("t1").onTransformEnd({ target: node });
    expect(node.position).toHaveBeenLastCalledWith({ x: 203, y: 153.5 });
    expect(node.rotationSet.at(-1)).toBe(10);
  });

  it("Task 25: a selection under 30px on screen (10% zoom) has no resize handles to cover it; a right-click on the frame opens the menu", () => {
    // t1 is 200x100: 20x10 px at 10%, 200x100 px at 100%.
    const { unmount } = mount("t1", { width: 128 });
    expect(registry.transformer.resizeEnabled).toBe(false);
    expect(registry.transformer.rotateEnabled).toBe(true);
    act(() => (registry.transformer.onContextMenu as (e: unknown) => void)({ evt: { preventDefault: () => {}, clientX: 5, clientY: 5 } }));
    expect(document.querySelector('[role="menu"]')).not.toBeNull();
    expect((Array.from(document.querySelectorAll('[role="menuitem"]')).find((b) => b.textContent === "Xóa") as HTMLButtonElement).disabled).toBe(false);
    unmount();
    mount("t1", { width: 1280 });
    expect(registry.transformer.resizeEnabled).toBe(true);
  });

  it("a disabled editor cannot drag or transform, and a late drop goes back to the element's place", () => {
    const { onChange } = mount("t1", { disabled: true });
    expect(registry.props["hit:t1"].draggable).toBe(false);
    expect(registry.transformer.resizeEnabled).toBe(false);
    expect(registry.transformer.rotateEnabled).toBe(false);
    const dropped = fakeNode({ x: 900, y: 600 });
    hit("t1").onDragEnd({ target: dropped });
    expect(dropped.position).toHaveBeenLastCalledWith({ x: 200, y: 150 });
    const scaled = fakeNode({ x: 300, y: 250, scaleX: 2, scaleY: 3, rotation: 45 });
    hit("t1").onTransformEnd({ target: scaled });
    expect(scaled.position).toHaveBeenLastCalledWith({ x: 200, y: 150 });
    expect(scaled.rotationSet.at(-1)).toBe(0);
    expect(scaled.scaleSet).toEqual([1, 1]);
    expect(onChange).not.toHaveBeenCalled();
  });

  it("drag end far off stage is clamped", () => {
    const { onChange } = mount("t1");
    hit("t1").onDragEnd({ target: fakeNode({ x: 99999, y: -99999 }) });
    const el = onChange.mock.calls[0][0].elements[0];
    expect(el.x).toBe(2560);
    expect(el.y).toBe(-1280);
  });

  it("transform end folds scale into size, converts centre to top-left and resets scale", () => {
    const { onChange } = mount("t1");
    const node = fakeNode({ x: 300, y: 250, scaleX: 2, scaleY: 3, rotation: 45 });
    hit("t1").onTransformEnd({ target: node });
    const [next, key] = onChange.mock.calls[0];
    const el = next.elements[0];
    expect(el.w).toBe(400);
    expect(el.h).toBe(300);
    expect(el.x).toBe(100);
    expect(el.y).toBe(100);
    expect(el.rotation).toBe(45);
    expect(key).toBe("resize:t1");
    expect(node.scaleSet).toEqual([1, 1]);
  });

  it("keeps ratio for IMAGE, WIDGET but not TEXT", () => {
    mount("i1");
    expect(registry.transformer.keepRatio).toBe(true);
    mount("t1");
    expect(registry.transformer.keepRatio).toBe(false);
  });

  it("double click on TEXT asks to edit and on IMAGE to crop; on others does nothing", () => {
    const { onEditText } = mount();
    hit("t1").onDblClick({});
    expect(onEditText).toHaveBeenCalledWith("t1");
    hit("w1").onDblClick({});
    expect(onEditText).toHaveBeenCalledTimes(1);
    hit("i1").onDblClick({});
    expect(onEditText).toHaveBeenLastCalledWith("i1");
  });

  it("widgets are selected and dragged through their hit rect; HTML widget overlays do not eat pointer events", () => {
    const { container, onSelect, onChange } = mount();
    expect(container.querySelector("style")?.textContent).toContain("[data-widget]{pointer-events:none}");
    expect(container.querySelector("[data-widget-frame]")).toBeNull();
    hit("w1").onClick({});
    expect(onSelect).toHaveBeenCalledWith(["w1"]);
    hit("w1").onDragEnd({ target: fakeNode({ x: 900, y: 200 }) });
    expect(onChange.mock.calls[0][1]).toBe("move:w1");
    expect(onChange.mock.calls[0][0].elements[2].x).toBe(750);
  });

  it("keeps ratio for WIDGET and VIDEO too", () => {
    mount("w1");
    expect(registry.transformer.keepRatio).toBe(true);
  });

  it("disables flipping and never produces a negative size", () => {
    const { onChange } = mount("t1");
    expect(registry.transformer.flipEnabled).toBe(false);
    hit("t1").onTransformEnd({ target: fakeNode({ x: 300, y: 250, scaleX: -2, scaleY: 0.0001 }) });
    const el = onChange.mock.calls[0][0].elements[0];
    expect(el.w).toBe(400);
    expect(el.h).toBe(8);
  });

  it("previews while dragging or transforming without touching history", () => {
    const { onChange } = mount("t1");
    // Drag: the drawn group moves imperatively; React props stay on the committed canvas (no state during dragmove).
    act(() => hit("t1").onDragMove({ target: fakeNode({ x: 500, y: 400 }) }));
    expect(registry.nodes.t1.position).toHaveBeenLastCalledWith({ x: 500, y: 400 });
    expect(registry.props.t1.x).toBe(200);
    expect(onChange).not.toHaveBeenCalled();
    act(() => hit("t1").onTransform({ target: fakeNode({ x: 300, y: 250, scaleX: 2, scaleY: 1 }) }));
    expect(registry.props.t1.width).toBe(400);
    expect(onChange).not.toHaveBeenCalled();
    act(() => hit("t1").onDragEnd({ target: fakeNode({ x: 500, y: 400 }) }));
    expect(onChange).toHaveBeenCalledTimes(1);
    expect(registry.props.t1.x).toBe(200); // preview cleared: committed canvas (x 100 + w/2)
    // The drawn node goes back on the committed box; the parent's commit then moves it through props.
    expect(registry.nodes.t1.position).toHaveBeenLastCalledWith({ x: 200, y: 150 });
  });

  it("dragmove commits no React state: the stage does not re-render while dragging", () => {
    const { onChange } = mount("t1");
    act(() => hit("t1").onDragStart({ target: fakeNode({ x: 200, y: 150 }), evt: {} }));
    const before = registry.renders.Stage;
    for (let i = 0; i < 20; i += 1) act(() => hit("t1").onDragMove({ target: fakeNode({ x: 200 + i * 10, y: 150 + i * 5 }), evt: {} }));
    expect(registry.renders.Stage).toBe(before);
    expect(onChange).not.toHaveBeenCalled();
    expect(registry.nodes.t1.batchDraw).toHaveBeenCalled();
  });

  it("snap guides are drawn imperatively while dragging and hidden on drop", () => {
    mount("t1");
    // Centre of t1 lands 2 units right of the slide centre: the vertical centre guide shows at x = 640.
    act(() => hit("t1").onDragMove({ target: fakeNode({ x: 642, y: 150 }), evt: {} }));
    const guide = registry.nodes["guide-v"];
    expect(guide.visible).toHaveBeenLastCalledWith(true);
    expect(guide.points).toHaveBeenLastCalledWith([640, 0, 640, 720]);
    expect(registry.props["guide-v"].listening).toBe(false);
    act(() => hit("t1").onDragEnd({ target: fakeNode({ x: 642, y: 150 }), evt: {} }));
    expect(guide.visible).toHaveBeenLastCalledWith(false);
  });

  it("uses at most 3 layers: static background and content do not listen, the overlay holds hits, guides and the Transformer", () => {
    const { container } = mount("t1");
    const layers = Array.from(container.querySelectorAll('[data-konva="Layer"]'));
    expect(layers.length).toBeLessThanOrEqual(3);
    const overlay = layers.at(-1)!;
    for (const layer of layers.slice(0, -1)) expect(layer.getAttribute("data-listening")).toBe("false");
    expect(overlay.querySelector('[data-konva="Transformer"]')).not.toBeNull();
    expect(overlay.querySelector('[data-id="hit:t1"]')).not.toBeNull();
    expect(overlay.querySelector('[data-id="guide-v"]')).not.toBeNull();
    expect(layers[0].querySelector('[data-konva="Group"]')).toBeNull(); // the background layer holds only the background
  });

  it("Delete and arrows call preventDefault", () => {
    const { container } = mount("t1");
    expect(fireEvent.keyDown(container.firstChild as HTMLElement, { key: "Delete" })).toBe(false);
    expect(fireEvent.keyDown(container.firstChild as HTMLElement, { key: "ArrowUp" })).toBe(false);
  });

  it("keys: Delete removes the selected element", () => {
    const { container, onChange, onSelect } = mount("t1");
    fireEvent.keyDown(container.firstChild as HTMLElement, { key: "Delete" });
    expect(onChange.mock.calls[0][0].elements.map((e: { id: string }) => e.id)).toEqual(["i1", "w1"]);
    expect(onSelect).toHaveBeenCalledWith([]);
  });

  it("keys: Shift+Arrow moves 10 with merge key", () => {
    const { container, onChange } = mount("t1");
    fireEvent.keyDown(container.firstChild as HTMLElement, { key: "ArrowRight", shiftKey: true });
    const [next, key] = onChange.mock.calls[0];
    expect(next.elements[0].x).toBe(110);
    expect(key).toBe("nudge:t1");
  });

  it("keys: Ctrl+D selects the copy", () => {
    const { container, onChange, onSelect } = mount("t1");
    fireEvent.keyDown(container.firstChild as HTMLElement, { key: "d", ctrlKey: true });
    const next = onChange.mock.calls[0][0];
    expect(next.elements).toHaveLength(4);
    expect(onSelect).toHaveBeenCalledWith([next.elements[3].id]);
  });

  it("keys: Escape deselects; typing in a textarea is ignored", () => {
    const { container, onChange, onSelect } = mount("t1");
    fireEvent.keyDown(container.firstChild as HTMLElement, { key: "Escape" });
    expect(onSelect).toHaveBeenCalledWith([]);
    onSelect.mockClear();
    const area = document.createElement("textarea");
    (container.firstChild as HTMLElement).appendChild(area);
    fireEvent.keyDown(area, { key: "Delete" });
    fireEvent.keyDown(area, { key: "Escape" });
    expect(onChange).not.toHaveBeenCalled();
    expect(onSelect).not.toHaveBeenCalled();
  });

  it("reports a full canvas instead of throwing on duplicate", () => {
    const full: CanvasBlock = { ...canvas, elements: Array.from({ length: 60 }, (_, i) => ({ ...canvas.elements[0], id: `e${i}` })) as never };
    const onNotice = vi.fn();
    const onChange = vi.fn();
    const { container } = render(<CanvasEditor canvas={full} occurrenceId="o" width={1280} onChange={onChange} selectedIds={["e0"]} onSelect={vi.fn()} onEditText={vi.fn()} onNotice={onNotice} />);
    fireEvent.keyDown(container.firstChild as HTMLElement, { key: "d", ctrlKey: true });
    expect(onChange).not.toHaveBeenCalled();
    expect(onNotice).toHaveBeenCalledWith(expect.stringContaining("60"));
  });

  it("does not report other errors as a full canvas", () => {
    const onNotice = vi.fn();
    const { container } = mount("t1", { onNotice });
    const seen: string[] = [];
    const listener = (e: ErrorEvent) => { seen.push(e.message); e.preventDefault(); };
    window.addEventListener("error", listener);
    const spy = vi.spyOn(globalThis, "structuredClone").mockImplementationOnce(() => { throw new Error("boom"); });
    fireEvent.keyDown(container.firstChild as HTMLElement, { key: "d", ctrlKey: true });
    spy.mockRestore();
    window.removeEventListener("error", listener);
    expect(onNotice).not.toHaveBeenCalled();
    expect(seen.some((m) => m.includes("boom"))).toBe(true);
  });
});

describe("CanvasEditor: many elements at once", () => {
  beforeEach(() => { registry.props = {}; registry.transformer = {}; registry.nodes = {}; registry.renders = {}; clearEditorMemory(); });
  const root = (container: HTMLElement) => container.firstChild as HTMLElement;
  const bg = () => registry.props["canvas-bg"] as Record<string, (e: unknown) => void>;
  const ids = (els: { id: string }[]) => els.map((e) => e.id);

  it("shift-click adds and removes an element; a plain click selects only it", () => {
    const { onSelect } = mount(["t1"]);
    hit("i1").onClick({ evt: { shiftKey: true } });
    expect(onSelect).toHaveBeenLastCalledWith(["t1", "i1"]);
    hit("t1").onClick({ evt: { shiftKey: true } });
    expect(onSelect).toHaveBeenLastCalledWith([]);
    hit("w1").onClick({ evt: { shiftKey: false } });
    expect(onSelect).toHaveBeenLastCalledWith(["w1"]);
  });

  it("a marquee on the empty stage selects only the elements it touches; elements do not start one", () => {
    const { onSelect, container } = mount();
    expect(hit("t1").onMouseDown).toBeUndefined();
    act(() => bg().onMouseDown({ evt: { button: 0, clientX: 50, clientY: 50, shiftKey: false } }));
    act(() => { fireEvent.mouseMove(window, { clientX: 450, clientY: 250 }); });
    expect(container.querySelector("[data-marquee]")).not.toBeNull();
    act(() => { fireEvent.mouseUp(window, { clientX: 450, clientY: 250 }); });
    expect(onSelect).toHaveBeenLastCalledWith(["t1"]);
    expect(container.querySelector("[data-marquee]")).toBeNull();
    // The click that ends the drag on the background must not clear what the marquee chose.
    onSelect.mockClear();
    act(() => bg().onMouseDown({ evt: { button: 0, clientX: 450, clientY: 40, shiftKey: true } }));
    act(() => { fireEvent.mouseMove(window, { clientX: 1100, clientY: 500 }); });
    bg().onClick({ evt: {} });
    act(() => { fireEvent.mouseUp(window, { clientX: 1100, clientY: 500 }); });
    expect(onSelect).toHaveBeenCalledTimes(1);
    expect(onSelect).toHaveBeenLastCalledWith(["i1", "w1"]);
  });

  it("Shift+marquee adds to the selection; the marquee also picks locked elements", () => {
    const { onSelect } = mount(["w1"], { locked: new Set(["t1"]) });
    act(() => bg().onMouseDown({ evt: { button: 0, clientX: 0, clientY: 0, shiftKey: true } }));
    act(() => { fireEvent.mouseMove(window, { clientX: 150, clientY: 150 }); });
    act(() => { fireEvent.mouseUp(window, { clientX: 150, clientY: 150 }); });
    expect(onSelect).toHaveBeenLastCalledWith(["w1", "t1"]);
  });

  it("Ctrl+A selects every element; Escape clears", () => {
    const { container, onSelect } = mount();
    fireEvent.keyDown(root(container), { key: "a", ctrlKey: true });
    expect(onSelect).toHaveBeenLastCalledWith(["t1", "i1", "w1"]);
    fireEvent.keyDown(root(container), { key: "Escape" });
    expect(onSelect).toHaveBeenLastCalledWith([]);
  });

  it("Delete of three elements is one change", () => {
    const { container, onChange, onSelect } = mount(["t1", "i1", "w1"]);
    fireEvent.keyDown(root(container), { key: "Delete" });
    expect(onChange).toHaveBeenCalledTimes(1);
    expect(onChange.mock.calls[0][0].elements).toEqual([]);
    expect(onSelect).toHaveBeenLastCalledWith([]);
  });

  it("nudges every unlocked selected element with one merge key per selection", () => {
    const { container, onChange } = mount(["i1", "t1", "w1"], { locked: new Set(["w1"]) });
    fireEvent.keyDown(root(container), { key: "ArrowRight" });
    fireEvent.keyDown(root(container), { key: "ArrowDown", shiftKey: true });
    const [next, key] = onChange.mock.calls[0];
    expect(next.elements.map((e: { x: number }) => e.x)).toEqual([101, 501, 700]);
    expect(key).toBe("nudge:i1,t1");
    expect(onChange.mock.calls[1][1]).toBe("nudge:i1,t1");
    expect(onChange.mock.calls[1][0].elements[0].y).toBe(110);
  });

  it("copy then paste keeps the size, moves the copy 20 and selects it; paste repeats 20 further", () => {
    const { container, onChange, onSelect } = mount(["t1"]);
    fireEvent.keyDown(root(container), { key: "c", ctrlKey: true });
    expect(onChange).not.toHaveBeenCalled();
    fireEvent.keyDown(root(container), { key: "v", ctrlKey: true });
    const next = onChange.mock.calls[0][0];
    expect(next.elements).toHaveLength(4);
    expect(next.elements[3]).toMatchObject({ type: "TEXT", x: 120, y: 120, w: 200, h: 100 });
    expect(onSelect).toHaveBeenLastCalledWith([next.elements[3].id]);
    fireEvent.keyDown(root(container), { key: "v", ctrlKey: true });
    expect(onChange.mock.calls[1][0].elements[3].x).toBe(140);
  });

  it("cut removes the selection in one change and pastes back in place", () => {
    const { container, onChange } = mount(["t1", "i1"]);
    fireEvent.keyDown(root(container), { key: "x", ctrlKey: true });
    expect(ids(onChange.mock.calls[0][0].elements)).toEqual(["w1"]);
    fireEvent.keyDown(root(container), { key: "v", ctrlKey: true });
    expect(onChange.mock.calls[1][0].elements.slice(3).map((e: { x: number }) => e.x)).toEqual([100, 500]);
  });

  it("paste into a slide that is not free is refused with the notice", () => {
    copyToClipboard([canvas.elements[0]]);
    const onNotice = vi.fn();
    const { container, onChange } = mount([], { canPaste: false, onNotice });
    fireEvent.keyDown(root(container), { key: "v", ctrlKey: true });
    expect(onChange).not.toHaveBeenCalled();
    expect(onNotice).toHaveBeenCalledWith("Hãy chọn một slide tự do để dán.");
  });

  it("paste and duplicate never pass 60 elements", () => {
    const full: CanvasBlock = { ...canvas, elements: Array.from({ length: 59 }, (_, i) => ({ ...canvas.elements[0], id: `e${i}` })) as never };
    copyToClipboard([canvas.elements[0], canvas.elements[1]]);
    const onNotice = vi.fn();
    const onChange = vi.fn();
    const { container } = render(<CanvasEditor canvas={full} occurrenceId="o" width={1280} onChange={onChange} selectedIds={["e0", "e1"]} onSelect={vi.fn()} onEditText={vi.fn()} onNotice={onNotice} />);
    fireEvent.keyDown(root(container), { key: "v", ctrlKey: true });
    fireEvent.keyDown(root(container), { key: "d", ctrlKey: true });
    expect(onChange).not.toHaveBeenCalled();
    expect(onNotice).toHaveBeenCalledTimes(2);
    expect(onNotice).toHaveBeenLastCalledWith(expect.stringContaining("60"));
  });

  it("Ctrl+] / Ctrl+Alt+] arrange the whole selection", () => {
    const { container, onChange } = mount(["t1", "i1"]);
    fireEvent.keyDown(root(container), { key: "]", ctrlKey: true });
    expect(ids(onChange.mock.calls[0][0].elements)).toEqual(["w1", "t1", "i1"]);
    fireEvent.keyDown(root(container), { key: "]", ctrlKey: true, altKey: true });
    expect(ids(onChange.mock.calls[1][0].elements)).toEqual(["w1", "t1", "i1"]);
    // Already at the back: no change, so no empty undo step.
    fireEvent.keyDown(root(container), { key: "[", ctrlKey: true, altKey: true });
    expect(onChange).toHaveBeenCalledTimes(2);
  });

  it("a locked element is selectable and deletable but cannot be dragged, nudged or put in the Transformer", () => {
    const { container, onChange, onSelect } = mount(["t1"], { locked: new Set(["t1"]) });
    expect(registry.props["hit:t1"].draggable).toBe(false);
    expect(registry.props["hit:i1"].draggable).toBe(true);
    hit("t1").onClick({ evt: {} });
    expect(onSelect).toHaveBeenLastCalledWith(["t1"]);
    hit("t1").onDragEnd({ target: fakeNode({ x: 900, y: 600 }) });
    fireEvent.keyDown(root(container), { key: "ArrowLeft" });
    expect(onChange).not.toHaveBeenCalled();
    expect(container.querySelector('[data-lock-badge="t1"]')?.getAttribute("title")).toBe("Khóa trong lần chỉnh sửa này");
    fireEvent.keyDown(root(container), { key: "Delete" });
    expect(onChange.mock.calls[0][0].elements.map((e: { id: string }) => e.id)).toEqual(["i1", "w1"]);
  });

  it("dragging one of several selected elements moves them all (widget too) in one change; follower drag ends are ignored", () => {
    const { onChange, container } = mount(["t1", "w1"]);
    const leader = fakeNode({ x: 200, y: 150 });
    act(() => hit("t1").onDragStart({ target: leader, evt: {} }));
    act(() => hit("w1").onDragStart({ target: fakeNode({ x: 850, y: 150 }), evt: {} }));
    act(() => hit("t1").onDragMove({ target: fakeNode({ x: 230, y: 170 }), evt: {} }));
    expect(registry.nodes.t1.position).toHaveBeenLastCalledWith({ x: 230, y: 170 });
    expect((container.querySelector('[data-widget="w1"]') as HTMLElement).style.left).toBe("730px");
    act(() => hit("t1").onDragEnd({ target: fakeNode({ x: 230, y: 170 }), evt: {} }));
    act(() => hit("w1").onDragEnd({ target: fakeNode({ x: 880, y: 170 }), evt: {} }));
    expect(onChange).toHaveBeenCalledTimes(1);
    const [next, key] = onChange.mock.calls[0];
    expect(key).toBe("move:t1,w1");
    expect(next.elements[0]).toMatchObject({ x: 130, y: 120 });
    expect(next.elements[2]).toMatchObject({ x: 730, y: 70 });
    expect(next.elements[1]).toMatchObject({ x: 500, y: 300 });
  });

  it("Alt-drag leaves the originals and drops copies, selected, if they fit", () => {
    const { onChange, onSelect } = mount(["t1", "i1"]);
    act(() => hit("t1").onDragStart({ target: fakeNode({ x: 200, y: 150 }), evt: {} }));
    const node = fakeNode({ x: 230, y: 170 });
    act(() => hit("t1").onDragEnd({ target: node, evt: { altKey: true } }));
    const next = onChange.mock.calls[0][0];
    expect(next.elements).toHaveLength(5);
    expect(next.elements[0]).toMatchObject({ id: "t1", x: 100, y: 100 });
    expect(next.elements[3]).toMatchObject({ type: "TEXT", x: 130, y: 120 });
    expect(next.elements[4]).toMatchObject({ type: "IMAGE", x: 530, y: 320 });
    expect(onSelect).toHaveBeenLastCalledWith([next.elements[3].id, next.elements[4].id]);
    expect(node.position).toHaveBeenLastCalledWith({ x: 200, y: 150 });
  });

  it("Alt-drag past 60 elements changes nothing and says why", () => {
    const full: CanvasBlock = { ...canvas, elements: Array.from({ length: 60 }, (_, i) => ({ ...canvas.elements[0], id: `e${i}` })) as never };
    const onNotice = vi.fn();
    const onChange = vi.fn();
    render(<CanvasEditor canvas={full} occurrenceId="o" width={1280} onChange={onChange} selectedIds={["e0"]} onSelect={vi.fn()} onEditText={vi.fn()} onNotice={onNotice} />);
    const node = fakeNode({ x: 230, y: 170 });
    act(() => hit("e0").onDragEnd({ target: node, evt: { altKey: true } }));
    expect(onChange).not.toHaveBeenCalled();
    expect(onNotice).toHaveBeenCalledWith(expect.stringContaining("60"));
    expect(node.position).toHaveBeenLastCalledWith({ x: 200, y: 150 });
  });

  it("transforming several elements folds each node's scale into its own box and font, in one change", () => {
    const { onChange } = mount(["t1", "i1"]);
    const t = fakeNode({ x: 250, y: 200, scaleX: 1.5, scaleY: 1.5, rotation: 0 });
    const i = fakeNode({ x: 700, y: 400, scaleX: 1.5, scaleY: 1.5, rotation: 0 });
    act(() => { (registry.props["hit:t1"].ref as (n: unknown) => void)(t); (registry.props["hit:i1"].ref as (n: unknown) => void)(i); });
    // Konva fires transformend on each node after the Transformer: those must not commit again.
    act(() => (registry.transformer.onTransformEnd as (e: unknown) => void)({}));
    act(() => hit("t1").onTransformEnd({ target: t }));
    expect(onChange).toHaveBeenCalledTimes(1);
    const next = onChange.mock.calls[0][0];
    expect(next.elements[0]).toMatchObject({ x: 100, y: 125, w: 300, h: 150, font_size: 48 });
    expect(next.elements[1]).toMatchObject({ x: 550, y: 325, w: 300, h: 150 });
    expect(t.scaleSet).toEqual([1, 1]);
    expect(i.scaleSet).toEqual([1, 1]);
    expect(registry.transformer.keepRatio).toBe(true);
  });

  it("right-click opens a menu for the element under the pointer; its items act on that selection", () => {
    const { container, onChange, onSelect } = mount();
    const preventDefault = vi.fn();
    act(() => hit("i1").onContextMenu({ evt: { preventDefault, clientX: 300, clientY: 200 } }));
    expect(preventDefault).toHaveBeenCalled();
    expect(onSelect).toHaveBeenLastCalledWith(["i1"]);
    const menu = container.querySelector('[role="menu"]') as HTMLElement;
    expect(Array.from(menu.querySelectorAll('[role="menuitem"]')).map((b) => b.textContent)).toEqual(["Sao chép", "Cắt", "Dán", "Dán tại vị trí con trỏ", "Sao chép kiểu", "Dán kiểu", "Lên lớp trên", "Xuống lớp dưới", "Căn giữa trang", "Nhân đôi", "Xóa", "Khóa"]);
    expect((within(menu).getByRole("menuitem", { name: "Dán" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(Array.from(menu.querySelectorAll('[role="menuitem"]')).find((b) => b.textContent === "Căn giữa trang")!);
    expect(onChange.mock.calls[0][0].elements[1]).toMatchObject({ x: 540, y: 310 });
    expect(container.querySelector('[role="menu"]')).toBeNull();
  });

  it("the menu's Khóa locks the selection through onLock; Escape closes the menu", () => {
    const onLock = vi.fn();
    const { container } = mount(["t1", "i1"], { onLock });
    act(() => hit("t1").onContextMenu({ evt: { preventDefault: vi.fn(), clientX: 10, clientY: 10 } }));
    fireEvent.click(Array.from(container.querySelectorAll('[role="menuitem"]')).find((b) => b.textContent === "Khóa")!);
    expect(onLock).toHaveBeenCalledWith(["t1", "i1"], true);
    act(() => hit("t1").onContextMenu({ evt: { preventDefault: vi.fn(), clientX: 10, clientY: 10 } }));
    fireEvent.keyDown(container.querySelector('[role="menu"]') as HTMLElement, { key: "Escape" });
    expect(container.querySelector('[role="menu"]')).toBeNull();
  });
});

describe("CanvasEditor: review fixes", () => {
  beforeEach(() => { registry.props = {}; registry.transformer = {}; registry.nodes = {}; registry.renders = {}; clearEditorMemory(); });
  const root = (container: HTMLElement) => container.firstChild as HTMLElement;

  it("a multi-selection Transformer has corner anchors only; one element keeps every anchor", () => {
    mount(["t1", "i1"]);
    expect(registry.transformer.enabledAnchors).toEqual(["top-left", "top-right", "bottom-left", "bottom-right"]);
    expect(registry.transformer.keepRatio).toBe(true);
    mount(["t1"]);
    expect(registry.transformer.enabledAnchors).toBeUndefined();
  });

  it("keeps the ratio when what can be transformed is all images, widgets or video, even beside a locked text", () => {
    mount(["i1", "t1"], { locked: new Set(["t1"]) });
    // A picture alone: corners only, so it is never stretched.
    expect(registry.transformer.enabledAnchors).toEqual(["top-left", "top-right", "bottom-left", "bottom-right"]);
    expect(registry.transformer.keepRatio).toBe(true);
    mount(["t1", "i1"], { locked: new Set(["i1"]) });
    expect(registry.transformer.keepRatio).toBe(false);
  });

  it("closes the context menu on a pointerdown anywhere outside it", () => {
    const { container } = mount(["t1"]);
    act(() => hit("t1").onContextMenu({ evt: { preventDefault: vi.fn(), clientX: 10, clientY: 10 } }));
    expect(container.querySelector('[role="menu"]')).not.toBeNull();
    fireEvent.pointerDown(container.querySelector('[role="menuitem"]') as HTMLElement);
    expect(container.querySelector('[role="menu"]')).not.toBeNull();
    const elsewhere = document.createElement("button");
    document.body.appendChild(elsewhere);
    act(() => { fireEvent.pointerDown(elsewhere); });
    expect(container.querySelector('[role="menu"]')).toBeNull();
    elsewhere.remove();
  });

  it("flips the menu left and up when it would leave the window", () => {
    const { container } = mount(["t1"]);
    act(() => hit("t1").onContextMenu({ evt: { preventDefault: vi.fn(), clientX: window.innerWidth - 10, clientY: window.innerHeight - 10 } }));
    const menu = container.querySelector('[role="menu"]') as HTMLElement;
    expect(parseFloat(menu.style.left)).toBe(window.innerWidth - 10 - 184);
    expect(parseFloat(menu.style.top)).toBe(window.innerHeight - 10 - 300); // the window decides, not the slide
  });

  it("opens the menu from the keyboard (ContextMenu key, Shift+F10) at the selection's centre", () => {
    const { container } = mount(["t1"]);
    fireEvent.keyDown(root(container), { key: "ContextMenu" });
    const menu = container.querySelector('[role="menu"]') as HTMLElement;
    expect(menu).not.toBeNull();
    expect(menu.style.left).toBe("200px");
    expect(menu.style.top).toBe("150px");
    fireEvent.keyDown(menu, { key: "Escape" });
    expect(container.querySelector('[role="menu"]')).toBeNull();
    fireEvent.keyDown(root(container), { key: "F10", shiftKey: true });
    expect(container.querySelector('[role="menu"]')).not.toBeNull();
  });
});

describe("CanvasEditor: one clipboard offset for menu and keyboard", () => {
  beforeEach(() => { registry.props = {}; registry.transformer = {}; registry.nodes = {}; registry.renders = {}; clearEditorMemory(); });
  const root = (container: HTMLElement) => container.firstChild as HTMLElement;
  const menuItem = (container: HTMLElement, label: string) => Array.from(container.querySelectorAll('[role="menuitem"]')).find((b) => b.textContent === label) as HTMLElement;
  const menuOnBackground = (container: HTMLElement, label: string) => {
    act(() => (registry.props["canvas-bg"] as Record<string, (e: unknown) => void>).onContextMenu({ evt: { preventDefault: vi.fn(), clientX: 20, clientY: 20 } }));
    fireEvent.click(menuItem(container, label));
  };
  const pastedX = (onChange: ReturnType<typeof vi.fn>) => onChange.mock.calls.map((call) => call[0].elements[3].x);

  it("keyboard copy, menu paste, keyboard paste: three different offsets", () => {
    const { container, onChange } = mount(["t1"], { slideKey: "s1" });
    fireEvent.keyDown(root(container), { key: "c", ctrlKey: true });
    menuOnBackground(container, "Dán");
    fireEvent.keyDown(root(container), { key: "v", ctrlKey: true });
    expect(pastedX(onChange)).toEqual([120, 140]);
    menuOnBackground(container, "Dán");
    expect(pastedX(onChange)).toEqual([120, 140, 160]);
  });

  it("menu copy, keyboard paste, menu paste: three different offsets", () => {
    const { container, onChange } = mount(["t1"], { slideKey: "s1" });
    act(() => hit("t1").onContextMenu({ evt: { preventDefault: vi.fn(), clientX: 20, clientY: 20 } }));
    fireEvent.click(menuItem(container, "Sao chép"));
    fireEvent.keyDown(root(container), { key: "v", ctrlKey: true });
    menuOnBackground(container, "Dán");
    fireEvent.keyDown(root(container), { key: "v", ctrlKey: true });
    expect(pastedX(onChange)).toEqual([120, 140, 160]);
  });
});

describe("CanvasEditor with the filmstrip (Task 22)", () => {
  beforeEach(() => { registry.props = {}; registry.transformer = {}; registry.nodes = {}; registry.renders = {}; clearEditorMemory(); resetThumbnailQueueForTests(); });

  it("a drag enqueues no thumbnail until the drop commits, then exactly one", async () => {
    let n = 0;
    URL.createObjectURL = vi.fn(() => `blob:thumb${++n}`);
    URL.revokeObjectURL = vi.fn();
    const noop = () => {};
    function Harness() {
      const [slides, setSlides] = useState([{ slide_id: "s1", position: 1, title: "", body_text: "", media: null, media_state: null, layout: "FREE", blocks: [canvas] }]);
      const current = slides[0].blocks[0] as CanvasBlock;
      return (
        <>
          <Filmstrip slides={slides as never} selectedId="s1" occurrenceId="o" onSelect={noop} onMove={noop} onAdd={noop} onDuplicate={noop} onDelete={noop} onRename={noop} />
          <CanvasEditor canvas={current} occurrenceId="o" width={1280} onChange={(next) => setSlides((list) => [{ ...list[0], blocks: [next] }])} selectedIds={["t1"]} onSelect={noop} onEditText={noop} />
        </>
      );
    }
    const { container } = render(<Harness />);
    await waitFor(() => expect(container.querySelector('[data-testid="editor-thumbnail"]')?.getAttribute("src")).toBe("blob:thumb1"));
    const enqueue = vi.spyOn(thumbnailQueue, "enqueue");
    act(() => hit("t1").onDragStart({ target: fakeNode({ x: 200, y: 150 }), evt: {} }));
    for (let i = 1; i <= 10; i += 1) act(() => hit("t1").onDragMove({ target: fakeNode({ x: 200 + i * 20, y: 150 + i * 10 }), evt: {} }));
    await act(async () => { await new Promise((r) => setTimeout(r, 400)); });
    expect(enqueue).not.toHaveBeenCalled();
    act(() => hit("t1").onDragEnd({ target: fakeNode({ x: 400, y: 250 }), evt: {} }));
    await waitFor(() => expect(enqueue).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(container.querySelector('[data-testid="editor-thumbnail"]')?.getAttribute("src")).toBe("blob:thumb2"));
    expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:thumb1");
  });
});
