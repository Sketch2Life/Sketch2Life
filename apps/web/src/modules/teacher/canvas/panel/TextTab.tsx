import { newText } from "../canvasModel";
import { EmptyState } from "../EmptyState";
import { elementItem, type LibraryItem } from "./panelItems";
import { usePanelSearch } from "./usePanelSearch";
import { LibraryItemButton } from "./LibraryItemButton";

const entries = [
  elementItem("text-box", "TEXT", "Thêm ô văn bản", () => newText(), { text: "Thêm ô văn bản" }),
  elementItem("text-heading", "TEXT", "Tiêu đề", () => newText(undefined, "heading"), { text: "Thêm tiêu đề" }),
  elementItem("text-subheading", "TEXT", "Tiêu đề phụ", () => newText(undefined, "subheading"), { text: "Thêm tiêu đề phụ" }),
  elementItem("text-body", "TEXT", "Nội dung", () => newText(undefined, "body"), { text: "Thêm một đoạn chữ" }),
];

export function TextTab({ query, disabled, onAdd }: { query: string; disabled: boolean; onAdd(item: LibraryItem): void }) {
  const items = usePanelSearch(entries, query);
  return <div className="ed-panel-list">
    {items.map((item) => <LibraryItemButton key={item.id} variant="row" item={item} onAdd={onAdd} disabled={disabled} />)}
    {!items.length && <EmptyState title={`Không tìm thấy “${query}”.`} body="Thử từ khóa ngắn hơn." />}
  </div>;
}
