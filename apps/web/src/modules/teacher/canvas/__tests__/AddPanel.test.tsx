import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { afterEach, expect, it, vi } from "vitest";
import { AddPanel } from "../AddPanel";
import { KID_FORBIDDEN, visibleLabels as scanLabels } from "./labelScan";
import { readPanelTab, type PanelTabId } from "../panel/panelItems";

vi.mock("react-konva", () => { throw new Error("The add panel must stay independent of Konva"); });
vi.mock("../../../../shared/api/teacherPresentationApi", () => ({
  teacherPresentationApi: { guideSlideSubjects: async () => [] },
}));

afterEach(() => { cleanup(); sessionStorage.clear(); });

function mount(disabled = false) {
  const onAddItem = vi.fn();
  function Harness() {
    const [tab, setTab] = useState<PanelTabId>(readPanelTab);
    return <AddPanel tab={tab} onTab={setTab} open onToggle={() => {}} occurrenceId="o"
      canAdd onAddItem={onAddItem} onAddSlideCard={() => {}} disabled={disabled} />;
  }
  return { ...render(<Harness />), onAddItem };
}

it("offers five roving tabs, switches content and remembers the tab on remount", () => {
  const { unmount } = mount();
  const tabs = screen.getAllByRole("tab");
  expect(tabs.map((tab) => tab.textContent)).toEqual(["Mẫu", "Thành phần", "Văn bản", "Tải lên", "Hướng dẫn vẽ"]);
  expect(tabs.map((tab) => tab.tabIndex)).toEqual([-1, 0, -1, -1, -1]);
  fireEvent.keyDown(tabs[0], { key: "End" });
  expect(document.activeElement).toBe(tabs[4]);
  fireEvent.keyDown(tabs[4], { key: "ArrowRight" });
  expect(screen.getByRole("tabpanel", { name: "Mẫu" })).toBeTruthy();
  unmount();
  mount();
  expect(screen.getByRole("tabpanel", { name: "Mẫu" })).toBeTruthy();
});

it("finds shapes with or without Vietnamese diacritics and adds exactly once", () => {
  const { onAddItem } = mount();
  expect(screen.getAllByTestId(/^editor-library-item-shape-/)).toHaveLength(6);
  const search = screen.getByRole("searchbox");
  for (const query of ["tròn", "tron"]) {
    fireEvent.change(search, { target: { value: query } });
    expect(screen.getAllByTestId(/^editor-library-item-shape-/)).toHaveLength(1);
  }
  const circle = screen.getByRole("button", { name: "Hình elip" });
  fireEvent.click(circle);
  expect(onAddItem).toHaveBeenCalledTimes(1);
  expect(document.activeElement).toBe(circle);
});

it("exposes the three text presets and a plain text item", () => {
  mount();
  fireEvent.click(screen.getByRole("tab", { name: "Văn bản" }));
  for (const name of ["Tiêu đề", "Tiêu đề phụ", "Nội dung", "Thêm ô văn bản"]) {
    expect(screen.getByRole("button", { name })).toBeTruthy();
  }
});

it("disables adding while busy", () => {
  const { onAddItem } = mount(true);
  fireEvent.click(screen.getByRole("button", { name: "Hình elip" }));
  expect(onAddItem).not.toHaveBeenCalled();
});

/** The one label table: PANEL_TITLE and PANEL_TABS. Old names must never come back as visible labels. */
const FORBIDDEN_LABELS = ["Kho slide", "Bài có sẵn", "Hướng dẫn SVG", "Thư viện"];
const visibleLabels = (root: ParentNode) => [
  root.textContent ?? "",
  ...Array.from(root.querySelectorAll("[aria-label],[title],[placeholder]")).flatMap((el) => [el.getAttribute("aria-label"), el.getAttribute("title"), el.getAttribute("placeholder")]),
].filter(Boolean).join("\n");

it("uses one label table and shows no forbidden or colliding label on any tab", async () => {
  mount();
  expect(screen.getByRole("complementary", { name: "Thêm vào slide" })).toBeTruthy();
  for (const tab of screen.getAllByRole("tab")) {
    fireEvent.click(tab);
    await screen.findByRole("tabpanel", { name: tab.textContent ?? "" });
    const text = visibleLabels(document.body);
    for (const word of FORBIDDEN_LABELS) expect(text, `"${word}" on tab ${tab.textContent}`).not.toContain(word);
  }
  // Each tab name is unique among every tab, button and heading in the panel (no collisions with a second label).
  const names = screen.getAllByRole("tab").map((tab) => tab.textContent);
  expect(new Set(names).size).toBe(names.length);
  const panel = screen.getByRole("complementary", { name: "Thêm vào slide" });
  for (const name of names) expect(Array.from(panel.querySelectorAll("button:not([role=tab]), h2, h3")).filter((el) => el.textContent?.trim() === name)).toHaveLength(0);
});

it("shows no upsell, share, comment or AI-image wording on any tab (kid-classroom list)", () => {
  mount();
  for (const tab of screen.getAllByRole("tab")) {
    fireEvent.click(tab);
    expect(scanLabels(document.body).match(KID_FORBIDDEN)?.[0], `tab ${tab.textContent}`).toBeUndefined();
  }
});

it("announces an add through one polite live region, and stays silent when the add is refused", () => {
  const { onAddItem } = mount();
  const region = screen.getByTestId("editor-panel-announcement");
  expect(region.getAttribute("aria-live")).toBe("polite");
  expect(region.textContent).toBe("");
  fireEvent.click(screen.getByRole("button", { name: "Hình elip" }));
  expect(region.textContent).toBe("Đã thêm Hình elip");
  onAddItem.mockReturnValueOnce(false);
  fireEvent.click(screen.getByRole("button", { name: "Hình chữ nhật" }));
  expect(region.textContent).toBe("Đã thêm Hình elip");
});

it("shows an empty state for a search with no match, for uploads, and for a lesson without a guide", () => {
  mount();
  fireEvent.change(screen.getByRole("searchbox"), { target: { value: "zzzz" } });
  expect(screen.getByText("Không tìm thấy “zzzz”.")).toBeTruthy();
  expect(screen.getByText("Thử từ khóa ngắn hơn.")).toBeTruthy();
  fireEvent.change(screen.getByRole("searchbox"), { target: { value: "" } });
  fireEvent.click(screen.getByRole("tab", { name: "Tải lên" }));
  expect(screen.getByText("Chưa có ảnh hoặc video.")).toBeTruthy();
  expect(screen.getByText("Kéo tệp vào slide hoặc bấm Tải ảnh / video lên.")).toBeTruthy();
  fireEvent.click(screen.getByRole("tab", { name: "Hướng dẫn vẽ" }));
  expect(screen.getByText("Bài này chưa có hướng dẫn vẽ.")).toBeTruthy();
});

it("every tab and its buttons and fields carry a name", () => {
  mount();
  for (const tab of screen.getAllByRole("tab")) {
    fireEvent.click(tab);
    for (const control of Array.from(document.querySelectorAll<HTMLElement>("button, input, select"))) {
      const name = control.getAttribute("aria-label") || control.textContent?.trim() || control.closest("label")?.textContent?.trim();
      expect(name, `${tab.textContent}: ${control.outerHTML.slice(0, 80)}`).toBeTruthy();
    }
  }
});
