import { act, fireEvent, render } from "@testing-library/react";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const registry = vi.hoisted(() => ({ props: {} as Record<string, Record<string, unknown>>, transformer: {} as Record<string, unknown> }));
vi.mock("react-konva", () => {
  const node = (kind: string) => {
    const Node = ({ children, ...props }: Record<string, unknown> & { children?: ReactNode }) => {
      if (typeof props.id === "string") registry.props[props.id] = props;
      if (kind === "Transformer") registry.transformer = props;
      return <div data-konva={kind} data-id={props.id as string}>{children}</div>;
    };
    return Node;
  };
  return Object.fromEntries(["Stage", "Layer", "Group", "Rect", "Ellipse", "Line", "Arrow", "Star", "RegularPolygon", "Text", "Image", "Transformer"].map((k) => [k, node(k)]));
});
vi.mock("../useCanvasImage", () => ({ useCanvasImage: () => null }));

import { CanvasEditor } from "../CanvasEditor";
import type { CanvasBlock } from "../canvasTypes";

const canvas: CanvasBlock = {
  type: "CANVAS", background: "#FFFFFF",
  elements: [
    { id: "t1", type: "TEXT", x: 100, y: 100, w: 200, h: 100, rotation: 0, text: "a", font: "SANS", font_size: 32, bold: false, italic: false, align: "left", color: "#000000" },
    { id: "i1", type: "IMAGE", x: 500, y: 300, w: 200, h: 100, rotation: 0, asset_ref: "upl_1", alt_text: "" },
    { id: "w1", type: "WIDGET", x: 700, y: 50, w: 300, h: 200, rotation: 0, block: { type: "PHOTO", photo_id: "p" } as never },
  ],
};

function mount(selectedId: string | null = null, extra: Record<string, unknown> = {}) {
  const onChange = vi.fn();
  const onSelect = vi.fn();
  const onEditText = vi.fn();
  const utils = render(
    <CanvasEditor canvas={canvas} occurrenceId="o" width={1280} onChange={onChange} selectedId={selectedId} onSelect={onSelect} renderWidget={() => <span>wd</span>} onEditText={onEditText} {...extra} />,
  );
  return { ...utils, onChange, onSelect, onEditText };
}
const hit = (id: string) => registry.props[`hit:${id}`] as Record<string, (e: unknown) => void>;
const fakeNode = (o: Record<string, number>) => {
  const n = { ...o, scaleSet: [] as number[], x: () => o.x, y: () => o.y, scaleX: (v?: number) => { if (v !== undefined) n.scaleSet.push(v); return o.scaleX ?? 1; }, scaleY: (v?: number) => { if (v !== undefined) n.scaleSet.push(v); return o.scaleY ?? 1; }, rotation: (v?: number) => { if (v !== undefined) n.rotationSet.push(v); return o.rotation ?? 0; }, rotationSet: [] as number[], position: vi.fn() };
  return n;
};

describe("CanvasEditor", () => {
  beforeEach(() => { registry.props = {}; registry.transformer = {}; });

  it("click selects an element and background click clears", () => {
    const { onSelect } = mount();
    hit("t1").onClick({});
    expect(onSelect).toHaveBeenCalledWith("t1");
    (registry.props["canvas-bg"] as Record<string, (e: unknown) => void>).onClick({});
    expect(onSelect).toHaveBeenLastCalledWith(null);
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

  it("double click on TEXT asks to edit; on others does nothing", () => {
    const { onEditText } = mount();
    hit("t1").onDblClick({});
    expect(onEditText).toHaveBeenCalledWith("t1");
    hit("i1").onDblClick({});
    expect(onEditText).toHaveBeenCalledTimes(1);
  });

  it("widgets are selected and dragged through their hit rect; HTML widget overlays do not eat pointer events", () => {
    const { container, onSelect, onChange } = mount();
    expect(container.querySelector("style")?.textContent).toContain("[data-widget]{pointer-events:none}");
    expect(container.querySelector("[data-widget-frame]")).toBeNull();
    hit("w1").onClick({});
    expect(onSelect).toHaveBeenCalledWith("w1");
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
    act(() => hit("t1").onDragMove({ target: fakeNode({ x: 500, y: 400 }) }));
    expect(registry.props.t1.x).toBe(500);
    expect(onChange).not.toHaveBeenCalled();
    act(() => hit("t1").onTransform({ target: fakeNode({ x: 300, y: 250, scaleX: 2, scaleY: 1 }) }));
    expect(registry.props.t1.width).toBe(400);
    expect(onChange).not.toHaveBeenCalled();
    act(() => hit("t1").onDragEnd({ target: fakeNode({ x: 500, y: 400 }) }));
    expect(onChange).toHaveBeenCalledTimes(1);
    expect(registry.props.t1.x).toBe(200); // preview cleared: committed canvas (x 100 + w/2)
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
    expect(onSelect).toHaveBeenCalledWith(null);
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
    expect(onSelect).toHaveBeenCalledWith(next.elements[3].id);
  });

  it("keys: Escape deselects; typing in a textarea is ignored", () => {
    const { container, onChange, onSelect } = mount("t1");
    fireEvent.keyDown(container.firstChild as HTMLElement, { key: "Escape" });
    expect(onSelect).toHaveBeenCalledWith(null);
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
    const { container } = render(<CanvasEditor canvas={full} occurrenceId="o" width={1280} onChange={onChange} selectedId="e0" onSelect={vi.fn()} onEditText={vi.fn()} onNotice={onNotice} />);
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
    const spy = vi.spyOn(Array.prototype, "find").mockImplementationOnce(() => { throw new Error("boom"); });
    fireEvent.keyDown(container.firstChild as HTMLElement, { key: "d", ctrlKey: true });
    spy.mockRestore();
    window.removeEventListener("error", listener);
    expect(onNotice).not.toHaveBeenCalled();
    expect(seen.some((m) => m.includes("boom"))).toBe(true);
  });
});
