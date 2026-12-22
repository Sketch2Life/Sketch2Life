import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("react-konva", () => import("../__mocks__/react-konva"));
vi.mock("../useCanvasImage", () => ({ useCanvasImage: () => null, preloadCanvasImages: vi.fn(async () => {}) }));

import { stageStats } from "../__mocks__/react-konva";
import { LessonLibrary, type LessonPick } from "../LessonLibrary";
import { READY_LESSONS } from "../readyLessons";
import { resetThumbnailQueueForTests } from "../thumbnailQueue";

let urlCount = 0;
beforeEach(() => {
  urlCount = 0;
  URL.createObjectURL = vi.fn(() => `blob:lib${++urlCount}`);
  URL.revokeObjectURL = vi.fn();
  stageStats.reset();
});
afterEach(() => { cleanup(); resetThumbnailQueueForTests(); });

function setup(overrides: { afterSlide?: { id: string; number: number }; onPick?: (pick: LessonPick) => string | null } = {}) {
  const { onPick, ...rest } = overrides;
  const props = { ...rest, onPick: vi.fn<(pick: LessonPick) => string | null>(onPick ?? (() => null)) };
  render(<LessonLibrary {...props} />);
  return { props, dialog: screen.getByTestId("editor-lesson-library") };
}
const cards = () => screen.queryAllByTestId("editor-lesson-card");
const open = (title: string) => fireEvent.click(screen.getByRole("button", { name: `Xem bài: ${title}` }));

describe("LessonLibrary", () => {
  it("shows every ready lesson as a picture and a name only; the rest is in the opened lesson", async () => {
    const { dialog } = setup();
    expect(cards()).toHaveLength(READY_LESSONS.length);
    const cat = within(dialog).getByRole("listitem", { name: "Vẽ con mèo" });
    const lesson = READY_LESSONS.find((l) => l.title === "Vẽ con mèo")!;
    expect(cat.textContent).toBe("Vẽ con mèo");
    await waitFor(() => expect(within(dialog).queryAllByTestId("editor-lesson-thumbnail")).toHaveLength(READY_LESSONS.length));
    // Previews are snapshots: no live Stage stays mounted.
    expect(dialog.querySelector('[data-konva="Stage"]')).toBeNull();
    expect(stageStats.live).toBe(0);
    expect(stageStats.max).toBeLessThanOrEqual(1);
    open("Vẽ con mèo");
    for (const text of [lesson.ageHint, `${lesson.slideCount} slide`, lesson.summary]) expect(within(dialog).getByText(text)).toBeTruthy();
    expect(cards()).toHaveLength(0);
    fireEvent.click(within(dialog).getByRole("button", { name: "Quay lại" }));
    expect(cards()).toHaveLength(READY_LESSONS.length);
  });

  it("search by name narrows the cards", () => {
    const view = render(<LessonLibrary externalQuery="con ca" onPick={() => null} />);
    expect(cards().map((c) => c.getAttribute("aria-label"))).toEqual(["Vẽ con cá"]);
    view.rerender(<LessonLibrary externalQuery="khủng long" onPick={() => null} />);
    expect(cards()).toHaveLength(0);
  });

  it("“Dùng cả bài” hands over every slide with fresh ids, after the current slide unless the end is chosen", () => {
    const { props, dialog } = setup({ afterSlide: { id: "s3", number: 3 } });
    open("Vẽ con cá");
    const lesson = READY_LESSONS.find((l) => l.title === "Vẽ con cá")!;
    const whole = () => fireEvent.click(within(dialog).getByRole("button", { name: `Dùng cả bài (${lesson.slideCount} slide)` }));
    whole();
    const pick = props.onPick.mock.calls[0][0];
    expect(pick.slides).toHaveLength(lesson.slideCount);
    expect(pick.afterId).toBe("s3");
    expect(pick.lessonId).toBe(lesson.id);
    fireEvent.click(within(dialog).getByRole("radio", { name: "Cuối bài" }));
    whole();
    expect(props.onPick.mock.calls[1][0].afterId).toBeNull();
  });

  it("a refusal stays visible inside the open library", () => {
    const { dialog } = setup({ onPick: vi.fn(() => "Bài đã có đủ 100 slide. Hãy xóa bớt trước khi thêm.") });
    open("Vẽ con mèo");
    fireEvent.click(within(dialog).getByRole("button", { name: /^Dùng cả bài/ }));
    expect(within(dialog).getByRole("alert").textContent).toBe("Bài đã có đủ 100 slide. Hãy xóa bớt trước khi thêm.");
  });

  it("chosen slides are handed over alone, in the order of the lesson", async () => {
    const { props, dialog } = setup();
    open("Vẽ con mèo");
    const picker = within(dialog).getByRole("group", { name: "Chọn slide của bài Vẽ con mèo" });
    const boxes = within(picker).getAllByRole("checkbox");
    const lesson = READY_LESSONS.find((l) => l.title === "Vẽ con mèo")!;
    expect(boxes).toHaveLength(lesson.slideCount);
    expect(within(dialog).queryByRole("button", { name: /slide đã chọn/ })).toBeNull();
    fireEvent.click(boxes[4]);
    fireEvent.click(boxes[2]);
    fireEvent.click(within(dialog).getByRole("button", { name: "Thêm 2 slide đã chọn" }));
    const pick = props.onPick.mock.calls[0][0];
    expect(pick.slides.map((slide) => slide.elements.length)).toEqual([2, 4].map((at) => lesson.build()[at].elements.length));
    await waitFor(() => expect(within(picker).queryAllByTestId("editor-lesson-thumbnail").length).toBe(lesson.slideCount));
  });

  it("is an inline section of the panel, never a dialog, and has no close button", () => {
    const { dialog } = setup();
    expect(dialog.getAttribute("role")).toBeNull();
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.queryByRole("button", { name: "Đóng" })).toBeNull();
  });
});
