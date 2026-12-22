import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const registry = vi.hoisted(() => ({ props: {} as Record<string, Record<string, unknown>> }));
vi.mock("react-konva", () => {
  const node = (kind: string) => {
    const Node = ({ children, ...props }: Record<string, unknown> & { children?: ReactNode }) => {
      if (typeof props.id === "string") registry.props[props.id] = props;
      return <div data-konva={kind}>{children}</div>;
    };
    return Node;
  };
  return Object.fromEntries(["Stage", "Layer", "Group", "Rect", "Ellipse", "Line", "Arrow", "Star", "RegularPolygon", "Text", "Image", "Transformer"].map((k) => [k, node(k)]));
});
vi.mock("../useCanvasImage", () => ({ useCanvasImage: () => null }));

import { CanvasSlideEditor, type CanvasSlide } from "../CanvasSlideEditor";
import { clearEditorMemory } from "../canvasEditorMemory";
import { forgetViews } from "../canvasZoom";
import { newImage, newShape, newText, newWidget } from "../canvasModel";
import { SHORTCUTS } from "../shortcutMap";
import { CANVAS_FULL_NOTICE, type CanvasBlock, type CanvasElement } from "../canvasTypes";
import { KID_FORBIDDEN, visibleLabels } from "./labelScan";

beforeEach(() => { registry.props = {}; clearEditorMemory(); forgetViews(); sessionStorage.clear(); });
afterEach(() => { cleanup(); vi.useRealTimers(); vi.restoreAllMocks(); });

const at = (element: CanvasElement, id: string, x = 100): CanvasElement => ({ ...element, id, x, y: 100, w: 100, h: 100 });
const slideOf = (elements: CanvasElement[]): CanvasSlide => ({ slide_id: "s-1", title: "Trang", layout: "FREE", blocks: [{ type: "CANVAS", background: "#FFFFFF", elements } as CanvasBlock] });
const mount = (elements: CanvasElement[], extra: Partial<Parameters<typeof CanvasSlideEditor>[0]> = {}) =>
  render(<CanvasSlideEditor slide={slideOf(elements)} occurrenceId="o" layout="fill" showTitle onChange={vi.fn()} {...extra} />);
const select = (id: string, shiftKey = false) => act(() => (registry.props[`hit:${id}`].onClick as (e: unknown) => void)({ evt: { shiftKey } }));
const ctx = () => screen.getByTestId("editor-ctxbar");

describe("first-open hint on an empty slide", () => {
  it("shows the hint, dismisses once per session and stays dismissed after remount", () => {
    const first = mount([]);
    const hint = screen.getByTestId("editor-empty-hint");
    expect(hint.textContent).toContain("Kéo hình từ bên trái vào đây, hoặc dán ảnh bằng Ctrl+V.");
    fireEvent.click(within(hint).getByRole("button", { name: "Đã hiểu" }));
    expect(screen.queryByTestId("editor-empty-hint")).toBeNull();
    first.unmount();
    mount([]);
    expect(screen.queryByTestId("editor-empty-hint")).toBeNull();
  });

  it("is absent on a slide that has an element and while the editor is read-only", () => {
    mount([at(newShape("RECT"), "a")]);
    expect(screen.queryByTestId("editor-empty-hint")).toBeNull();
    cleanup();
    mount([], { disabled: true });
    expect(screen.queryByTestId("editor-empty-hint")).toBeNull();
  });
});

describe("shortcuts popover", () => {
  it("lists every entry of the shortcut map with its keys and label", () => {
    mount([]);
    fireEvent.click(screen.getByTestId("editor-shortcuts-toggle"));
    const dialog = screen.getByRole("dialog", { name: "Phím tắt" });
    const rows = within(dialog).getAllByRole("row");
    expect(rows).toHaveLength(SHORTCUTS.length);
    for (const { keys, label } of SHORTCUTS) {
      expect(rows.some((row) => row.textContent === `${keys}${label}`), `${keys} ${label}`).toBe(true);
    }
  });
});

describe("tooltips on the chrome buttons", () => {
  it("the mini bar shows name and shortcut after 500ms and hides on blur; no native title is left", () => {
    vi.useFakeTimers();
    mount([at(newShape("RECT"), "a")]);
    select("a");
    const mini = screen.getByTestId("editor-minibar");
    const duplicate = within(mini).getByRole("button", { name: "Nhân đôi" });
    expect(duplicate.hasAttribute("title")).toBe(false);
    fireEvent.mouseEnter(duplicate);
    act(() => { vi.advanceTimersByTime(499); });
    expect(screen.queryByRole("tooltip")).toBeNull();
    act(() => { vi.advanceTimersByTime(1); });
    expect(screen.getByRole("tooltip").textContent).toBe("Nhân đôi (Ctrl+D · Alt+kéo)");
    fireEvent.mouseLeave(duplicate);
    expect(screen.queryByRole("tooltip")).toBeNull();
    const lock = within(mini).getByRole("button", { name: "Khóa" });
    fireEvent.mouseEnter(lock);
    act(() => { vi.advanceTimersByTime(500); });
    expect(screen.getByRole("tooltip").textContent).toContain("(Ctrl+L)");
  });

  it("no button, select or number field in the bars, mini bar or zoom row relies on a native title", () => {
    mount([at(newText(), "t"), at(newShape("RECT"), "s", 300)]);
    for (const id of ["t", "s"]) {
      select(id);
      const stray = [ctx(), screen.getByTestId("editor-minibar"), screen.getByTestId("editor-zoom")]
        .flatMap((root) => Array.from(root.querySelectorAll("[title]")));
      expect(stray.map((el) => el.outerHTML), `selected ${id}`).toEqual([]);
    }
  });

  it("the layer buttons carry their keyboard shortcuts from the map", () => {
    vi.useFakeTimers();
    mount([at(newShape("RECT"), "a"), at(newShape("ELLIPSE"), "b", 300)]);
    select("a"); select("b", true);
    const button = within(ctx()).getAllByRole("button").find((el) => el.getAttribute("aria-label") === "Lên trên cùng");
    expect(button).toBeTruthy();
    fireEvent.focus(button!);
    expect(screen.getByRole("tooltip").textContent).toBe("Lên trên cùng (Ctrl+Shift+])");
  });
});

describe("kid-classroom wording and accessible names", () => {
  it("shows no upsell, share, comment or AI-image wording for any selection, the zoom row or the shortcuts popover", () => {
    mount([at(newText(), "t"), at(newShape("RECT"), "s", 300), at(newImage({ asset_ref: "x" }, "Mèo", 1), "i", 500), at(newWidget({ type: "WIDGET", kind: "PHOTO", photo_id: "p", alt_text: "Mèo" } as never), "w", 700)]);
    const seen = new Set<string>();
    const scan = (state: string) => {
      const text = visibleLabels(document.body);
      expect(text.match(KID_FORBIDDEN)?.[0], state).toBeUndefined();
      seen.add(state);
    };
    scan("nothing selected");
    for (const id of ["t", "s", "i", "w"]) { select(id); scan(`element ${id}`); }
    select("t"); select("s", true); scan("two selected");
    fireEvent.click(screen.getByTestId("editor-shortcuts-toggle"));
    scan("shortcuts open");
    expect(seen.size).toBe(7);
  });

  it("every button, select and input in the bars, mini bar and zoom row has an accessible name", () => {
    mount([at(newText(), "t"), at(newShape("RECT"), "s", 300), at(newImage({ asset_ref: "x" }, "Mèo", 1), "i", 500)]);
    for (const id of ["t", "s", "i"]) {
      select(id);
      for (const root of [ctx(), screen.getByTestId("editor-minibar"), screen.getByTestId("editor-zoom")]) {
        for (const control of Array.from(root.querySelectorAll<HTMLElement>("button, select, input"))) {
          const name = control.getAttribute("aria-label") || control.textContent?.trim() || control.closest("label")?.textContent?.trim();
          expect(name, `${id}: ${control.outerHTML.slice(0, 80)}`).toBeTruthy();
        }
      }
    }
  });

  it("no interactive control takes a positive tab index", () => {
    mount([at(newText(), "t")]);
    select("t");
    for (const control of Array.from(document.querySelectorAll("button, input, select, textarea, a[href], [tabindex]"))) {
      expect(Number(control.getAttribute("tabindex") ?? 0), "no positive tabindex").toBeLessThanOrEqual(0);
    }
  });
});

describe("live region", () => {
  it("the notice is a status region: empty on a roomy slide, and it says why a 60-element slide refuses another shape", () => {
    mount([at(newShape("RECT"), "a")]);
    const roomy = screen.getByRole("status", { name: "Thông báo trang tự do" });
    expect(roomy.textContent).toBe("");
    fireEvent.keyDown(screen.getByTestId("editor-stage"), { key: "r" });
    expect(roomy.textContent).toBe("");
    cleanup();
    const full = Array.from({ length: 60 }, (_, i) => ({ ...at(newShape("RECT"), `e${i}`), x: 10 + (i % 10) * 20, y: 10 }));
    mount(full);
    const notice = screen.getByRole("status", { name: "Thông báo trang tự do" });
    fireEvent.keyDown(screen.getByTestId("editor-stage"), { key: "r" });
    expect(notice.textContent).toBe(CANVAS_FULL_NOTICE);
  });
});
