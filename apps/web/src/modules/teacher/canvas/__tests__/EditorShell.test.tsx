import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { StrictMode, useState, type ComponentProps } from "react";
import { EditorShell } from "../EditorShell";

type Props = ComponentProps<typeof EditorShell>;

function setup(overrides: Partial<Props> = {}) {
  const props: Props = {
    title: "Buổi vẽ con mèo",
    slideLabel: "Slide 2 / 5",
    onClose: vi.fn(),
    saving: false,
    dirty: false,
    onSave: vi.fn(async () => true),
    onPresent: vi.fn(),
    onUndo: vi.fn(),
    onRedo: vi.fn(),
    canUndo: true,
    canRedo: false,
    filmstrip: <div data-testid="strip">strip</div>,
    children: <div data-testid="work"><input aria-label="Tên slide" /></div>,
    ...overrides,
  };
  const view = render(<EditorShell {...props} />);
  return { props, ...view };
}

const shell = () => screen.getByRole("dialog", { name: "Trình soạn slide toàn màn hình" });

beforeEach(() => {
  document.body.style.overflow = "auto";
  document.documentElement.style.overflow = "";
  window.history.replaceState({ idx: 3 }, "");
});
afterEach(() => { cleanup(); });

describe("EditorShell", () => {
  it("shell covers the viewport, locks body scroll and restores it on close", () => {
    const { unmount } = setup();
    const root = shell();
    expect(root.parentElement).toBe(document.body);
    expect(root).toBe(screen.getByTestId("editor-shell"));
    expect(document.body.style.overflow).toBe("hidden");
    expect(document.documentElement.style.overflow).toBe("hidden");
    // Top bar, workspace and the filmstrip at the bottom, in that order.
    const parts = Array.from(root.querySelectorAll('[data-testid="editor-topbar"], [data-testid="editor-body"], [data-testid="editor-filmstrip-slot"]'));
    expect(parts.map((el) => el.getAttribute("data-testid"))).toEqual(["editor-topbar", "editor-body", "editor-filmstrip-slot"]);
    expect(within(root.querySelector('[data-testid="editor-filmstrip-slot"]') as HTMLElement).getByTestId("strip")).toBeTruthy();
    expect(within(root).getByText("Buổi vẽ con mèo")).toBeTruthy();
    expect(within(root).getByText("Slide 2 / 5")).toBeTruthy();
    unmount();
    expect(document.body.style.overflow).toBe("auto");
    expect(document.documentElement.style.overflow).toBe("");
  });

  it("every icon button has a name; undo, redo, save and present call the page callbacks", () => {
    const { props } = setup({ dirty: true });
    const root = shell();
    for (const button of within(root).getAllByRole("button")) expect(button.getAttribute("aria-label") || button.textContent?.trim()).toBeTruthy();
    fireEvent.click(within(root).getByRole("button", { name: /Hoàn tác/ }));
    expect(props.onUndo).toHaveBeenCalledTimes(1);
    expect((within(root).getByRole("button", { name: /Làm lại/ }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(within(root).getByRole("button", { name: "Lưu (Ctrl+S)" }));
    expect(props.onSave).toHaveBeenCalledTimes(1);
    const present = within(root).getByRole("button", { name: "Trình chiếu" });
    fireEvent.click(present);
    expect(props.onPresent).toHaveBeenCalledWith(present);
    expect(within(root).getByText("Chưa lưu")).toBeTruthy();
  });

  it("shows the page's busy state on the save button and disables it", () => {
    setup({ dirty: true, saving: true });
    const save = within(shell()).getByRole("button", { name: "Lưu (Ctrl+S)" }) as HTMLButtonElement;
    expect(save.disabled).toBe(true);
    expect(within(shell()).getByText("Đang lưu…")).toBeTruthy();
  });

  it("close asks to confirm when dirty and closes without asking when clean", async () => {
    const clean = setup();
    fireEvent.click(within(shell()).getByRole("button", { name: "Đóng toàn màn hình" }));
    expect(clean.props.onClose).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole("alertdialog")).toBeNull();
    cleanup();

    const dirty = setup({ dirty: true });
    fireEvent.click(within(shell()).getByRole("button", { name: "Đóng toàn màn hình" }));
    expect(dirty.props.onClose).not.toHaveBeenCalled();
    const ask = screen.getByRole("alertdialog", { name: "Đóng trình soạn toàn màn hình?" });
    expect(within(ask).getByText(/Bạn có thay đổi chưa lưu/)).toBeTruthy();
    // "Ở lại" keeps the editor open.
    fireEvent.click(within(ask).getByRole("button", { name: "Ở lại" }));
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(dirty.props.onClose).not.toHaveBeenCalled();
    // "Đóng, chưa lưu" leaves; the page keeps the draft.
    fireEvent.click(within(shell()).getByRole("button", { name: "Đóng toàn màn hình" }));
    fireEvent.click(within(screen.getByRole("alertdialog")).getByRole("button", { name: "Đóng, chưa lưu" }));
    expect(dirty.props.onClose).toHaveBeenCalledTimes(1);
  });

  it("Lưu rồi đóng saves through the page and closes only when the save succeeded", async () => {
    let result = false;
    const onSave = vi.fn(async () => result);
    const { props } = setup({ dirty: true, onSave });
    fireEvent.click(within(shell()).getByRole("button", { name: "Đóng toàn màn hình" }));
    await act(async () => { fireEvent.click(within(screen.getByRole("alertdialog")).getByRole("button", { name: "Lưu rồi đóng" })); });
    expect(onSave).toHaveBeenCalledTimes(1);
    expect(props.onClose).not.toHaveBeenCalled();
    result = true;
    fireEvent.click(within(shell()).getByRole("button", { name: "Đóng toàn màn hình" }));
    await act(async () => { fireEvent.click(within(screen.getByRole("alertdialog")).getByRole("button", { name: "Lưu rồi đóng" })); });
    expect(props.onClose).toHaveBeenCalledTimes(1);
  });

  it("Escape closes (asking when dirty) but never from a field, after an inner Escape, or while the confirm is open", () => {
    const { props } = setup({ dirty: true });
    // Typing in a field: Escape is the field's.
    fireEvent.keyDown(screen.getByLabelText("Tên slide"), { key: "Escape" });
    expect(screen.queryByRole("alertdialog")).toBeNull();
    // An inner handler (deselect, a panel) consumed it.
    const work = screen.getByTestId("work");
    work.addEventListener("keydown", (event) => event.preventDefault(), { once: true });
    fireEvent.keyDown(work, { key: "Escape" });
    expect(screen.queryByRole("alertdialog")).toBeNull();
    // Nothing left to clear: ask.
    fireEvent.keyDown(shell(), { key: "Escape" });
    expect(screen.getByRole("alertdialog")).toBeTruthy();
    // Escape in the confirm means "stay".
    fireEvent.keyDown(screen.getByRole("alertdialog"), { key: "Escape" });
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(props.onClose).not.toHaveBeenCalled();
  });

  it("Escape with nothing focused closes a clean editor", () => {
    const { props } = setup();
    (document.activeElement as HTMLElement | null)?.blur();
    fireEvent.keyDown(document.body, { key: "Escape" });
    expect(props.onClose).toHaveBeenCalledTimes(1);
  });

  it("browser back asks first when dirty (and stays), closes when clean", () => {
    const push = vi.spyOn(window.history, "pushState");
    const dirty = setup({ dirty: true });
    expect(push).toHaveBeenCalledTimes(1);
    expect((push.mock.calls[0][0] as { idx: number }).idx).toBe(3);
    // Back: the browser is on the page's own entry again.
    window.history.replaceState({ idx: 3 }, "");
    act(() => { window.dispatchEvent(new PopStateEvent("popstate", { state: { idx: 3 } })); });
    expect(dirty.props.onClose).not.toHaveBeenCalled();
    expect(screen.getByRole("alertdialog")).toBeTruthy();
    expect(push).toHaveBeenCalledTimes(2);
    cleanup();

    window.history.replaceState({ idx: 3 }, "");
    const clean = setup();
    window.history.replaceState({ idx: 3 }, "");
    act(() => { window.dispatchEvent(new PopStateEvent("popstate", { state: { idx: 3 } })); });
    expect(clean.props.onClose).toHaveBeenCalledTimes(1);
  });

  it("hidden while presenting: nothing shown, Escape ignored; focus returns to Trình chiếu afterwards", () => {
    function Host() {
      const [hidden, setHidden] = useState(false);
      return <>
        <button type="button" onClick={() => setHidden((v) => !v)}>toggle</button>
        <EditorShell title="Bài" onClose={onClose} saving={false} dirty={false} onSave={() => true} onPresent={() => setHidden(true)} hidden={hidden} filmstrip={null}>work</EditorShell>
      </>;
    }
    const onClose = vi.fn();
    render(<Host />);
    fireEvent.click(screen.getByRole("button", { name: "Trình chiếu" }));
    const root = document.querySelector('[data-testid="editor-shell"]') as HTMLElement;
    expect(root.hidden).toBe(true);
    expect(document.body.style.overflow).toBe("hidden");
    fireEvent.keyDown(document.body, { key: "Escape" });
    expect(onClose).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "toggle" }));
    expect(root.hidden).toBe(false);
    expect(document.activeElement).toBe(within(root).getByRole("button", { name: "Trình chiếu" }));
  });

  it("restores focus to the element that had it before opening", () => {
    const opener = document.createElement("button");
    opener.textContent = "Chỉnh sửa toàn màn hình";
    document.body.appendChild(opener);
    opener.focus();
    const { unmount } = setup();
    expect(shell().contains(document.activeElement)).toBe(true);
    unmount();
    expect(document.activeElement).toBe(opener);
    opener.remove();
  });
  it("an unmount that did not go through close drops the editor's history entry; a StrictMode remount keeps it", async () => {
    const back = vi.spyOn(window.history, "back").mockImplementation(() => {});
    try {
      const { unmount } = render(<StrictMode><EditorShell title="Bài" onClose={vi.fn()} saving={false} dirty={false} onSave={() => true} onPresent={vi.fn()} filmstrip={null}>work</EditorShell></StrictMode>);
      await act(async () => { await Promise.resolve(); });
      // The dev remount ran the cleanup once: the entry is kept.
      expect(back).not.toHaveBeenCalled();
      expect((window.history.state as Record<string, unknown>).s2lSlideEditor).toBe(true);
      // The page closes the editor by itself (media path, lost presentation, navigation): the entry goes.
      unmount();
      await act(async () => { await Promise.resolve(); });
      expect(back).toHaveBeenCalledTimes(1);
    } finally { back.mockRestore(); }
  });

  it("an unmount after closing does not go back twice, nor when the entry is already gone", async () => {
    const back = vi.spyOn(window.history, "back").mockImplementation(() => {});
    try {
      const { unmount } = setup();
      fireEvent.click(within(shell()).getByRole("button", { name: "Đóng toàn màn hình" }));
      expect(back).toHaveBeenCalledTimes(1);
      unmount();
      await act(async () => { await Promise.resolve(); });
      expect(back).toHaveBeenCalledTimes(1);
      cleanup();
      const other = setup();
      window.history.replaceState({ idx: 3 }, "");
      other.unmount();
      await act(async () => { await Promise.resolve(); });
      expect(back).toHaveBeenCalledTimes(1);
    } finally { back.mockRestore(); }
  });

  it("Back while presenting neither closes nor asks under the presenter; the entry is put back", () => {
    const push = vi.spyOn(window.history, "pushState");
    const { props } = setup({ dirty: true, hidden: true });
    expect(push).toHaveBeenCalledTimes(1);
    window.history.replaceState({ idx: 3 }, "");
    act(() => { window.dispatchEvent(new PopStateEvent("popstate", { state: { idx: 3 } })); });
    expect(props.onClose).not.toHaveBeenCalled();
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(push).toHaveBeenCalledTimes(2);
    expect((window.history.state as Record<string, unknown>).s2lSlideEditor).toBe(true);
  });

  it("while saving, ✕ and Escape cannot close (the ✕ says Đang lưu…)", () => {
    const { props } = setup({ dirty: true, saving: true });
    const close = within(shell()).getByRole("button", { name: "Đóng toàn màn hình" }) as HTMLButtonElement;
    expect(close.disabled).toBe(true);
    expect(close.title).toBe("Đang lưu…");
    fireEvent.click(close);
    fireEvent.keyDown(shell(), { key: "Escape" });
    expect(props.onClose).not.toHaveBeenCalled();
    expect(screen.queryByRole("alertdialog")).toBeNull();
  });

  it("the page tools menu leaves full screen (asking when dirty) and then opens the picked tool", () => {
    const tools = [{ id: "content", label: "Ghi chú" }, { id: "media", label: "Hình ảnh" }];
    const onTool = vi.fn();
    const clean = setup({ tools, onTool });
    const button = within(shell()).getByRole("button", { name: "Thêm" });
    fireEvent.click(button);
    expect(button.getAttribute("aria-expanded")).toBe("true");
    expect(document.activeElement).toBe(screen.getByRole("menuitem", { name: "Ghi chú" }));
    // Escape closes the menu only.
    fireEvent.keyDown(screen.getByRole("menuitem", { name: "Ghi chú" }), { key: "Escape" });
    expect(screen.queryByRole("menu")).toBeNull();
    expect(clean.props.onClose).not.toHaveBeenCalled();
    expect(document.activeElement).toBe(button);
    // Focus leaving closes it too.
    fireEvent.click(button);
    fireEvent.blur(screen.getByRole("menuitem", { name: "Ghi chú" }), { relatedTarget: document.body });
    expect(screen.queryByRole("menu")).toBeNull();
    fireEvent.click(button);
    fireEvent.click(screen.getByRole("menuitem", { name: "Hình ảnh" }));
    expect(clean.props.onClose).toHaveBeenCalledTimes(1);
    expect(onTool).toHaveBeenCalledWith("media");
    cleanup();

    const dirty = setup({ tools, onTool: vi.fn(), dirty: true });
    fireEvent.click(within(shell()).getByRole("button", { name: "Thêm" }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Ghi chú" }));
    expect(dirty.props.onTool).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Ở lại" }));
    expect(dirty.props.onClose).not.toHaveBeenCalled();
    expect(dirty.props.onTool).not.toHaveBeenCalled();
    fireEvent.click(within(shell()).getByRole("button", { name: "Thêm" }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Ghi chú" }));
    fireEvent.click(screen.getByRole("button", { name: "Đóng, chưa lưu" }));
    expect(dirty.props.onClose).toHaveBeenCalledTimes(1);
    expect(dirty.props.onTool).toHaveBeenCalledWith("content");
  });
});
