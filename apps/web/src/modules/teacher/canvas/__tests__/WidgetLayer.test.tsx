import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { WidgetLayer, WidgetBody, embedUrlOf } from "../WidgetLayer";
import type { CanvasVideo, CanvasWidget } from "../canvasTypes";

const base = { x: 100, y: 50, w: 400, h: 200, rotation: 30 };
const questions: CanvasWidget = {
  ...base, id: "w1", type: "WIDGET",
  block: { type: "QUESTIONS", items: [{ text: "Con gì kêu meo meo?", answer: "Con mèo" }] } as never,
};
const vocab: CanvasWidget = { ...base, id: "w2", x: 600, y: 300, rotation: 0, type: "WIDGET", block: { type: "VOCAB", items: [{ term: "Cánh", plain: "Dùng để bay" }] } as never };

afterEach(cleanup);

describe("WidgetLayer", () => {
  it("renders one positioned box per widget", () => {
    const { container } = render(<WidgetLayer elements={[questions, vocab]} scale={0.5} interactive />);
    const boxes = container.querySelectorAll<HTMLElement>("[data-widget]");
    expect(boxes).toHaveLength(2);
    expect(boxes[0].dataset.widget).toBe("w1");
    expect(boxes[0].style.left).toBe("50px");
    expect(boxes[0].style.top).toBe("25px");
    expect(boxes[0].style.width).toBe("200px");
    expect(boxes[0].style.height).toBe("100px");
    expect(boxes[0].style.transform).toBe("rotate(30deg)");
    expect(boxes[1].style.left).toBe("300px");
  });

  it("reveals an answer on click when interactive", () => {
    render(<WidgetLayer elements={[questions]} scale={1} interactive />);
    expect(screen.queryByText("Con mèo")).toBeNull();
    fireEvent.click(screen.getByText("Con gì kêu meo meo?"));
    expect(screen.getByText("Con mèo")).toBeTruthy();
  });

  it("turns pointer events off when not interactive", () => {
    const { container } = render(<WidgetLayer elements={[questions]} scale={1} interactive={false} />);
    expect(container.querySelector<HTMLElement>("[data-widget]")!.style.pointerEvents).toBe("none");
  });

  it("does not crash on a payload with missing nested fields", () => {
    const broken = { ...questions, block: { type: "QUESTIONS" } as never };
    vi.spyOn(console, "error").mockImplementation(() => undefined);
    const { container } = render(<WidgetLayer elements={[broken]} scale={1} interactive />);
    expect(container.querySelector("[role=note]")).toBeTruthy();
  });
});

describe("video", () => {
  const video = (url: string): CanvasVideo => ({ ...base, id: "v1", type: "VIDEO", url });
  const box = { x: 0, y: 0, w: 400, h: 200, scale: 1 };

  it("derives the embed url from raw and normalised urls", () => {
    expect(embedUrlOf("https://www.youtube.com/watch?v=dQw4w9WgXcQ")).toBe("https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ");
    expect(embedUrlOf("https://youtu.be/dQw4w9WgXcQ")).toBe("https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ");
    expect(embedUrlOf("https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ")).toBe("https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ");
    expect(embedUrlOf("https://vimeo.com/123456")).toBe("https://player.vimeo.com/video/123456");
    expect(embedUrlOf("https://player.vimeo.com/video/123456")).toBe("https://player.vimeo.com/video/123456");
  });

  it("renders a sandboxed iframe with the embed url", () => {
    const { container } = render(<>{WidgetBody({ el: video("https://youtu.be/dQw4w9WgXcQ"), box, interactive: true })}</>);
    const frame = container.querySelector("iframe")!;
    expect(frame.getAttribute("src")).toBe("https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ");
    expect(frame.getAttribute("sandbox")).toBe("allow-scripts allow-same-origin allow-presentation");
    expect(frame.getAttribute("referrerpolicy")).toBe("strict-origin-when-cross-origin");
    expect(frame.getAttribute("title")).toBeTruthy();
    // allow="fullscreen" alone: with allowfullscreen as well the browser logs a warning on every video.
    expect(frame.getAttribute("allow")).toContain("fullscreen");
    expect(frame.hasAttribute("allowfullscreen")).toBe(false);
  });

  it.each(["javascript:alert(1)", "https://evil.example/embed/dQw4w9WgXcQ", "http://youtu.be/dQw4w9WgXcQ", ""])("refuses %s", (url) => {
    const { container } = render(<>{WidgetBody({ el: video(url), box, interactive: true })}</>);
    expect(container.querySelector("iframe")).toBeNull();
    expect(container.querySelector("[role=note]")!.textContent).toContain("video");
  });
});
