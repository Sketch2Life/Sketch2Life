import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("react-konva", () => import("../__mocks__/react-konva"));
vi.mock("../useCanvasImage", () => ({ useCanvasImage: () => null }));

import { DeckDialog, type DeckPick } from "../DeckDialog";
import type { CanvasBlock } from "../canvasTypes";

afterEach(cleanup);

const textsOf = (slide: CanvasBlock) => slide.elements.flatMap((el) => (el.type === "TEXT" ? [el.text] : []));
const open = (props: Partial<Parameters<typeof DeckDialog>[0]> = {}) => {
  const onPick = vi.fn<(pick: DeckPick) => string | null>(() => null);
  const onClose = vi.fn();
  render(<DeckDialog onPick={onPick} onClose={onClose} canReplace slideCount={3} {...props} />);
  return { onPick, onClose, dialog: screen.getByRole("dialog", { name: "Bài học có sẵn" }) };
};
const topicField = () => screen.getByLabelText("Tên bài vẽ") as HTMLInputElement;

describe("DeckDialog", () => {
  it("shows the three ready-made lessons with their slide counts", () => {
    const { dialog } = open();
    for (const [name, count] of [["Vẽ theo từng bước", 8], ["Quan sát và gọi tên", 7], ["Ôn tập vui", 6]] as const) {
      const card = within(dialog).getByRole("button", { name: new RegExp(`^${name}`) });
      expect(card.textContent).toContain(`${count} slide`);
    }
    expect(within(dialog).getByRole("button", { name: /^Vẽ theo từng bước/ }).getAttribute("aria-pressed")).toBe("true");
  });

  it("puts focus on the topic field, with the placeholder", () => {
    open();
    expect(document.activeElement).toBe(topicField());
    expect(topicField().placeholder).toBe("con mèo");
  });

  it("Enter in the topic field submits the picked deck once, with the topic in the slides", () => {
    const { onPick } = open();
    fireEvent.change(topicField(), { target: { value: "con mèo" } });
    fireEvent.keyDown(topicField(), { key: "Enter" });
    expect(onPick).toHaveBeenCalledTimes(1);
    const pick = onPick.mock.calls[0][0];
    expect(pick.deckId).toBe("draw-steps");
    expect(pick.mode).toBe("append");
    expect(pick.slides).toHaveLength(8);
    expect(textsOf(pick.slides[0])).toContain("Hôm nay chúng ta vẽ con mèo");
  });

  it("the primary button names the slide count and follows the chosen deck", () => {
    const { onPick, dialog } = open();
    expect(within(dialog).getByRole("button", { name: "Thêm 8 slide" })).toBeTruthy();
    fireEvent.click(within(dialog).getByRole("button", { name: /^Ôn tập vui/ }));
    fireEvent.click(within(dialog).getByRole("button", { name: "Thêm 6 slide" }));
    expect(onPick.mock.calls[0][0].deckId).toBe("review-fun");
    expect(onPick.mock.calls[0][0].slides).toHaveLength(6);
  });

  it("an empty topic is allowed and becomes “bài vẽ”", () => {
    const { onPick, dialog } = open();
    const button = within(dialog).getByRole("button", { name: "Thêm 8 slide" }) as HTMLButtonElement;
    expect(button.disabled).toBe(false);
    fireEvent.click(button);
    expect(textsOf(onPick.mock.calls[0][0].slides[0])).toContain("Hôm nay chúng ta vẽ bài vẽ");
  });

  it("the theme choice changes the built colours (sun by default)", () => {
    const { onPick, dialog } = open();
    const sun = within(dialog).getByRole("radio", { name: "Nắng vàng" }) as HTMLInputElement;
    expect(sun.checked).toBe(true);
    expect(within(dialog).getAllByRole("radio", { name: /Nắng vàng|Trời xanh|Bạc hà|Dâu tây|Cát ấm/ })).toHaveLength(5);
    fireEvent.click(within(dialog).getByRole("button", { name: "Thêm 8 slide" }));
    expect(onPick.mock.calls[0][0].slides[0].background).toBe("#FFD54F");
    fireEvent.click(within(dialog).getByRole("radio", { name: "Trời xanh" }));
    fireEvent.click(within(dialog).getByRole("button", { name: "Thêm 8 slide" }));
    expect(onPick.mock.calls[1][0].slides[0].background).toBe("#8EC5FF");
  });

  it("offers replace only when canReplace, with the inline warning, and picks mode replace", () => {
    open({ canReplace: false });
    expect(screen.queryByRole("radio", { name: "Thay thế bài hiện tại" })).toBeNull();
    expect((screen.getByRole("radio", { name: "Cuối bài" }) as HTMLInputElement).checked).toBe(true);
    cleanup();

    const { onPick, dialog } = open({ canReplace: true });
    expect(screen.queryByText("Các slide hiện có sẽ bị thay thế. Bạn có thể hoàn tác.")).toBeNull();
    fireEvent.click(within(dialog).getByRole("radio", { name: "Thay thế bài hiện tại" }));
    expect(screen.getByText("Các slide hiện có sẽ bị thay thế. Bạn có thể hoàn tác.")).toBeTruthy();
    fireEvent.click(within(dialog).getByRole("button", { name: "Thêm 8 slide" }));
    expect(onPick.mock.calls[0][0].mode).toBe("replace");
  });

  it("the live preview shows the topic after a short pause, with at most three live stages", async () => {
    const { dialog } = open();
    const preview = within(dialog).getByRole("region", { name: "Xem trước bộ slide" });
    expect(preview.querySelectorAll('[data-konva="Stage"]').length).toBeLessThanOrEqual(3);
    expect(dialog.querySelectorAll('[data-konva="Stage"]').length).toBeLessThanOrEqual(3);
    fireEvent.change(topicField(), { target: { value: "con mèo ấ ệ ữ ở Ợ Ắ Ằ Ẳ Ẵ Ặ" } });
    await waitFor(() => expect(preview.querySelector('[data-konva="Text"][data-text="Hôm nay chúng ta vẽ con mèo ấ ệ ữ ở Ợ Ắ Ằ Ẳ Ẵ Ặ"]')).not.toBeNull());
  });

  it("keeps a topic with braces or HTML as plain text", () => {
    const { onPick } = open();
    fireEvent.change(topicField(), { target: { value: "<b>{topic}</b> mèo" } });
    fireEvent.keyDown(topicField(), { key: "Enter" });
    const all = onPick.mock.calls[0][0].slides.flatMap(textsOf).join("\n");
    expect(all).not.toMatch(/[{}<>]/);
  });

  it("ignores Enter while an IME composition is open", () => {
    const { onPick } = open();
    fireEvent.change(topicField(), { target: { value: "con meo" } });
    fireEvent.keyDown(topicField(), { key: "Enter", isComposing: true });
    fireEvent.keyDown(topicField(), { key: "Enter", keyCode: 229 });
    expect(onPick).not.toHaveBeenCalled();
    fireEvent.keyDown(topicField(), { key: "Enter" });
    expect(onPick).toHaveBeenCalledTimes(1);
  });

  it("shows a refusal inline as an alert and keeps the topic and theme", () => {
    const { onPick, dialog } = open();
    onPick.mockReturnValueOnce("Bài đã có đủ 100 slide. Hãy xóa bớt trước khi thêm.");
    fireEvent.change(topicField(), { target: { value: "con mèo" } });
    fireEvent.click(within(dialog).getByRole("radio", { name: "Bạc hà" }));
    fireEvent.click(within(dialog).getByRole("button", { name: "Thêm 8 slide" }));
    expect(within(dialog).getByRole("alert").textContent).toBe("Bài đã có đủ 100 slide. Hãy xóa bớt trước khi thêm.");
    expect(topicField().value).toBe("con mèo");
    expect((within(dialog).getByRole("radio", { name: "Bạc hà" }) as HTMLInputElement).checked).toBe(true);
    fireEvent.click(within(dialog).getByRole("button", { name: "Thêm 8 slide" }));
    expect(within(dialog).queryByRole("alert")).toBeNull();
  });

  it("disables replace with a note when the saved slides plus the deck pass 50 operations", () => {
    const { onPick, dialog } = open({ canReplace: true, savedSlideCount: 43 });
    const replace = within(dialog).getByRole("radio", { name: "Thay thế bài hiện tại" }) as HTMLInputElement;
    expect(replace.disabled).toBe(true);
    expect(within(dialog).getByText(/quá nhiều slide đã lưu để thay thế một lần/)).toBeTruthy();
    fireEvent.click(within(dialog).getByRole("button", { name: /^Ôn tập vui/ }));
    expect((within(dialog).getByRole("radio", { name: "Thay thế bài hiện tại" }) as HTMLInputElement).disabled).toBe(false);
    expect(within(dialog).queryByText(/quá nhiều slide đã lưu/)).toBeNull();
    fireEvent.click(within(dialog).getByRole("radio", { name: "Thay thế bài hiện tại" }));
    fireEvent.click(within(dialog).getByRole("button", { name: /^Vẽ theo từng bước/ }));
    fireEvent.click(within(dialog).getByRole("button", { name: "Thêm 8 slide" }));
    expect(onPick.mock.calls[0][0].mode).toBe("append");
  });

  it("opens with a preselected deck", () => {
    const { onPick, dialog } = open({ initialDeckId: "observe-name" });
    expect(within(dialog).getByRole("button", { name: /^Quan sát và gọi tên/ }).getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(within(dialog).getByRole("button", { name: "Thêm 7 slide" }));
    expect(onPick.mock.calls[0][0].deckId).toBe("observe-name");
  });

  it("warns inside the dialog when appending would pass 100 slides", () => {
    open({ slideCount: 95, canReplace: true });
    expect(screen.getByText("Bài đã có đủ 100 slide. Hãy xóa bớt trước khi thêm.")).toBeTruthy();
  });

  it("closes with Escape and with “Đóng”, and wraps Tab inside", () => {
    const opener = document.createElement("button");
    document.body.appendChild(opener);
    opener.focus();
    const { onClose, dialog } = open();
    fireEvent.keyDown(document.body, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(1);
    fireEvent.click(within(dialog).getByRole("button", { name: "Đóng" }));
    expect(onClose).toHaveBeenCalledTimes(2);
    const items = Array.from(dialog.querySelectorAll<HTMLElement>("button:not([disabled]), input:not([disabled])"));
    const first = items[0]; const last = items[items.length - 1];
    last.focus();
    fireEvent.keyDown(last, { key: "Tab" });
    expect(document.activeElement).toBe(first);
    fireEvent.keyDown(first, { key: "Tab", shiftKey: true });
    expect(document.activeElement).toBe(last);
    cleanup();
    expect(document.activeElement).toBe(opener);
    opener.remove();
  });
});
