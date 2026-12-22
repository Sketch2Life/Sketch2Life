import { act, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("react-konva", () => import("../__mocks__/react-konva"));
import { Layer, Transformer } from "react-konva";
const imageHook = vi.hoisted(() => ({ value: null as unknown }));
vi.mock("../useCanvasImage", () => ({ useCanvasImage: () => imageHook.value }));

import { CanvasStage, redrawStage, updateTextWrap, type CanvasStageProps } from "../CanvasStage";
import { TextOverlay } from "../TextOverlay";
import { resetFontsLoadedForTests } from "../useFontsReady";
import type { CanvasBlock, CanvasText } from "../canvasTypes";

const base = { x: 100, y: 50, w: 200, h: 100, rotation: 30 };
const canvas: CanvasBlock = {
  type: "CANVAS",
  background: "#FFF4D6",
  elements: [
    { ...base, id: "t1", type: "TEXT", text: "Xin chào", font: "SANS", font_size: 32, bold: true, italic: false, align: "left", color: "#112233" },
    { ...base, id: "s1", type: "SHAPE", shape: "RECT", fill: "#FF0000", stroke: "none", stroke_width: 0, radius: 0 },
    { ...base, id: "w1", type: "WIDGET", block: { type: "PHOTO", photo_id: "p1" } as never },
  ],
};

const groups = (container: HTMLElement) => Array.from(container.querySelectorAll('[data-konva="Group"]'));

describe("saved canvas text boxes", () => {
  it.each([["uses words if both layouts fit", 150, "word"], ["keeps characters when word wrap clips the last line", 100, "char"]])("%s", (_, boxHeight, expected) => {
    let height: number | "auto" = boxHeight;
    let wrap = "word";
    const node = {
      getAttr: () => height,
      height: (value?: number | "auto") => {
        if (value !== undefined) height = value;
        return height === "auto" ? (wrap === "word" ? 150 : 100) : height;
      },
      wrap: (value: string) => { wrap = value; },
    };
    updateTextWrap(node);
    expect(wrap).toBe(expected);
    expect(height).toBe(boxHeight);
  });
});

describe("CanvasStage", () => {
  it("lets the browser slant and embolden fonts with no such face (the page turns synthesis off)", () => {
    const { container } = render(<CanvasStage canvas={canvas} occurrenceId="o" width={640} renderWidget={() => null} />);
    expect((container.firstElementChild as HTMLElement).style.fontSynthesis).toBe("style weight");
    const overlay = render(<TextOverlay element={canvas.elements[0] as CanvasText} scale={0.5} stageOrigin={{ left: 0, top: 0 }} onChange={() => {}} onDone={() => {}} />);
    expect(overlay.container.querySelector("textarea")!.style.fontSynthesis).toBe("style weight");
  });

  it("draws elements in order and sizes the stage 16:9", () => {
    const { container } = render(<CanvasStage canvas={canvas} occurrenceId="o" width={640} renderWidget={() => null} />);
    expect(groups(container).map((g) => g.getAttribute("data-id"))).toEqual(["t1", "s1"]);
    const stage = container.querySelector('[data-konva="Stage"]')!;
    expect(stage.getAttribute("data-width")).toBe("640");
    expect(stage.getAttribute("data-height")).toBe("360");
    expect(stage.getAttribute("data-scalex")).toBe("0.5");
  });

  it("applies the background colour", () => {
    const { container } = render(<CanvasStage canvas={canvas} occurrenceId="o" width={640} />);
    const bg = container.querySelector('[data-konva="Rect"]')!;
    expect(bg.getAttribute("data-fill")).toBe("#FFF4D6");
    expect(bg.getAttribute("data-width")).toBe("1280");
  });

  it("passes rotation and box to each node (rotation about the centre)", () => {
    const { container } = render(<CanvasStage canvas={canvas} occurrenceId="o" width={640} renderWidget={() => null} />);
    const g = groups(container)[0];
    expect(g.getAttribute("data-rotation")).toBe("30");
    expect(g.getAttribute("data-x")).toBe("200");
    expect(g.getAttribute("data-y")).toBe("100");
    expect(g.getAttribute("data-width")).toBe("200");
  });

  it("reports widgets through renderWidget and draws nothing for them in Konva", () => {
    const renderWidget = vi.fn<NonNullable<CanvasStageProps["renderWidget"]>>(() => <span>widget-body</span>);
    const { container } = render(<CanvasStage canvas={canvas} occurrenceId="o" width={640} renderWidget={renderWidget} />);
    expect(renderWidget).toHaveBeenCalledTimes(1);
    expect(renderWidget.mock.calls[0][1]).toEqual({ x: 50, y: 25, w: 100, h: 50, scale: 0.5 });
    expect(screen.getByText("widget-body")).toBeTruthy();
    expect(container.querySelector('[data-id="w1"]')).toBeNull();
  });

  it("shows a placeholder for widgets when no renderWidget is given", () => {
    const { container } = render(<CanvasStage canvas={canvas} occurrenceId="o" width={640} />);
    expect(container.querySelector('[data-id="w1"]')).not.toBeNull();
  });

  const only = (el: object, bg = "#FFFFFF"): CanvasBlock => ({ type: "CANVAS", background: bg, elements: [{ ...base, rotation: 0, ...el } as never] });
  const kinds = (c: HTMLElement, kind: string) => Array.from(c.querySelectorAll(`[data-konva="${kind}"]`));

  it("isolates a throwing widget behind a grey tile and keeps drawing the rest", () => {
    const spy = vi.spyOn(console, "error").mockImplementation(() => {});
    const { container } = render(<CanvasStage canvas={canvas} occurrenceId="o" width={640} renderWidget={() => { throw new Error("bad"); }} />);
    expect(screen.getByText("Không hiển thị được công cụ này")).toBeTruthy();
    expect(groups(container).length).toBe(2);
    spy.mockRestore();
  });

  it("draws a grey tile for an image that is not loaded, and the image once it is", () => {
    imageHook.value = null;
    const c = only({ id: "i1", type: "IMAGE", asset_ref: "upl_1", alt_text: "x" });
    const first = render(<CanvasStage canvas={c} occurrenceId="o" width={640} />);
    expect(kinds(first.container, "Image").length).toBe(0);
    expect(kinds(first.container, "Rect").some((r) => r.getAttribute("data-fill") === "#E5E7EB")).toBe(true);
    first.unmount();
    imageHook.value = { fake: true };
    const second = render(<CanvasStage canvas={c} occurrenceId="o" width={640} />);
    expect(kinds(second.container, "Image").length).toBe(1);
    imageHook.value = null;
  });

  it("treats fill/stroke none as no paint", () => {
    const { container } = render(<CanvasStage canvas={only({ id: "s", type: "SHAPE", shape: "RECT", fill: "none", stroke: "#000000", stroke_width: 4, radius: 5 })} occurrenceId="o" width={640} />);
    const rect = kinds(container, "Rect")[1];
    expect(rect.hasAttribute("data-fill")).toBe(false);
    expect(rect.getAttribute("data-stroke")).toBe("#000000");
    const none = render(<CanvasStage canvas={only({ id: "s", type: "SHAPE", shape: "RECT", fill: "#00FF00", stroke: "none", stroke_width: 4, radius: 0 })} occurrenceId="o" width={640} />);
    const r2 = kinds(none.container, "Rect")[1];
    expect(r2.hasAttribute("data-stroke")).toBe(false);
    expect(r2.getAttribute("data-strokewidth")).toBe("0");
  });

  it.each([
    ["ELLIPSE", "Ellipse"], ["TRIANGLE", "Line"], ["STAR", "Star"], ["LINE", "Line"], ["ARROW", "Arrow"],
  ])("draws %s with a %s node", (shape, kind) => {
    const { container } = render(<CanvasStage canvas={only({ id: "s", type: "SHAPE", shape, fill: "#FF0000", stroke: "#000000", stroke_width: 3, radius: 0 })} occurrenceId="o" width={640} />);
    const n = kinds(container, kind)[0];
    expect(n).toBeTruthy();
    if (shape === "ELLIPSE") { expect(n.getAttribute("data-radiusx")).toBe("100"); expect(n.getAttribute("data-radiusy")).toBe("50"); }
    if (shape === "TRIANGLE") { expect(n.getAttribute("data-closed")).toBe("true"); }
    if (shape === "STAR") { expect(n.getAttribute("data-outerradius")).toBe("50"); expect(n.getAttribute("data-innerradius")).toBe("25"); }
    if (shape === "LINE" || shape === "ARROW") expect(n.getAttribute("data-stroke")).toBe("#000000");
  });

  it("falls back to the sans stack for an unknown font", () => {
    const { container } = render(<CanvasStage canvas={only({ id: "t", type: "TEXT", text: "a", font: "COMIC", font_size: 20, bold: false, italic: true, align: "left", color: "#000000" })} occurrenceId="o" width={640} />);
    const t = kinds(container, "Text")[0];
    expect(t.getAttribute("data-fontfamily")).toContain("system-ui");
    expect(t.getAttribute("data-fontstyle")).toBe("italic normal");
  });

  it("marks the selected element", () => {
    const { container } = render(<CanvasStage canvas={canvas} occurrenceId="o" width={640} selectedId="s1" renderWidget={() => null} />);
    expect(groups(container).map((g) => g.getAttribute("data-name"))).toEqual([null, "selected"]);
  });

  it("offsets each group so rotation turns about the centre", () => {
    const { container } = render(<CanvasStage canvas={canvas} occurrenceId="o" width={640} renderWidget={() => null} />);
    const g = groups(container)[0];
    expect(g.getAttribute("data-offsetx")).toBe("100");
    expect(g.getAttribute("data-offsety")).toBe("50");
  });

  it("shows the widget placeholder text without renderWidget", () => {
    const { container } = render(<CanvasStage canvas={canvas} occurrenceId="o" width={640} />);
    const texts = kinds(container, "Text").map((t) => t.getAttribute("data-text"));
    expect(texts).toContain("Công cụ học");
  });

  it("never hands NaN to konva and tolerates missing elements", () => {
    const bad = only({ id: "n", type: "SHAPE", shape: "RECT", fill: "#FF0000", stroke: "none", stroke_width: 0, radius: 0, x: Number.NaN, y: undefined, w: Number.NaN, h: -5, rotation: Number.NaN });
    const { container } = render(<CanvasStage canvas={bad} occurrenceId="o" width={640} />);
    const g = groups(container)[0];
    for (const a of ["data-x", "data-y", "data-width", "data-height", "data-rotation"]) expect(g.getAttribute(a)).not.toBe("NaN");
    expect(g.getAttribute("data-width")).toBe("1");
    const none = render(<CanvasStage canvas={{ type: "CANVAS", background: "#FFFFFF" } as never} occurrenceId="o" width={640} />);
    expect(groups(none.container).length).toBe(0);
  });
  it("routes VIDEO through renderWidget when given, and draws a dark Konva tile without it", () => {
    const video: CanvasBlock = { type: "CANVAS", background: "#FFFFFF", elements: [
      { id: "v1", type: "VIDEO", x: 0, y: 0, w: 640, h: 360, rotation: 0, url: "https://youtu.be/dQw4w9WgXcQ" },
      { id: "s1", type: "SHAPE", shape: "RECT", x: 0, y: 0, w: 10, h: 10, rotation: 0, fill: "#000000", stroke: "none", stroke_width: 0, radius: 0 },
    ] };
    const renderWidget = vi.fn(() => <span>video-body</span>);
    const routed = render(<CanvasStage canvas={video} occurrenceId="o" width={640} renderWidget={renderWidget} />);
    expect(renderWidget).toHaveBeenCalledTimes(1);
    expect((renderWidget.mock.calls[0] as unknown[])[0]).toMatchObject({ id: "v1", type: "VIDEO" });
    expect(routed.container.querySelector('[data-widget="v1"]')).not.toBeNull();
    expect(groups(routed.container).map((g) => g.getAttribute("data-id"))).toEqual(["s1"]);
    routed.unmount();
    const plain = render(<CanvasStage canvas={video} occurrenceId="o" width={640} />);
    expect(groups(plain.container).map((g) => g.getAttribute("data-id"))).toEqual(["v1", "s1"]);
    expect(plain.container.querySelector('[data-widget]')).toBeNull();
  });
});

describe("CanvasStage fonts", () => {
  it("draws text with the shared 1.25 line height", () => {
    const { container } = render(<CanvasStage canvas={canvas} occurrenceId="o" width={640} />);
    expect(container.querySelector('[data-konva="Text"]')!.getAttribute("data-lineheight")).toBe("1.25");
  });

  it("canvas redraws once after fonts are ready: same Stage node, Transformer child kept", async () => {
    resetFontsLoadedForTests();
    const resolvers: Array<() => void> = [];
    const load = vi.fn((_font: string, _text?: string) => new Promise<unknown[]>((r) => { resolvers.push(() => r([])); }));
    Object.defineProperty(document, "fonts", { configurable: true, value: { load } });
    const { container } = render(<CanvasStage canvas={canvas} occurrenceId="o" width={640} selectedId="t1"><Transformer /></CanvasStage>);
    const stage = container.querySelector('[data-konva="Stage"]');
    const transformer = container.querySelector('[data-konva="Transformer"]');
    expect(transformer).not.toBeNull();
    await act(async () => { resolvers.forEach((r) => r()); });
    expect(container.querySelector('[data-konva="Stage"]')).toBe(stage);
    expect(container.querySelector('[data-konva="Transformer"]')).toBe(transformer);
    expect(container.querySelectorAll('[data-konva="Stage"]')).toHaveLength(1);
    resetFontsLoadedForTests();
    Object.defineProperty(document, "fonts", { configurable: true, value: undefined });
  });

  it("redrawStage re-measures text and batch-draws once", () => {
    const setTextData = vi.fn();
    const batchDraw = vi.fn();
    redrawStage({ find: () => [{ _setTextData: setTextData }, { _setTextData: setTextData }], batchDraw });
    expect(setTextData).toHaveBeenCalledTimes(2);
    expect(batchDraw).toHaveBeenCalledTimes(1);
    expect(() => redrawStage(null)).not.toThrow();
  });
});

describe("CanvasStage performance (Task 22)", () => {
  const layers = (c: HTMLElement) => Array.from(c.querySelectorAll('[data-konva="Layer"]'));

  it("a read-only stage draws in one layer that does not listen", () => {
    const { container } = render(<CanvasStage canvas={canvas} occurrenceId="o" width={640} />);
    expect(layers(container)).toHaveLength(1);
    expect(layers(container)[0].getAttribute("data-listening")).toBe("false");
  });

  it("with an editor overlay: static background layer, content layer (both not listening), then the overlay: 3 layers", () => {
    const { container } = render(<CanvasStage canvas={canvas} occurrenceId="o" width={640}><Layer><Transformer /></Layer></CanvasStage>);
    const all = layers(container);
    expect(all).toHaveLength(3);
    expect(all[0].getAttribute("data-listening")).toBe("false");
    expect(all[0].querySelectorAll('[data-konva="Rect"]')).toHaveLength(1);
    expect(all[0].querySelector('[data-konva="Group"]')).toBeNull();
    expect(all[1].getAttribute("data-listening")).toBe("false");
    expect(all[1].querySelectorAll('[data-konva="Group"]').length).toBeGreaterThan(0);
    expect(all[2].querySelector('[data-konva="Transformer"]')).not.toBeNull();
  });

  it.each([["RECT", "Rect"], ["ELLIPSE", "Ellipse"], ["TRIANGLE", "Line"], ["STAR", "Star"]])("%s with fill and stroke skips the perfect-draw pass", (shape, kind) => {
    const { container } = render(<CanvasStage canvas={{ type: "CANVAS", background: "#FFFFFF", elements: [{ ...base, id: "s", type: "SHAPE", shape, fill: "#FF0000", stroke: "#000000", stroke_width: 3, radius: 0 } as never] }} occurrenceId="o" width={640} />);
    const shapeNode = Array.from(container.querySelectorAll(`[data-konva="${kind}"]`)).find((n) => n.getAttribute("data-stroke") === "#000000")!;
    expect(shapeNode.getAttribute("data-perfectdrawenabled")).toBe("false");
  });

  it("the widget placeholder tile skips the perfect-draw pass", () => {
    const { container } = render(<CanvasStage canvas={canvas} occurrenceId="o" width={640} />);
    const tile = Array.from(container.querySelectorAll('[data-konva="Rect"]')).find((n) => n.getAttribute("data-stroke") === "#9CA3AF")!;
    expect(tile.getAttribute("data-perfectdrawenabled")).toBe("false");
  });

});

describe("CanvasStage: text styling", () => {
  const styled: CanvasText = { ...base, id: "t9", type: "TEXT", text: "vẽ đàn", font: "SANS", font_size: 40, bold: false, italic: true, align: "right", color: "#112233",
    underline: true, strike: true, uppercase: true, letter_spacing: 4, line_height: 2, opacity: 0.5 };
  const draw = (patch: Partial<CanvasText>) => render(<CanvasStage canvas={{ type: "CANVAS", background: "#FFFFFF", elements: [{ ...styled, ...patch }] }} occurrenceId="o" width={1280} />).container;

  it("draws underline with strikethrough, capitals, spacing, line height and opacity", () => {
    const text = draw({}).querySelector('[data-konva="Text"]')!;
    expect(text.getAttribute("data-textdecoration")).toBe("underline line-through");
    expect(text.getAttribute("data-text")).toBe("VẼ ĐÀN");
    expect(text.getAttribute("data-letterspacing")).toBe("4");
    expect(text.getAttribute("data-lineheight")).toBe("2");
    expect(text.getAttribute("data-fontstyle")).toBe("italic normal");
    expect(text.parentElement!.getAttribute("data-opacity")).toBe("0.5");
  });

  it("draws a shadow, or a highlight behind the text, only when asked", () => {
    const shadow = draw({ effect: "SHADOW" });
    expect(shadow.querySelector('[data-konva="Text"]')!.getAttribute("data-shadowoffsety")).toBe("4");
    expect(shadow.querySelector('[data-konva="Shape"]')).toBeNull();
    const highlight = draw({ effect: "HIGHLIGHT" });
    expect(highlight.querySelector('[data-konva="Shape"]')).toBeTruthy();
    expect(highlight.querySelector('[data-konva="Text"]')!.getAttribute("data-shadowoffsety")).toBeNull();
  });
});

describe("TextOverlay: the same look while typing", () => {
  it("shows decoration, capitals, spacing and the highlight behind the lines, without changing the text", () => {
    const onGrow = vi.fn();
    const element: CanvasText = { ...base, id: "t9", type: "TEXT", text: "vẽ", font: "SANS", font_size: 40, bold: false, italic: false, align: "left", color: "#112233", underline: true, uppercase: true, letter_spacing: 4, effect: "HIGHLIGHT" };
    const { container } = render(<TextOverlay element={element} scale={0.5} stageOrigin={{ left: 0, top: 0 }} onChange={() => {}} onDone={() => {}} onGrow={onGrow} />);
    const area = container.querySelector("textarea")!;
    expect(area.value).toBe("vẽ");
    expect(area.style.textTransform).toBe("uppercase");
    expect(area.style.textDecoration).toBe("underline");
    expect(area.style.letterSpacing).toBe("2px");
    expect((area.previousElementSibling!.querySelector("span") as HTMLElement).style.background).toBe("rgb(254, 240, 138)");
  });
});

describe("CanvasStage: picture styling", () => {
  const picture = { naturalWidth: 800, naturalHeight: 400, width: 800, height: 400 };
  const draw = (patch: object) => {
    imageHook.value = picture;
    const { container } = render(<CanvasStage canvas={{ type: "CANVAS", background: "#FFFFFF", elements: [{ id: "i9", type: "IMAGE", x: 0, y: 0, w: 400, h: 200, rotation: 0, photo_id: "p", alt_text: "", ...patch }] }} occurrenceId="o" width={1280} />);
    imageHook.value = null;
    return container;
  };

  it("draws the cropped part, mirrored, with rounded corners inside its border", () => {
    const view = draw({ crop: { x: 0.25, y: 0.5, w: 0.5, h: 0.5 }, flip_x: true, radius: 30, stroke: "#DC2626", stroke_width: 10 });
    const img = view.querySelector('[data-konva="Image"]')!;
    expect(["data-x", "data-y", "data-width", "data-height", "data-scalex", "data-cornerradius"].map((a) => img.getAttribute(a))).toEqual(["390", "10", "380", "180", "-1", "20"]);
    const border = [...view.querySelectorAll('[data-konva="Rect"]')].at(-1)!;
    expect(["data-x", "data-width", "data-strokewidth", "data-cornerradius"].map((a) => border.getAttribute(a))).toEqual(["5", "390", "10", "25"]);
  });

  it("an untouched picture is drawn as before", () => {
    const img = draw({}).querySelector('[data-konva="Image"]')!;
    expect(["data-x", "data-width", "data-scalex"].map((a) => img.getAttribute(a))).toEqual(["0", "400", "1"]);
  });
});
