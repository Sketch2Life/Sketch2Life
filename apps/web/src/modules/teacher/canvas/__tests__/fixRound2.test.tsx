import { readFileSync } from "node:fs";
import { act, cleanup, fireEvent, render, renderHook, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { teacherPresentationApi, type PresentationRevision } from "../../../../shared/api/teacherPresentationApi";
import { Filmstrip } from "../Filmstrip";
import { HoverPreview } from "../HoverPreview";
import { TextOverlay } from "../TextOverlay";
import { WidgetBody } from "../WidgetLayer";
import { canvasOf, TEXT_LIMIT_NOTICE, type CanvasText, type CanvasWidget } from "../canvasTypes";
import { LibraryItemButton } from "../panel/LibraryItemButton";
import { elementItem } from "../panel/panelItems";
import { newText } from "../canvasModel";
import { useGuideDrawing } from "../useGuideDrawing";

afterEach(() => { cleanup(); vi.restoreAllMocks(); });

it("BUG-29: the second click of a double click adds nothing, and messages take no room in the layout", () => {
  const onAdd = vi.fn(), onCard = vi.fn();
  render(<>
    <LibraryItemButton item={elementItem("t", "TEXT", "Tiêu đề", () => newText())} onAdd={onAdd} />
    <ul><HoverPreview preview={() => ({ name: "a", shots: [] })}><button type="button" onClick={onCard}>thẻ</button></HoverPreview></ul>
  </>);
  for (const name of ["Tiêu đề", "thẻ"]) {
    fireEvent.click(screen.getByRole("button", { name }), { detail: 1 });
    fireEvent.click(screen.getByRole("button", { name }), { detail: 2 });
  }
  expect(onAdd).toHaveBeenCalledTimes(1);
  expect(onCard).toHaveBeenCalledTimes(1);
  const css = readFileSync("src/modules/teacher/canvas/editor-chrome.css", "utf8");
  expect(css).toMatch(/\.ed-shell-msgslot \{[^}]*height: 0/);
  expect(css).toMatch(/\.ed-shell-msgs \{ position: absolute/);
  expect(css).toMatch(/\.ed-float-note \{[^}]*height: 0/);
});

it("Delete on a slide of the strip deletes it, unless an element is selected or it is the last one", () => {
  const onDelete = vi.fn();
  const slides = [1, 2].map((n) => ({ slide_id: `s${n}`, position: n, title: `T${n}`, body_text: "", media: null, media_state: null }));
  const props = { selectedId: "s1", occurrenceId: "o", onSelect: vi.fn(), onAdd: vi.fn(), onDuplicate: vi.fn(), onDelete, onMove: vi.fn(), onRename: vi.fn() };
  let selected = true;
  const { rerender } = render(<Filmstrip {...props} slides={slides} elementSelected={() => selected} />);
  const press = () => fireEvent.keyDown(screen.getByRole("button", { name: "Slide 1: T1" }), { key: "Delete" });
  press();
  expect(onDelete).not.toHaveBeenCalled();
  selected = false;
  press();
  expect(onDelete).toHaveBeenCalledExactlyOnceWith("s1");
  rerender(<Filmstrip {...props} slides={slides.slice(0, 1)} />);
  press();
  expect(onDelete).toHaveBeenCalledTimes(1);
});

it("a new text box opens with its placeholder selected, and a full box says the limit", () => {
  const onLimit = vi.fn();
  const element: CanvasText = { ...(newText() as CanvasText), text: "Thêm tiêu đề" };
  const overlay = (text: string) => <TextOverlay element={{ ...element, text }} scale={1} stageOrigin={{ left: 0, top: 0 }} onChange={() => {}} onDone={() => {}} selectAll onLimit={onLimit} />;
  const { rerender } = render(overlay(element.text));
  const area = screen.getByLabelText("Nội dung chữ") as HTMLTextAreaElement;
  expect([area.selectionStart, area.selectionEnd]).toEqual([0, element.text.length]);
  fireEvent.paste(area, { clipboardData: { getData: () => "x".repeat(700) } });
  expect(onLimit).toHaveBeenCalledTimes(1);
  rerender(overlay("x".repeat(599)));
  area.setSelectionRange(599, 599);
  fireEvent.change(area, { target: { value: "x".repeat(600) } });
  expect(onLimit).toHaveBeenCalledTimes(2);
  expect(TEXT_LIMIT_NOTICE).toBe("Mỗi ô chữ tối đa 600 ký tự");
});

it("BUG-30: a list that does not fit is shrunk to 16 and then scrolls", () => {
  vi.spyOn(HTMLElement.prototype, "scrollHeight", "get").mockReturnValue(900);
  vi.spyOn(HTMLElement.prototype, "clientHeight", "get").mockReturnValue(600);
  const el: CanvasWidget = { id: "w", type: "WIDGET", x: 0, y: 0, w: 640, h: 600, rotation: 0, block: { type: "VOCAB", items: [{ word: "mèo", meaning: "con vật" }] } as never };
  const { container } = render(<WidgetBody el={el} box={{ x: 0, y: 0, w: 640, h: 600, scale: 1 }} interactive />);
  const box = container.querySelector<HTMLElement>(".sb--list")!;
  expect(box.style.fontSize).toBe("16px");
  expect(box.style.overflowY).toBe("auto");
});

it("a blank slide filled by one activity takes its name; a named slide keeps its own", async () => {
  vi.spyOn(teacherPresentationApi, "guideSlides").mockResolvedValue({ subject_id: "cat", name_vi: "mèo", age_group: "3_4", slides: [
    { title: "Từ mới", body_text: "", layout: "VOCAB", blocks: [{ type: "VOCAB", items: [{ word: "mèo", meaning: "con vật" }] }], notes: "" },
  ] } as never);
  type Slide = PresentationRevision["slides"][number];
  const blank = (id: string, title: string): Slide => ({ slide_id: id, position: 1, title, body_text: "", media: null, media_state: null, layout: "FREE", blocks: [{ type: "CANVAS", background: "#FFFFFF", elements: [] }] });
  let slides = [blank("a", ""), blank("b", "Của cô")];
  const view = renderHook(() => useGuideDrawing({ occurrenceId: "o", slides, selectedId: "a", busy: false,
    setSlides: (next) => { slides = next(slides); }, selectSlide: () => {}, onError: () => {}, onAdded: () => {} }));
  for (const id of ["a", "b"]) await act(async () => { view.result.current.dropActivity("VOCAB", "cat", id, { x: 0, y: 0, w: 640, h: 600 }); });
  expect(slides.map((slide) => [slide.title, canvasOf(slide)!.elements.length])).toEqual([["Từ mới: mèo", 1], ["Của cô", 1]]);
});
