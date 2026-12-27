import { useState } from "react";
import { LessonLibrary, type LessonLibraryProps } from "../LessonLibrary";
import { StudioLayouts } from "../StudioLayouts";
import { READY_LESSONS } from "../readyLessons";
import { CANVAS_TEMPLATES } from "../canvasTemplates";
import { EmptyState } from "../EmptyState";
import { GuideSetShelf, type GuideSets } from "./GuideSetShelf";
import { matchesPanelSearch } from "./usePanelSearch";
import type { SlideCard } from "./panelItems";

type Shelf = "guides" | "lessons" | "layouts";

export function LessonsTab({ query, afterSlide, disabled, onAdd, sets }: {
  query: string; afterSlide?: LessonLibraryProps["afterSlide"]; disabled?: boolean; sets?: GuideSets;
  onAdd(card: SlideCard): string | void;
}) {
  /** The one shelf that has the whole panel (all its cards, or one of them opened). */
  const [alone, setAlone] = useState<Shelf | null>(null);
  const claim = (shelf: Shelf) => (on: boolean) => setAlone(on ? shelf : null);
  const hidden = (shelf: Shelf) => alone !== null && alone !== shelf;
  const found = [...(sets?.subjects.map((subject) => subject.name_vi) ?? []), ...READY_LESSONS.map((lesson) => lesson.title), ...CANVAS_TEMPLATES.map((template) => template.name)]
    .some((name) => matchesPanelSearch(name, query));
  return <>
    {sets && <GuideSetShelf sets={sets} query={query} hidden={hidden("guides")} onAlone={claim("guides")} />}
    <LessonLibrary externalQuery={query} afterSlide={afterSlide} disabled={disabled} hidden={hidden("lessons")} onAlone={claim("lessons")}
      onPick={(pick) => onAdd({ kind: "LESSON", pick }) ?? null} />
    <StudioLayouts disabled={Boolean(disabled)} query={query} hidden={hidden("layouts")} onAlone={claim("layouts")}
      onInsert={(choice) => onAdd({ kind: "TEMPLATE", choice })} />
    {!found && <EmptyState title={`Không tìm thấy “${query}”.`} body="Thử từ khóa ngắn hơn." />}
  </>;
}
