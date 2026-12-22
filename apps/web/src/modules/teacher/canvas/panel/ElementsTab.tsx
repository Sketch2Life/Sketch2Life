import { useState } from "react";
import type { GuideSlideSubject } from "../../../../shared/api/teacherPresentationApi";
import { PictureGrid } from "./GuideTab";
import { ActivityShelf, type Activities } from "./ActivityShelf";
import { newShape } from "../canvasModel";
import { EmptyState } from "../EmptyState";
import { elementItem, type LibraryItem } from "./panelItems";
import { LibraryItemButton } from "./LibraryItemButton";
import { matchesPanelSearch, usePanelSearch } from "./usePanelSearch";

const shapes = [
  { kind: "RECT", label: "Hình chữ nhật" },
  { kind: "ELLIPSE", label: "Hình elip", words: ["hình tròn"] },
  { kind: "TRIANGLE", label: "Tam giác" },
  { kind: "STAR", label: "Ngôi sao" },
  { kind: "LINE", label: "Đường thẳng" },
  { kind: "ARROW", label: "Mũi tên" },
] as const;
const items = shapes.map(({ kind, label, ...details }) =>
  elementItem(`shape-${kind}`, "SHAPE", label, () => newShape(kind), { shape: kind }, "words" in details ? details.words : []));

export function ElementsTab({ query, disabled, onAdd, subjects = [], activities }: {
  subjects?: GuideSlideSubject[]; activities?: Activities; query: string; disabled: boolean; onAdd(item: LibraryItem): void;
}) {
  const visible = usePanelSearch(items, query);
  const [activity, setActivity] = useState(false);
  const offered = Boolean(activities?.subjects.length);
  const found = visible.length > 0 || subjects.some((entry) => matchesPanelSearch(entry.name_vi, query))
    || (offered && ["Hoạt động Câu hỏi", "Hoạt động Từ mới", "Hoạt động Video ngắn"].some((label) => matchesPanelSearch(label, query)));
  return <>
    {!activity && <PictureGrid subjects={subjects} query={query} disabled={disabled} onAdd={onAdd} />}
    {offered && <ActivityShelf activities={activities!} query={query} disabled={disabled} onAdd={onAdd} onAlone={setActivity} />}
    {!activity && visible.length > 0 && <section aria-label="Hình khối">
      <h3>Hình khối</h3>
      <div className="ed-panel-grid">{visible.map((item) =>
        <LibraryItemButton key={item.id} item={item} disabled={disabled} onAdd={onAdd} />)}</div>
    </section>}
    {!activity && !found && <EmptyState title={`Không tìm thấy “${query}”.`} body="Thử từ khóa ngắn hơn." />}
  </>;
}
