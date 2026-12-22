import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { SlideBlocksView } from "../SlideBlocksView";
import { blockToText, cleanBlocks, isSlideBlock, isSlideLayout, textToBlock, type SlideBlock } from "../slideBlocks";

vi.mock("../../guides/guideApi", () => ({ guideApi: { photoUrl: vi.fn(() => Promise.resolve("blob:photo")), videoUrl: vi.fn(() => Promise.resolve("blob:clip")) } }));

describe("slide blocks", () => {
  it("round-trips the text forms of the editable blocks", () => {
    const questions: SlideBlock = { type: "QUESTIONS", items: [{ text: "Con gì?", answer: "Mèo" }, { text: "Mấy chân?" }] };
    const text = blockToText(questions);
    expect(text).toBe("Con gì? | Mèo\nMấy chân?");
    expect(textToBlock(questions, text ?? "")).toEqual({ type: "QUESTIONS", items: [{ text: "Con gì?", answer: "Mèo" }, { text: "Mấy chân?", answer: "" }] });
    const vocab: SlideBlock = { type: "VOCAB", items: [{ term: "thú", plain: "nhóm có lông" }] };
    expect(textToBlock(vocab, "thú | nhóm có lông")).toEqual(vocab);
  });

  it("drops empty blocks before saving and keeps media blocks", () => {
    const photo: SlideBlock = { type: "PHOTO", photo_id: "ill_cat" };
    const cleaned = cleanBlocks([{ type: "TEXT", text: "  " }, { type: "BULLETS", items: ["", " a "] }, photo, { type: "VOCAB", items: [{ term: "", plain: "x" }] }]);
    expect(cleaned).toEqual([{ type: "BULLETS", items: ["a"] }, photo]);
  });

  it("shows a question's answer only after the question is tapped", () => {
    render(<SlideBlocksView layout="QUESTIONS" blocks={[{ type: "QUESTIONS", items: [{ text: "Mèo kêu thế nào?", answer: "Mèo kêu meo meo." }, { text: "Mèo có mấy chân?" }] }]} />);
    expect(screen.queryByText(/meo meo/)).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /Mèo kêu thế nào\?/ }));
    expect(screen.getByText(/Mèo kêu meo meo\./)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Mèo kêu thế nào\?/ }));
    expect(screen.queryByText(/meo meo/)).toBeNull();
    expect(screen.queryByRole("button", { name: /mấy chân/ })).toBeNull();
  });

  it("knows the layouts and block types", () => {
    expect(isSlideLayout("OBSERVE")).toBe(true);
    expect(isSlideLayout("NOPE")).toBe(false);
    expect(isSlideBlock({ type: "SAFETY", items: [] })).toBe(true);
    expect(isSlideBlock({ type: "NOPE" })).toBe(false);
  });

  it("shows text, vocabulary and safety blocks with no edit control", () => {
    render(<SlideBlocksView layout="SAFETY" blocks={[
      { type: "TEXT", text: "Xin chào" },
      { type: "VOCAB", items: [{ term: "thú", plain: "nhóm có lông" }] },
      { type: "SAFETY", items: ["Không kéo đuôi"] },
    ]} />);
    expect(screen.getByText("Xin chào")).toBeTruthy();
    expect(screen.getByText("thú")).toBeTruthy();
    expect(screen.getByText("Không kéo đuôi")).toBeTruthy();
    expect(screen.queryByRole("textbox")).toBeNull();
  });

  it("fits photo markings to the actual image, even when the slide frame is a different shape", async () => {
    const { container } = render(<SlideBlocksView layout="OBSERVE" blocks={[{
      type: "PHOTO", photo_id: "ill_fish", caption: "Cá", aspect: 1,
      marks: [{ label: "đuôi", x: 0.5, y: 0.25, w: 0.25, h: 0.25 }],
    }]} />);
    const image = await screen.findByRole("img", { name: "Cá" });
    expect(container.querySelector("ellipse")).toBeNull();
    Object.defineProperties(image, { naturalWidth: { value: 800 }, naturalHeight: { value: 400 } });
    fireEvent.load(image);
    const svg = container.querySelector(".sb-photo-frame svg");
    expect(svg?.getAttribute("viewBox")).toBe("0 0 800 400");
    expect(svg?.getAttribute("preserveAspectRatio")).toBe("xMidYMid meet");
    const mark = svg?.querySelector("ellipse");
    expect(mark?.getAttribute("cx")).toBe("500");
    expect(mark?.getAttribute("cy")).toBe("150");
    expect(mark?.getAttribute("rx")).toBe("100");
    expect(mark?.getAttribute("ry")).toBe("50");
  });

  it("steps through a drawing", () => {
    render(<SlideBlocksView layout="DRAW_STEPS" blocks={[{ type: "DRAW_STEPS", steps: [{ text: "Vẽ thân", strokes: [[[10, 10], [20, 20]]] }, { text: "Vẽ đầu", strokes: [[[30, 30], [40, 40]]] }] }]} />);
    expect(screen.getByText("Vẽ thân")).toBeTruthy();
    screen.getByRole("button", { name: "Bước tiếp" }).click();
    return screen.findByText("Vẽ đầu");
  });
});
