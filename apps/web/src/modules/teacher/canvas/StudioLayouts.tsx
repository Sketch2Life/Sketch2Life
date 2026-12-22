import { slideCardDragProps } from "./libraryDrag";
import { matchesPanelSearch } from "./panel/usePanelSearch";
import { useMemo } from "react";
import { CANVAS_TEMPLATES } from "./canvasTemplates";
import { LessonSnapshot } from "./LessonLibrary";
import { HoverPreview } from "./HoverPreview";
import { HorizontalShelf } from "./panel/HorizontalShelf";
import type { TemplateChoice } from "./templateChoice";

interface StudioLayoutsProps {
  disabled: boolean;
  query?: string;
  hidden?: boolean;
  onAlone?(alone: boolean): void;
  onInsert: (choice: TemplateChoice) => void;
}

/** Empty slide layouts: one click inserts one after the current slide. */
export function StudioLayouts({ disabled, onInsert, query = "", hidden, onAlone }: StudioLayoutsProps) {
  const previews = useMemo(() => CANVAS_TEMPLATES.map((template) => ({ template, canvas: template.build() })), []);
  const shown = previews.filter(({ template }) => matchesPanelSearch(template.name, query));
  if (!shown.length) return null;
  return (
    <HorizontalShelf title="Bố cục slide" hidden={hidden} onAllChange={onAlone}>
      {shown.map(({ template, canvas }) => (
        <HoverPreview key={template.id} className="ed-shelf__card"
          preview={() => ({ name: template.name, shots: [{ key: `layout:${template.id}`, canvas }] })}>
          <button type="button" aria-label={template.name} disabled={disabled} onClick={() => onInsert({ kind: "FREE", canvas: template.build() })}
            {...slideCardDragProps(() => ({ kind: "TEMPLATE", choice: { kind: "FREE", canvas: template.build() } }), disabled)}>
            <LessonSnapshot slide={canvas} id={`layout:${template.id}`} />
            <span>{template.name}</span>
          </button>
        </HoverPreview>
      ))}
    </HorizontalShelf>
  );
}
