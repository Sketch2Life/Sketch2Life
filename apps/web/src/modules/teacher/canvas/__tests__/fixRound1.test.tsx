import { readFileSync } from "node:fs";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AddPanel } from "../AddPanel";
import { HoverPreview, PREVIEW_DELAY_MS } from "../HoverPreview";
import { NOTICE_MS, useAutoDismiss } from "../useAutoDismiss";
import type { PanelTabId } from "../panel/panelItems";

vi.mock("../../../../shared/api/teacherPresentationApi", () => ({ teacherPresentationApi: { guideSlideSubjects: async () => [] } }));
afterEach(() => { cleanup(); vi.useRealTimers(); });

function Notice() {
  const [message, setMessage] = useState<string | null>("Đã thêm bác sĩ");
  const hold = useAutoDismiss(message, () => setMessage(null));
  return message ? <p {...hold} tabIndex={0}>{message}</p> : null;
}

it("a short message goes away by itself, but not while the pointer or focus is on it", () => {
  vi.useFakeTimers();
  render(<Notice />);
  const text = () => screen.queryByText("Đã thêm bác sĩ");
  for (const [on, off] of [[fireEvent.pointerEnter, fireEvent.pointerLeave], [fireEvent.focus, fireEvent.blur]]) {
    on(text()!);
    act(() => { vi.advanceTimersByTime(NOTICE_MS * 2); });
    expect(text()).not.toBeNull();
    off(text()!);
  }
  act(() => { vi.advanceTimersByTime(NOTICE_MS - 1); });
  expect(text()).not.toBeNull();
  act(() => { vi.advanceTimersByTime(1); });
  expect(text()).toBeNull();
});

it("after a click, a card that comes to rest under the pointer shows no preview until the pointer really moves", () => {
  vi.useFakeTimers();
  render(<ul>{["a", "b"].map((name) => <HoverPreview key={name} preview={() => ({ name, shots: [] })}><button type="button">{name}</button></HoverPreview>)}</ul>);
  const [a, b] = screen.getAllByRole("listitem");
  const pointer = (type: "pointerover" | "pointerout", target: Element, x: number) => {
    const event = new MouseEvent(type, { bubbles: true, clientX: x, clientY: 10, relatedTarget: document.body });
    Object.assign(event, { pointerType: "mouse" });
    fireEvent(target, event);
  };
  const rest = () => act(() => { vi.advanceTimersByTime(PREVIEW_DELAY_MS); });
  fireEvent.click(a.firstElementChild!, { detail: 1, clientX: 50, clientY: 10 });
  // The page moved: the other card is now under the still pointer.
  pointer("pointerover", b, 50);
  rest();
  expect(screen.queryByTestId("editor-hover-preview")).toBeNull();
  pointer("pointerout", b, 50);
  pointer("pointerover", b, 80);
  rest();
  expect(screen.getByTestId("editor-hover-preview").textContent).toBe("b");
});

it("a search stays with the tab it was typed in", () => {
  function Panel() {
    const [tab, setTab] = useState<PanelTabId>("lessons");
    return <AddPanel tab={tab} onTab={setTab} open onToggle={() => {}} occurrenceId="o" canAdd onAddItem={() => {}} onAddSlideCard={() => {}} />;
  }
  render(<Panel />);
  fireEvent.change(screen.getByRole("searchbox"), { target: { value: "meo" } });
  fireEvent.click(screen.getByRole("tab", { name: "Thành phần" }));
  expect((screen.getByRole("searchbox") as HTMLInputElement).value).toBe("");
  expect(screen.getByRole("button", { name: "Hình elip" })).toBeTruthy();
});

describe("words inside a canvas widget", () => {
  const css = readFileSync("src/shared/slides/slide-blocks.css", "utf8");
  const light = (hex: string) => {
    const full = hex.length === 4 ? [...hex.slice(1)].map((c) => c + c).join("") : hex.slice(1);
    const [r, g, b] = [0, 2, 4].map((at) => parseInt(full.slice(at, at + 2), 16) / 255).map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const contrast = (a: string, b: string) => (Math.max(light(a), light(b)) + 0.05) / (Math.min(light(a), light(b)) + 0.05);

  it.each([
    ["words", "#1f2937", "#fffdf8"], ["muted words", "#4b5563", "#fffdf8"], ["accent words", "#6b3fb5", "#fffdf8"], ["drawing accent", "#2558b0", "#fffdf8"],
    ["white on an accent button", "#ffffff", "#6b3fb5"], ["white on the drawing button", "#ffffff", "#2558b0"], ["a disabled button", "#4b5563", "#f3f4f6"],
    ["the enlarged drawing", "#fbf7ff", "#170d2b"], ["disabled there", "#b9b1ca", "#170d2b"],
  ])("%s: at least 4.5 to 1", (_name, ink, paper) => {
    for (const colour of [ink, paper]) expect(css + "#ffffff").toContain(colour);
    expect(contrast(ink, paper)).toBeGreaterThanOrEqual(4.5);
  });
});
