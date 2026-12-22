import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { BarRoom, Pop, useBarRoom } from "../bars/barParts";
import { FitRow, splitItems, type BarItem } from "../bars/FitRow";
import { FontPicker } from "../bars/FontPicker";
import { ContextBar } from "../ContextBar";

const restore: (() => void)[] = [];
function stub(target: object, key: string, descriptor: PropertyDescriptor) {
  const before = Object.getOwnPropertyDescriptor(target, key);
  Object.defineProperty(target, key, { configurable: true, ...descriptor });
  restore.push(() => { if (before) Object.defineProperty(target, key, before); else delete (target as Record<string, unknown>)[key]; });
}
afterEach(() => { cleanup(); restore.splice(0).reverse().forEach((undo) => undo()); vi.restoreAllMocks(); });

const box = (left: number, top: number, width: number, height: number) =>
  ({ left, top, width, height, x: left, y: top, right: left + width, bottom: top + height, toJSON: () => ({}) }) as DOMRect;

/** A bar `room` px wide whose controls are really 60px each, whatever the items claim. */
function narrowBar(room: number) {
  stub(Element.prototype, "getBoundingClientRect", {
    writable: true,
    value(this: Element) {
      if (this.getAttribute("data-testid") === "bar") return box(0, 0, room, 44);
      const siblings = Array.from(this.parentElement?.children ?? []).filter((node) => !(node as HTMLElement).hidden);
      const at = siblings.indexOf(this);
      return this.parentElement?.getAttribute("data-testid") === "bar" && at >= 0 ? box(at * 60, 0, 60, 36) : box(0, 0, 0, 0);
    },
  });
}
const item = (id: string, keep = false): BarItem => ({ id, w: 30, keep, node: <button type="button">{id}</button> });
const row = (items: BarItem[]) => render(<div data-testid="bar"><FitRow items={items} /></div>);
const shownNames = () => Array.from(screen.getByTestId("bar").children)
  .filter((node) => !(node as HTMLElement).hidden).map((node) => node.textContent);

describe("splitItems", () => {
  it("moves extra controls out from the end, in their order, and never the kept ones", () => {
    const { shown, more } = splitItems([item("a", true), item("b"), item("c"), item("d", true)], 1000, 2);
    expect(shown.map((entry) => entry.id)).toEqual(["a", "d"]);
    expect(more.map((entry) => entry.id)).toEqual(["b", "c"]);
  });
});

describe("a bar whose real width is smaller than the declared one", () => {
  it("moves controls into ⋯ until the row really fits, ⋯ included", () => {
    narrowBar(190);
    row([item("a", true), item("b"), item("c"), item("d"), item("e")]);
    expect(shownNames()).toEqual(["a", "b", "⋯"]);
    fireEvent.click(screen.getByRole("button", { name: "Thêm công cụ" }));
    for (const name of ["c", "d", "e"]) expect(screen.getByRole("button", { name })).toBeTruthy();
    expect(screen.getByTestId("bar").dataset.wrap).toBeUndefined();
  });

  it("lets the row shrink and then wrap when even the kept controls do not fit", () => {
    narrowBar(100);
    row([item("a", true), item("b", true), item("c")]);
    expect(screen.getByTestId("bar").dataset.tight).toBe("true");
    expect(screen.getByTestId("bar").dataset.wrap).toBe("true");
  });
});

describe("the room of the bar is measured", () => {
  const Room = () => <output>{String(useBarRoom())}</output>;
  it("takes the width of the context row less the actions beside it", () => {
    stub(HTMLElement.prototype, "clientWidth", { get(this: HTMLElement) { return this.dataset.testid === "editor-ctxbar" ? 445 : 0; } });
    stub(HTMLElement.prototype, "offsetWidth", { get(this: HTMLElement) { return this.dataset.testid === "editor-ctx-actions" ? 80 : 0; } });
    render(<BarRoom.Provider value={999}><ContextBar kind="text" width={1100} actions={<button type="button">Vị trí</button>}><Room /></ContextBar></BarRoom.Provider>);
    expect(screen.getByRole("status").textContent).toBe("365");
  });
  it("keeps the estimate where nothing can be measured", () => {
    render(<BarRoom.Provider value={999}><ContextBar kind="text" width={1100}><Room /></ContextBar></BarRoom.Provider>);
    expect(screen.getByRole("status").textContent).toBe("999");
  });
});

describe("menus of the bar", () => {
  const topLayerBrowser = () => {
    const showPopover = vi.fn();
    stub(HTMLElement.prototype, "showPopover", { writable: true, value: showPopover });
    return showPopover;
  };

  it("opens its panel in the top layer, under its button", () => {
    const showPopover = topLayerBrowser();
    stub(Element.prototype, "getBoundingClientRect", {
      writable: true,
      value(this: Element) { return this.tagName === "BUTTON" ? box(100, 20, 40, 36) : box(0, 0, 200, 120); },
    });
    render(<Pop label="Viền" trigger="V"><span>nội dung</span></Pop>);
    fireEvent.click(screen.getByRole("button", { name: "Viền" }));
    const panel = screen.getByText("nội dung").parentElement!;
    expect(panel.getAttribute("popover")).toBe("manual");
    expect(showPopover).toHaveBeenCalled();
    expect([panel.style.left, panel.style.top]).toEqual(["100px", "62px"]);
  });

  it("puts the font list in the top layer too", () => {
    const showPopover = topLayerBrowser();
    render(<FontPicker value={null} used={[]} onPick={() => {}} />);
    fireEvent.click(screen.getByRole("button", { name: "Chọn phông chữ" }));
    expect(screen.getByRole("combobox", { hidden: true }).parentElement!.getAttribute("popover")).toBe("manual");
    expect(showPopover).toHaveBeenCalled();
  });

  it("opens one section of ⋯ at a time", () => {
    const section = (id: string): BarItem => ({ id, w: 100, node: <Pop label={id} trigger={id}><span>{`bên trong ${id}`}</span></Pop> });
    render(<BarRoom.Provider value={50}><FitRow items={[section("Giãn cách"), section("Hiệu ứng")]} /></BarRoom.Provider>);
    fireEvent.click(screen.getByRole("button", { name: "Thêm công cụ" }));
    fireEvent.click(screen.getByRole("button", { name: "Giãn cách" }));
    fireEvent.click(screen.getByRole("button", { name: "Hiệu ứng" }));
    expect(screen.getByText("bên trong Hiệu ứng")).toBeTruthy();
    expect(screen.queryByText("bên trong Giãn cách")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Hiệu ứng" }));
    expect(screen.queryByText("bên trong Hiệu ứng")).toBeNull();
  });
});
