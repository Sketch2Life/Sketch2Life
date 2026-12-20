import { useState } from "react";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { SlideCanvasEditor, type SlideCanvasPatch, type SlideCanvasValue } from "../SlideCanvasEditor";

function Harness({ initial, onChangeMedia }: { initial: SlideCanvasValue; onChangeMedia?: () => void }) {
  const [slide, setSlide] = useState(initial);
  return (
    <>
      <SlideCanvasEditor slide={slide} slideKey="s1" onChange={(patch: SlideCanvasPatch) => setSlide((current) => ({ ...current, ...patch }))} onChangeMedia={onChangeMedia} />
      <output data-testid="state">{JSON.stringify(slide)}</output>
    </>
  );
}
const state = () => JSON.parse(screen.getByTestId("state").textContent ?? "{}") as SlideCanvasValue;

describe("SlideCanvasEditor", () => {
  afterEach(cleanup);

  it("edits the title and a bullet in place", () => {
    render(<Harness initial={{ title: "Mèo", body_text: "", layout: "TEXT", blocks: [{ type: "BULLETS", items: ["Tai nhọn"] }] }} />);
    fireEvent.change(screen.getByLabelText("Tiêu đề slide"), { target: { value: "Con mèo" } });
    fireEvent.change(screen.getByLabelText("Ý 1"), { target: { value: "Tai nhọn và nhỏ" } });
    expect(state().title).toBe("Con mèo");
    expect(state().blocks).toEqual([{ type: "BULLETS", items: ["Tai nhọn và nhỏ"] }]);
  });

  it("adds a bullet with Enter and removes an empty one with Backspace", () => {
    render(<Harness initial={{ title: "", body_text: "", blocks: [{ type: "BULLETS", items: ["Một"] }] }} />);
    fireEvent.keyDown(screen.getByLabelText("Ý 1"), { key: "Enter" });
    expect(state().blocks).toEqual([{ type: "BULLETS", items: ["Một", ""] }]);
    expect(document.activeElement).toBe(screen.getByLabelText("Ý 2"));
    fireEvent.keyDown(screen.getByLabelText("Ý 2"), { key: "Backspace" });
    expect(state().blocks).toEqual([{ type: "BULLETS", items: ["Một"] }]);
  });

  it("types a vocabulary word and its meaning in two fields, with no | separator", () => {
    render(<Harness initial={{ title: "", body_text: "", blocks: [{ type: "VOCAB", items: [{ term: "", plain: "" }] }] }} />);
    fireEvent.change(screen.getByLabelText("Từ 1"), { target: { value: "whiskers" } });
    fireEvent.change(screen.getByLabelText("Nghĩa của từ 1"), { target: { value: "râu mèo" } });
    expect(state().blocks).toEqual([{ type: "VOCAB", items: [{ term: "whiskers", plain: "râu mèo" }] }]);
    fireEvent.keyDown(screen.getByLabelText("Nghĩa của từ 1"), { key: "Enter" });
    expect((state().blocks?.[0] as { items: unknown[] }).items).toHaveLength(2);
  });

  it("edits a question and its answer, and adds a block from the add bar", () => {
    render(<Harness initial={{ title: "", body_text: "", blocks: [{ type: "QUESTIONS", items: [{ text: "", answer: "" }] }] }} />);
    fireEvent.change(screen.getByLabelText("Câu hỏi 1"), { target: { value: "Mèo kêu gì?" } });
    fireEvent.change(screen.getByLabelText("Đáp án của câu 1"), { target: { value: "Meo" } });
    expect(state().blocks?.[0]).toEqual({ type: "QUESTIONS", items: [{ text: "Mèo kêu gì?", answer: "Meo" }] });
    fireEvent.click(screen.getByRole("button", { name: /Đoạn chữ/ }));
    expect(state().blocks).toHaveLength(2);
    expect(state().blocks?.[1]).toEqual({ type: "TEXT", text: "" });
  });

  it("moves and deletes a block", () => {
    render(<Harness initial={{ title: "", body_text: "", blocks: [{ type: "TEXT", text: "A" }, { type: "TEXT", text: "B" }] }} />);
    fireEvent.click(screen.getByRole("button", { name: "Đưa khối 1 xuống" }));
    expect(state().blocks).toEqual([{ type: "TEXT", text: "B" }, { type: "TEXT", text: "A" }]);
    fireEvent.click(screen.getByRole("button", { name: "Xóa khối 1" }));
    expect(state().blocks).toEqual([{ type: "TEXT", text: "A" }]);
  });

  it("edits the plain body of a slide with no blocks and offers the picture tab", () => {
    const openMedia = vi.fn();
    render(<Harness initial={{ title: "", body_text: "", blocks: [] }} onChangeMedia={openMedia} />);
    fireEvent.change(screen.getByLabelText("Nội dung slide"), { target: { value: "Xin chào" } });
    expect(state().body_text).toBe("Xin chào");
    fireEvent.click(screen.getByRole("button", { name: "Thêm hình minh họa" }));
    expect(openMedia).toHaveBeenCalled();
  });
});
