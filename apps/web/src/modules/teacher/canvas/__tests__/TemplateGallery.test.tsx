import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("react-konva", () => import("../__mocks__/react-konva"));
vi.mock("../useCanvasImage", () => ({ useCanvasImage: () => null }));

import { CANVAS_TEMPLATES } from "../canvasTemplates";
import { TemplateGallery } from "../TemplateGallery";

afterEach(cleanup);

describe("TemplateGallery", () => {
  it("shows one card per template plus the classic slide", () => {
    render(<TemplateGallery onPick={() => {}} onClose={() => {}} />);
    expect(screen.getAllByRole("button", { name: /^Chọn mẫu/ })).toHaveLength(CANVAS_TEMPLATES.length + 1);
    expect(screen.getByRole("button", { name: /Slide chữ cổ điển/ })).toBeTruthy();
    expect(screen.getByRole("dialog")).toBeTruthy();
  });

  it("the first card is “Bài học có sẵn” and opens the ready-made lessons", () => {
    const onDecks = vi.fn(); const onPick = vi.fn();
    render(<TemplateGallery onPick={onPick} onClose={() => {}} onDecks={onDecks} />);
    const cards = screen.getByRole("dialog").querySelectorAll("ul > li > button");
    expect(cards[0].getAttribute("aria-label")).toBe("Bài học có sẵn");
    fireEvent.click(screen.getByRole("button", { name: "Bài học có sẵn" }));
    expect(onDecks).toHaveBeenCalledTimes(1);
    expect(onPick).not.toHaveBeenCalled();
  });

  it("picking a template calls onPick once with a fresh canvas", () => {
    const onPick = vi.fn();
    render(<TemplateGallery onPick={onPick} onClose={() => {}} />);
    fireEvent.click(screen.getByRole("button", { name: "Chọn mẫu Hai cột" }));
    expect(onPick).toHaveBeenCalledTimes(1);
    const choice = onPick.mock.calls[0][0];
    expect(choice.kind).toBe("FREE");
    expect(choice.canvas.type).toBe("CANVAS");
    expect(choice.canvas.elements.length).toBeGreaterThan(0);
    fireEvent.click(screen.getByRole("button", { name: "Chọn mẫu Hai cột" }));
    const second = onPick.mock.calls[1][0];
    expect(second.canvas.elements[0].id).not.toBe(choice.canvas.elements[0].id);
  });

  it("picking the classic card gives BLOCKS", () => {
    const onPick = vi.fn();
    render(<TemplateGallery onPick={onPick} onClose={() => {}} />);
    fireEvent.click(screen.getByRole("button", { name: /Slide chữ cổ điển/ }));
    expect(onPick).toHaveBeenCalledWith({ kind: "BLOCKS" });
  });

  it("closes with Escape and the close button", () => {
    const onClose = vi.fn();
    render(<TemplateGallery onPick={() => {}} onClose={onClose} />);
    fireEvent.keyDown(document, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "Đóng" }));
    expect(onClose).toHaveBeenCalledTimes(2);
  });

  it("every non-blank template has elements and fresh ids on every element", () => {
    for (const t of CANVAS_TEMPLATES) {
      const a = t.build(); const b = t.build();
      if (t.id !== "blank") expect(a.elements.length).toBeGreaterThan(0);
      const ids = new Set(a.elements.map((e) => e.id));
      expect(b.elements.every((e) => !ids.has(e.id))).toBe(true);
    }
  });

  it("picking a card does not call onClose; backdrop click closes", () => {
    const onPick = vi.fn(); const onClose = vi.fn();
    const { container } = render(<TemplateGallery onPick={onPick} onClose={onClose} />);
    fireEvent.click(screen.getByRole("button", { name: "Chọn mẫu Mở đầu" }));
    expect(onPick).toHaveBeenCalledTimes(1);
    expect(onClose).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("dialog"));
    expect(onClose).not.toHaveBeenCalled();
    fireEvent.click(container.firstElementChild as HTMLElement);
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("removes the Escape listener on unmount and stops Escape reaching the editor", () => {
    const onClose = vi.fn(); const editor = vi.fn();
    document.addEventListener("keydown", editor);
    const view = render(<TemplateGallery onPick={() => {}} onClose={onClose} />);
    fireEvent.keyDown(document.body, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(1);
    expect(editor).not.toHaveBeenCalled();
    view.unmount();
    fireEvent.keyDown(document.body, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(1);
    expect(editor).toHaveBeenCalledTimes(1);
    document.removeEventListener("keydown", editor);
  });

  it("moves focus into the dialog, wraps Tab, and restores focus on close", () => {
    const opener = document.createElement("button");
    document.body.appendChild(opener);
    opener.focus();
    const view = render(<TemplateGallery onPick={() => {}} onClose={() => {}} />);
    const dialog = screen.getByRole("dialog");
    expect(document.activeElement).toBe(dialog);
    const buttons = Array.from(dialog.querySelectorAll("button"));
    const first = buttons[0]; const last = buttons[buttons.length - 1];
    last.focus();
    fireEvent.keyDown(last, { key: "Tab" });
    expect(document.activeElement).toBe(first);
    fireEvent.keyDown(first, { key: "Tab", shiftKey: true });
    expect(document.activeElement).toBe(last);
    view.unmount();
    expect(document.activeElement).toBe(opener);
    opener.remove();
  });
});
