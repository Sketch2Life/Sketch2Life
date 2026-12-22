import type { PresentationRevision } from "../../../shared/api/teacherPresentationApi";
import { newId } from "./canvasModel";

type Slide = PresentationRevision["slides"][number];

/** Backend cap on slides in one presentation. */
export const MAX_SLIDES = 100;

/**
 * A copy of a slide for "Nhân bản": deep-copied, no uploaded media link, and every canvas element
 * gets a fresh id so the two slides never share element ids. Never mutates the original.
 */
export function duplicateSlideContent(slide: Slide, slideId: string): Slide {
  const copy = structuredClone(slide) as Slide;
  copy.slide_id = slideId;
  copy.media = null;
  copy.media_state = null;
  for (const block of copy.blocks ?? []) {
    if (block.type === "CANVAS") for (const el of block.elements) el.id = newId();
  }
  return copy;
}
