type Group = "Chọn" | "Thêm" | "Sắp xếp" | "Hiển thị" | "Chung";
type KeySpec = { key: string; ctrl?: boolean; alt?: boolean; shift?: boolean };
type KeyEvent = { key: string; code?: string; ctrlKey?: boolean; metaKey?: boolean; altKey?: boolean; shiftKey?: boolean };
const key = (value: string): KeySpec => ({ key: value });
const ctrl = (value: string, extras: Omit<KeySpec, "key" | "ctrl"> = {}): KeySpec => ({ key: value, ctrl: true, ...extras });
const shift = (value: string): KeySpec => ({ key: value, shift: true });
type Entry = readonly [string, string, string, Group, ...KeySpec[]];

const bindings = [
  ["text", "T", "Thêm chữ", "Thêm", key("t")],
  ["rectangle", "R", "Hình chữ nhật", "Thêm", key("r")],
  ["ellipse", "O", "Hình tròn", "Thêm", key("o")],
  ["line", "L", "Đường thẳng", "Thêm", key("l")],
  ["uploads", "I", "Mở bảng tải ảnh", "Thêm", key("i")],
  ["hand", "H", "Công cụ bàn tay", "Hiển thị", key("h")],
  ["selectTool", "V", "Công cụ chọn", "Chọn", key("v")],
  ["panHeld", "Space + kéo", "Kéo trang", "Hiển thị", key(" "), shift(" ")],
  ["copy", "Ctrl+C", "Sao chép", "Chung", ctrl("c")],
  ["cut", "Ctrl+X", "Cắt", "Chung", ctrl("x")],
  ["paste", "Ctrl+V", "Dán", "Chung", ctrl("v")],
  ["duplicate", "Ctrl+D · Alt+kéo", "Nhân đôi", "Chung", ctrl("d")],
  ["selectAll", "Ctrl+A", "Chọn tất cả", "Chọn", ctrl("a")],
  ["undo", "Ctrl+Z", "Hoàn tác", "Chung", ctrl("z")],
  ["redo", "Ctrl+Y · Ctrl+Shift+Z", "Làm lại", "Chung", ctrl("y"), ctrl("z", { shift: true })],
  ["copyStyle", "Ctrl+Alt+C", "Sao chép kiểu", "Chung", ctrl("c", { alt: true })],
  ["pasteStyle", "Ctrl+Alt+V", "Dán kiểu", "Chung", ctrl("v", { alt: true })],
  ["bold", "Ctrl+B", "Chữ đậm", "Chung", ctrl("b")],
  ["italic", "Ctrl+I", "Chữ nghiêng", "Chung", ctrl("i")],
  ["underline", "Ctrl+U", "Gạch dưới", "Chung", ctrl("u")],
  ["strike", "Ctrl+Shift+X", "Gạch ngang", "Chung", ctrl("x", { shift: true })],
  ["forward", "Ctrl+]", "Lên một lớp", "Sắp xếp", ctrl("]")],
  ["backward", "Ctrl+[", "Xuống một lớp", "Sắp xếp", ctrl("[")],
  ["front", "Ctrl+Shift+]", "Lên trên cùng", "Sắp xếp", ctrl("]", { shift: true }), ctrl("]", { alt: true })],
  ["back", "Ctrl+Shift+[", "Xuống dưới cùng", "Sắp xếp", ctrl("[", { shift: true }), ctrl("[", { alt: true })],
  ["lock", "Ctrl+L", "Khóa hoặc mở khóa", "Sắp xếp", ctrl("l")],
  ["nudge", "Mũi tên", "Dịch 1 px", "Sắp xếp", ...["arrowleft", "arrowright", "arrowup", "arrowdown"].map(key)],
  ["nudgeFar", "Shift+mũi tên", "Dịch 10 px", "Sắp xếp", ...["arrowleft", "arrowright", "arrowup", "arrowdown"].map(shift)],
  ["delete", "Delete · Backspace", "Xóa", "Chung", key("delete"), key("backspace")],
  ["edit", "Enter", "Sửa chữ", "Chung", key("enter")],
  ["escape", "Esc", "Đóng menu, bỏ chọn hoặc thoát", "Chung", key("escape")],
  ["save", "Ctrl+S", "Lưu bản nháp khi soạn toàn màn hình", "Chung", ctrl("s")],
  ["fit", "Ctrl+0 · Shift+1", "Vừa khung", "Hiển thị", ctrl("0"), shift("1")],
  ["actualSize", "Ctrl+1", "Thu phóng 100%", "Hiển thị", ctrl("1")],
  ["zoomIn", "Ctrl+=", "Phóng to", "Hiển thị", ctrl("="), ctrl("+"), ctrl("+", { shift: true })],
  ["zoomOut", "Ctrl+−", "Thu nhỏ", "Hiển thị", ctrl("-")],
  ["help", "?", "Mở danh sách phím tắt", "Chung", key("?"), shift("?")],
  ["search", "/", "Tìm trong bảng thêm", "Thêm", key("/")],
  ["contextMenu", "Shift+F10", "Mở menu thao tác", "Chung", shift("f10"), key("contextmenu")],
] as const satisfies readonly Entry[];

export const SHORTCUTS: ReadonlyArray<{ id: string; keys: string; label: string; group: Group; run?: never }>
  = bindings.map(([id, keys, label, group]) => ({ id, keys, label, group }));

/** The key specs behind an id: the single source for handlers, tooltips and tests. */
export function shortcutBindings(id: string): ReadonlyArray<Readonly<KeySpec>> {
  const entry = bindings.find(([entryId]) => entryId === id);
  return entry ? (entry.slice(4) as unknown as KeySpec[]) : [];
}

export function shortcutKeys(id: string): string | undefined {
  return SHORTCUTS.find((entry) => entry.id === id)?.keys;
}

export function shortcutLabel(id: string): string {
  const shortcut = SHORTCUTS.find((entry) => entry.id === id);
  return shortcut ? `${shortcut.label} (${shortcut.keys})` : "";
}

export function shortcutId(event: KeyEvent): typeof bindings[number][0] | undefined {
  const value = event.code === "BracketRight" || event.key === "}" ? "]"
    : event.code === "BracketLeft" || event.key === "{" ? "["
    : event.code === "Digit1" ? "1" : event.code === "Digit0" ? "0" : event.key.toLowerCase();
  return bindings.find((entry) => entry.slice(4).some((binding) => {
    const spec = binding as KeySpec;
    return spec.key === value && Boolean(spec.ctrl) === Boolean(event.ctrlKey || event.metaKey) &&
      Boolean(spec.shift) === Boolean(event.shiftKey) && Boolean(spec.alt) === Boolean(event.altKey);
  }))?.[0];
}
