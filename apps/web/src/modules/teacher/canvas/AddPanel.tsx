import "./editor-chrome.css";
import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react";
import { Icon } from "./canvasIcons";
import { DragGhost } from "./DragGhost";
import { Tooltip } from "./Tooltip";
import { shortcutKeys } from "./shortcutMap";
import type { ImageIntake } from "./useImageIntake";
import type { LessonLibraryProps } from "./LessonLibrary";
import { ElementsTab } from "./panel/ElementsTab";
import { GuideTab, type GuideImport } from "./panel/GuideTab";
import { LessonsTab } from "./panel/LessonsTab";
import type { GuideSets } from "./panel/GuideSetShelf";
import type { Activities } from "./panel/ActivityShelf";
import { TextTab } from "./panel/TextTab";
import { UploadsTab } from "./panel/UploadsTab";
import { PANEL_TAB_KEY, PANEL_TABS, PANEL_TITLE, type LibraryItem, type PanelTabId, type SlideCard } from "./panel/panelItems";

interface AddPanelProps {
  tab: PanelTabId;
  onTab(id: PanelTabId): void;
  open: boolean;
  onToggle(): void;
  occurrenceId: string;
  referencePhotoId?: string;
  canAdd: boolean;
  onAddItem(item: LibraryItem): boolean | void;
  onAddSlideCard(card: SlideCard): string | void;
  disabled?: boolean;
  children?: never;
  guide?: GuideImport;
  /** "Bài vẽ theo chủ thể" of the Mẫu tab. */
  sets?: GuideSets;
  activities?: Activities;
  intake?: ImageIntake;
  afterSlide?: LessonLibraryProps["afterSlide"];
  /** The current slide is a text-block slide: shapes, text and uploads do not apply to it. */
  blockMode?: boolean;
  onFreeUp?: () => void;
}

export function AddPanel({ tab, onTab, open, onToggle, occurrenceId, canAdd, onAddItem, onAddSlideCard, disabled = false, guide, sets, activities, intake, afterSlide, blockMode = false, onFreeUp }: AddPanelProps) {
  const id = useId();
  const tabs = useRef<HTMLElement>(null);
  const [query, setQuery] = useState("");
  const [announcement, setAnnouncement] = useState("");
  // A search belongs to the tab it was typed in: elsewhere it would only hide things.
  useEffect(() => { setQuery(""); }, [tab]);
  const select = (next: PanelTabId) => {
    onTab(next);
    try { sessionStorage.setItem(PANEL_TAB_KEY, next); } catch { /* Private storage may be disabled. */ }
  };
  const move = (event: KeyboardEvent) => {
    const index = PANEL_TABS.findIndex((entry) => entry.id === tab);
    const count = PANEL_TABS.length;
    const next = event.key === "Home" ? 0 : event.key === "End" ? count - 1 :
      ["ArrowLeft", "ArrowUp"].includes(event.key) ? (index + count - 1) % count :
      ["ArrowRight", "ArrowDown"].includes(event.key) ? (index + 1) % count : -1;
    if (next < 0) return;
    event.preventDefault();
    select(PANEL_TABS[next].id);
    tabs.current?.querySelectorAll("button")[next]?.focus();
  };
  const add = (item: LibraryItem) => {
    if (disabled || !canAdd) return;
    if (onAddItem(item) !== false) setAnnouncement(`Đã thêm ${item.label}`);
  };
  const blocked = disabled || !canAdd;
  const active = PANEL_TABS.find((entry) => entry.id === tab)!;

  return (
    <aside className="ed-root ed-add-panel" data-testid="editor-leftpanel" aria-label={PANEL_TITLE} data-open={open}>
      <nav ref={tabs} className="ed-add-rail" role="tablist" aria-label={PANEL_TITLE} aria-orientation="vertical" onKeyDown={move}>
        {PANEL_TABS.map((entry) => { const { id: tabId, label, icon } = entry; return (
          <Tooltip key={tabId} side="right" label={label} shortcut={tabId === "uploads" ? shortcutKeys("uploads") : undefined}>
          <button type="button" role="tab" id={`${id}-${tabId}`} aria-selected={tab === tabId}
            aria-controls={open && tab === tabId ? `${id}-content` : undefined} tabIndex={tab === tabId ? 0 : -1}
            data-testid={`editor-leftpanel-tab-${tabId}`} aria-label={label} disabled={disabled}
            onClick={() => { select(tabId); if (!open) onToggle(); }}>
            <Icon name={icon} size={24} /><span>{label}</span>
          </button>
          </Tooltip>
        ); })}
      </nav>
      {open && <section className="ed-add-content">
        <header className="ed-add-heading">
          <h2>{PANEL_TITLE}</h2>
          <button type="button" aria-label="Thu gọn bảng thêm" disabled={disabled} onClick={() => {
            onToggle();
            tabs.current?.querySelector<HTMLElement>('[aria-selected="true"]')?.focus();
          }}><Icon name="close" /></button>
        </header>
        <input type="search" data-testid="editor-panel-search" value={query} disabled={disabled} aria-label="Tìm trong bảng thêm" placeholder="Tìm hình, ảnh hoặc bài mẫu"
          onChange={(event) => setQuery(event.target.value)} />
        <div className="ed-add-scroll" role="tabpanel" id={`${id}-content`} aria-labelledby={`${id}-${active.id}`} inert={disabled || undefined}>
          {blockMode && (tab === "elements" || tab === "text" || tab === "uploads") && <div className="ed-add-note">
            <p>Muốn thêm hình, chữ vào slide này?</p>
            {onFreeUp && <button type="button" className="ed-add-free" disabled={disabled} onClick={onFreeUp}>Cho phép kéo thả slide này</button>}
          </div>}
          {!blockMode && tab === "elements" && <ElementsTab subjects={guide?.subjects ?? []} activities={activities} query={query} disabled={blocked} onAdd={add} />}
          {!blockMode && tab === "uploads" && <fieldset disabled={blocked}><UploadsTab occurrenceId={occurrenceId} query={query} onAdd={add} intake={intake} /></fieldset>}
          {!blockMode && tab === "text" && <TextTab query={query} disabled={blocked} onAdd={add} />}
          {tab === "lessons" && <LessonsTab query={query} disabled={disabled} afterSlide={afterSlide} onAdd={onAddSlideCard} sets={sets} />}
          {tab === "guide" && <GuideTab guide={guide} query={query} />}
        </div>
      </section>}
      <span className="ed-panel-announcement" data-testid="editor-panel-announcement" aria-live="polite">{announcement}</span>
      <DragGhost />
    </aside>
  );
}
