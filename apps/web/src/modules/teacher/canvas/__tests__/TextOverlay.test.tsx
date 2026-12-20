import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

afterEach(cleanup);
import { TextOverlay } from "../TextOverlay";
import { FONT_STACK } from "../canvasFonts";
import type { CanvasText } from "../canvasTypes";

const el: CanvasText = {
  id: "t1", type: "TEXT", x: 100, y: 50, w: 400, h: 100, rotation: 30, text: "Xin chào", font: "SERIF",
  font_size: 40, bold: true, italic: true, align: "center", color: "#FF0000",
};

function setup(over: Partial<CanvasText> = {}) {
  const onChange = vi.fn();
  const onDone = vi.fn();
  const utils = render(<TextOverlay element={{ ...el, ...over }} scale={0.5} stageOrigin={{ left: 10, top: 20 }} onChange={onChange} onDone={onDone} />);
  return { onChange, onDone, area: screen.getByLabelText("Nội dung chữ") as HTMLTextAreaElement, ...utils };
}

describe("TextOverlay", () => {
  it("is a plain textarea showing element.text, and follows updates", () => {
    const { area, rerender } = setup();
    expect(area.tagName).toBe("TEXTAREA");
    expect(area.value).toBe("Xin chào");
    rerender(<TextOverlay element={{ ...el, text: "Khác" }} scale={0.5} stageOrigin={{ left: 10, top: 20 }} onChange={vi.fn()} onDone={vi.fn()} />);
    expect(area.value).toBe("Khác");
  });

  it("is placed with stage scale, origin, rotation and the element's typography", () => {
    const { area } = setup();
    expect(area.style.left).toBe("60px");
    expect(area.style.top).toBe("45px");
    expect(area.style.width).toBe("200px");
    expect(area.style.minHeight).toBe("50px");
    expect(area.style.transform).toBe("rotate(30deg)");
    expect(area.style.transformOrigin).toBe("50% 50%");
    expect(area.style.fontSize).toBe("20px");
    expect(area.style.fontWeight).toBe("bold");
    expect(area.style.fontStyle).toBe("italic");
    expect(area.style.textAlign).toBe("center");
    expect(area.style.color).toBe("rgb(255, 0, 0)");
    expect(area.style.fontFamily.replace(/"/g, "'")).toBe(FONT_STACK.SERIF);
  });

  it("calls onChange while typing", () => {
    const { area, onChange } = setup();
    fireEvent.change(area, { target: { value: "Xin chào các bạn" } });
    expect(onChange).toHaveBeenCalledWith("Xin chào các bạn");
  });

  it("Escape and blur call onDone", () => {
    const { area, onDone } = setup();
    fireEvent.keyDown(area, { key: "Escape" });
    expect(onDone).toHaveBeenCalledTimes(1);
    fireEvent.blur(area);
    expect(onDone).toHaveBeenCalledTimes(2);
  });

  it("does not finish on Enter, and ignores Escape during IME composition", () => {
    const { area, onDone } = setup();
    fireEvent.keyDown(area, { key: "Enter" });
    fireEvent.keyDown(area, { key: "Enter", isComposing: true });
    fireEvent.compositionStart(area);
    fireEvent.keyDown(area, { key: "Escape" });
    fireEvent.compositionEnd(area);
    expect(onDone).not.toHaveBeenCalled();
  });

  it("stops key events reaching canvas shortcuts", () => {
    const outer = vi.fn();
    render(<div onKeyDown={outer}><TextOverlay element={el} scale={1} stageOrigin={{ left: 0, top: 0 }} onChange={vi.fn()} onDone={vi.fn()} /></div>);
    fireEvent.keyDown(screen.getByLabelText("Nội dung chữ"), { key: "Delete" });
    expect(outer).not.toHaveBeenCalled();
  });
});
