import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { TextOverlay } from "../TextOverlay";
import { FONT_STACK } from "../canvasFonts";
import type { CanvasText } from "../canvasTypes";

afterEach(cleanup);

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
  it("asks for a taller element when the text needs more room than the box (in stage units), never shorter", () => {
    const onGrow = vi.fn();
    const tall = vi.spyOn(HTMLTextAreaElement.prototype, "scrollHeight", "get").mockReturnValue(120);
    const { rerender } = render(<TextOverlay element={el} scale={0.5} stageOrigin={{ left: 0, top: 0 }} onChange={vi.fn()} onDone={vi.fn()} onGrow={onGrow} />);
    expect(onGrow).toHaveBeenLastCalledWith(240);
    onGrow.mockClear();
    tall.mockReturnValue(40);
    rerender(<TextOverlay element={{ ...el, text: "Ngắn" }} scale={0.5} stageOrigin={{ left: 0, top: 0 }} onChange={vi.fn()} onDone={vi.fn()} onGrow={onGrow} />);
    expect(onGrow).not.toHaveBeenCalled();
    tall.mockRestore();
  });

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

  it("Escape and blur call onDone, but only once per edit", () => {
    const { area, onDone } = setup();
    fireEvent.keyDown(area, { key: "Escape" });
    fireEvent.blur(area);
    expect(onDone).toHaveBeenCalledTimes(1);
  });

  it("blur alone calls onDone", () => {
    const { area, onDone } = setup();
    fireEvent.blur(area);
    expect(onDone).toHaveBeenCalledTimes(1);
  });

  it("blur toward the selection bar keeps editing", () => {
    const onDone = vi.fn();
    render(
      <div>
        <TextOverlay element={el} scale={1} stageOrigin={{ left: 0, top: 0 }} onChange={vi.fn()} onDone={onDone} />
        <div role="toolbar"><button type="button">x</button></div>
        <button type="button">outside</button>
      </div>,
    );
    const area = screen.getByLabelText("Nội dung chữ");
    fireEvent.blur(area, { relatedTarget: screen.getByText("x") });
    expect(onDone).not.toHaveBeenCalled();
    fireEvent.blur(area, { relatedTarget: screen.getByText("outside") });
    expect(onDone).toHaveBeenCalledTimes(1);
  });

  it("IME: onChange fires during composition with the raw value; Escape is ignored until compositionEnd", () => {
    const { area, onChange, onDone } = setup();
    fireEvent.compositionStart(area);
    fireEvent.change(area, { target: { value: "Xin chàoo" } });
    expect(onChange).toHaveBeenLastCalledWith("Xin chàoo");
    fireEvent.keyDown(area, { key: "Escape" });
    expect(onDone).not.toHaveBeenCalled();
    fireEvent.compositionEnd(area);
    fireEvent.keyDown(area, { key: "Escape" });
    expect(onDone).toHaveBeenCalledTimes(1);
  });

  it("Enter never finishes editing", () => {
    const { area, onDone } = setup();
    fireEvent.keyDown(area, { key: "Enter" });
    expect(onDone).not.toHaveBeenCalled();
  });

  it("stops key events reaching canvas shortcuts", () => {
    const outer = vi.fn();
    render(<div onKeyDown={outer}><TextOverlay element={el} scale={1} stageOrigin={{ left: 0, top: 0 }} onChange={vi.fn()} onDone={vi.fn()} /></div>);
    fireEvent.keyDown(screen.getByLabelText("Nội dung chữ"), { key: "Delete" });
    expect(outer).not.toHaveBeenCalled();
  });
});

describe("TextOverlay line height", () => {
  it("uses the shared 1.25 line height and the diacritic string needs more than one line without clipping", () => {
    const text = "Hôm nay chúng ta vẽ con mèo ấ ệ ữ ở Ợ Ắ Ằ Ẳ Ẵ Ặ";
    const onGrow = vi.fn();
    const spy = vi.spyOn(HTMLTextAreaElement.prototype, "scrollHeight", "get").mockReturnValue(2 * 28 * 1.25);
    render(<TextOverlay element={{ ...el, rotation: 0, text, font_size: 28, w: 200, h: 28 * 1.25 }} scale={1} stageOrigin={{ left: 0, top: 0 }} onChange={vi.fn()} onDone={vi.fn()} onGrow={onGrow} />);
    const area = screen.getAllByLabelText("Nội dung chữ").at(-1) as HTMLTextAreaElement;
    expect(area.style.lineHeight).toBe("1.25");
    expect(area.style.overflow).toBe("hidden");
    expect(onGrow).toHaveBeenLastCalledWith(70);
    spy.mockRestore();
  });
});
