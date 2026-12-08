import type { LessonContent, LessonIllustration } from "../../../shared/api/backendApi";

export const NO_ILLUSTRATION: LessonIllustration = { svg_catalog_entry_id: null, svg_hidden: false, image_asset_ref: null };

/** Null when nothing is chosen, so a lesson without illustration choices keeps its old shape. */
export function normalizeIllustration(value: LessonIllustration | null | undefined): LessonIllustration | null {
  if (!value) return null;
  const next: LessonIllustration = {
    svg_catalog_entry_id: value.svg_hidden ? null : value.svg_catalog_entry_id || null,
    svg_hidden: Boolean(value.svg_hidden),
    image_asset_ref: value.image_asset_ref || null,
  };
  return next.svg_catalog_entry_id || next.svg_hidden || next.image_asset_ref ? next : null;
}

/** Lesson content with the illustration key present only when something is chosen. */
export function withIllustration<T extends LessonContent>(content: T, value: LessonIllustration | null | undefined): T {
  const { illustration: _dropped, ...rest } = content;
  void _dropped;
  const next = normalizeIllustration(value);
  return (next ? { ...rest, illustration: next } : rest) as T;
}

/** Text for comparing two lesson contents; an empty illustration equals a missing one. */
export function lessonContentSignature(content: LessonContent): string {
  const { illustration, ...rest } = content;
  return JSON.stringify([rest, normalizeIllustration(illustration)]);
}
