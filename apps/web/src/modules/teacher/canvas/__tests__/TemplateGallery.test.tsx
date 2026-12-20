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
});
