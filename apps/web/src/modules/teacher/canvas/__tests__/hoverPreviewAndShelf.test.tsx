import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const drawn = vi.hoisted(() => ({ calls: [] as number[], fail: false }));
vi.mock("../thumbnailRender", () => ({
  renderSnapshot: vi.fn(async (_canvas: unknown, _occurrence: string, width: number) => {
    drawn.calls.push(width);
    if (drawn.fail) throw new Error("no canvas");
    return new Blob(["x"]);
  }),
}));

import { HoverPreview, PREVIEW_DELAY_MS, type PreviewShot } from "../HoverPreview";
import { resetShotsForTests } from "../previewShots";
import { HorizontalShelf } from "../panel/HorizontalShelf";

const canvas = { type: "CANVAS" as const, background: "#FFFFFF", elements: [] };
beforeEach(() => {
  drawn.calls = []; drawn.fail = false;
  let made = 0;
  URL.createObjectURL = vi.fn(() => `blob:shot${++made}`);
  URL.revokeObjectURL = vi.fn();
});
afterEach(() => { cleanup(); resetShotsForTests(); vi.useRealTimers(); });

const card = (shots: PreviewShot[] = [{ key: "a", canvas }]) => render(<ul>
  <HoverPreview preview={() => ({ name: "Mở đầu", shots })}><button type="button">Thẻ<img src="blob:small" alt="" /></button></HoverPreview>
</ul>);
const item = () => screen.getByRole("listitem");
const preview = () => screen.queryByTestId("editor-hover-preview");
const wait = async (ms = PREVIEW_DELAY_MS) => { await act(async () => { await vi.advanceTimersByTimeAsync(ms); }); };

describe("the hover preview", () => {
  it("appears after a rest, drawn at twice its width, and is drawn only once", async () => {
    vi.useFakeTimers();
    card();
    fireEvent.pointerEnter(item());
    await wait(PREVIEW_DELAY_MS - 1);
    expect(preview()).toBeNull();
    await wait(1);
    await vi.waitFor(() => expect(preview()!.querySelector("img")?.getAttribute("src")).toBe("blob:shot1"));
    expect(drawn.calls).toEqual([840]);
    fireEvent.pointerLeave(item());
    expect(preview()).toBeNull();
    fireEvent.pointerEnter(item());
    await wait();
    await wait(10);
    expect(drawn.calls).toEqual([840]);
  });

  it("shows the card's small picture when the large one cannot be drawn", async () => {
    vi.useFakeTimers();
    drawn.fail = true;
    card();
    fireEvent.pointerEnter(item());
    await wait();
    await vi.waitFor(() => expect(preview()!.querySelector("img")?.getAttribute("src")).toBe("blob:small"));
  });

  it.each([
    ["leaving", () => fireEvent.pointerLeave(item())],
    ["Escape", () => fireEvent.keyDown(document.body, { key: "Escape" })],
    ["a press (the start of a drag)", () => fireEvent.pointerDown(screen.getByRole("button"))],
    ["scrolling", () => fireEvent.scroll(document.body)],
    ["the wheel", () => fireEvent.wheel(document.body)],
  ])("is gone on %s", async (_name, act_) => {
    vi.useFakeTimers();
    card([{ src: "/p.png" }]);
    fireEvent.pointerEnter(item());
    await wait();
    expect(preview()).not.toBeNull();
    act_();
    expect(preview()).toBeNull();
  });

  it("is not shown for touch, nor while something is being dragged over the card", async () => {
    vi.useFakeTimers();
    card();
    for (const init of [{ pointerType: "touch" }, { pointerType: "mouse", buttons: 1 }]) {
      const event = new Event("pointerover", { bubbles: true });
      Object.assign(event, init);
      fireEvent(item(), event);
      await wait();
      expect(preview()).toBeNull();
    }
    expect(drawn.calls).toEqual([]);
  });

  it("appears on keyboard focus", async () => {
    vi.useFakeTimers();
    card([{ src: "/p.png" }]);
    fireEvent.focus(screen.getByRole("button"));
    await wait();
    expect(preview()!.textContent).toContain("Mở đầu");
  });
});

describe("the sideways shelf", () => {
  const shelf = () => render(<div className="ed-add-scroll"><HorizontalShelf title="Bài mẫu"><li>a</li><li>b</li></HorizontalShelf></div>);
  const size = (row: HTMLElement) => {
    Object.defineProperty(row, "clientWidth", { value: 300, configurable: true });
    Object.defineProperty(row, "scrollWidth", { value: 900, configurable: true });
  };

  it("offers an arrow only where there is more, and scrolls by it", () => {
    shelf();
    const row = screen.getByRole("list");
    size(row);
    row.scrollBy = vi.fn();
    fireEvent.scroll(row);
    expect(screen.queryByRole("button", { name: "Xem mục trước: Bài mẫu" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Xem mục sau: Bài mẫu" }));
    expect(row.scrollBy).toHaveBeenCalledWith({ left: 240, behavior: "smooth" });
    row.scrollLeft = 600;
    fireEvent.scroll(row);
    expect(screen.queryByRole("button", { name: "Xem mục sau: Bài mẫu" })).toBeNull();
    expect(screen.getByRole("button", { name: "Xem mục trước: Bài mẫu" })).toBeTruthy();
  });

  it("“Xem tất cả” and back keep where the row and the panel were", () => {
    const view = shelf();
    const row = screen.getByRole("list");
    const panel = view.container.firstElementChild as HTMLElement;
    size(row);
    row.scrollLeft = 200;
    panel.scrollTop = 50;
    fireEvent.scroll(row);
    fireEvent.click(screen.getByRole("button", { name: "Xem tất cả Bài mẫu" }));
    row.scrollLeft = 0;
    panel.scrollTop = 0;
    fireEvent.click(screen.getByRole("button", { name: "Quay lại từ Bài mẫu" }));
    expect(row.scrollLeft).toBe(200);
    expect(panel.scrollTop).toBe(50);
  });
});
