import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { getDragSession, endLibraryDrag } from "../../libraryDrag";
import { GuideTab, type GuideImport } from "../GuideTab";

vi.mock("react-konva", () => { throw new Error("Guide thumbnails must not load Konva"); });
vi.mock("../../../../../shared/guides/usePhotoUrls", () => ({
  usePhotoUrls: () => ({ want: vi.fn(), urlOf: () => "/cat.png" }),
}));
afterEach(() => { endLibraryDrag(); cleanup(); vi.restoreAllMocks(); });

const options = (extra: Partial<GuideImport> = {}): GuideImport => ({
  subjects: [{ subject_id: "cat", name_vi: "Con mèo" }, { subject_id: "fish", name_vi: "Con cá" }] as GuideImport["subjects"],
  loading: null, preload: vi.fn(), pick: vi.fn(), drop: vi.fn(), ...extra,
});

it("shows only the pictures of the subjects: no steps, no age, no add-everything button", () => {
  const view = render(<GuideTab guide={options()} query="" />);
  expect(screen.getAllByRole("button").map((button) => button.getAttribute("aria-label"))).toEqual(["Con mèo", "Con cá"]);
  expect(screen.queryByRole("combobox")).toBeNull();
  expect(view.container.textContent).toBe("Con mèoCon cá");
  view.rerender(<GuideTab guide={options()} query="meo" />);
  expect(screen.queryByRole("button", { name: "Con cá" })).toBeNull();
});

it("a click asks for one slide of that subject; hovering loads it early and shows a larger picture", () => {
  const guide = options();
  render(<GuideTab guide={guide} query="" />);
  const tile = screen.getByRole("button", { name: "Con cá" });
  vi.useFakeTimers();
  fireEvent.pointerEnter(tile.closest("li")!);
  expect(guide.preload).toHaveBeenCalledWith("fish");
  act(() => { vi.advanceTimersByTime(250); });
  expect(screen.getByTestId("editor-hover-preview").textContent).toContain("Con cá");
  fireEvent.pointerLeave(tile.closest("li")!);
  expect(screen.queryByTestId("editor-hover-preview")).toBeNull();
  vi.useRealTimers();
  fireEvent.click(tile);
  expect(guide.pick).toHaveBeenCalledExactlyOnceWith("fish");
});

it("a drag carries one drawing box that is fetched where it is dropped", () => {
  const guide = options();
  render(<GuideTab guide={guide} query="" />);
  const tile = screen.getByRole("button", { name: "Con mèo" });
  fireEvent.pointerDown(tile, { button: 0, pointerId: 1, clientX: 10, clientY: 10 });
  fireEvent.pointerMove(window, { pointerId: 1, clientX: 60, clientY: 60 });
  const session = getDragSession()!;
  expect(session.elements).toMatchObject([{ type: "WIDGET", w: 720, h: 400 }]);
  session.item.later!("slide-a", { x: 1, y: 2, w: 720, h: 400 });
  expect(guide.drop).toHaveBeenCalledWith("cat", "slide-a", { x: 1, y: 2, w: 720, h: 400 });
  expect(guide.preload).toHaveBeenCalledWith("cat");
});

it("cannot be used twice while a drawing is loading", () => {
  const guide = options({ loading: "cat" });
  render(<GuideTab guide={guide} query="" />);
  for (const button of screen.getAllByRole("button")) expect((button as HTMLButtonElement).disabled).toBe(true);
  expect(screen.getByRole("status").textContent).toContain("Đang tải hình vẽ");
});

it("says when the lesson has no drawing guide", () => {
  render(<GuideTab guide={options({ subjects: [] })} query="" />);
  expect(screen.getByText("Bài này chưa có hướng dẫn vẽ.")).toBeTruthy();
});
