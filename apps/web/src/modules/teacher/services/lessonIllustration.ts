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

const PICTURE_TYPES: Record<string, string> = { jpg: "image/jpeg", jpeg: "image/jpeg", png: "image/png", webp: "image/webp" };
export const LESSON_PICTURE_MAX_BYTES = 20 * 1024 * 1024;
export const LESSON_PICTURE_WRONG_TYPE = "Tệp này không phải ảnh JPEG, PNG hoặc WebP. Hãy chọn một tệp ảnh khác.";
export const LESSON_PICTURE_TOO_LARGE = "Ảnh lớn hơn 20 MiB. Hãy chọn ảnh nhỏ hơn hoặc giảm kích thước ảnh.";
export const LESSON_PICTURE_EMPTY = "Tệp ảnh trống. Hãy chọn một tệp ảnh khác.";

/** Why a chosen file cannot be the lesson picture, or null when it can be uploaded. */
export function lessonPictureProblem(file: Pick<File, "name" | "type" | "size">): string | null {
  const extension = file.name.split(".").pop()?.toLowerCase() ?? "";
  const expected = PICTURE_TYPES[extension];
  if (!expected || (file.type && file.type.toLowerCase() !== expected)) return LESSON_PICTURE_WRONG_TYPE;
  if (file.size > LESSON_PICTURE_MAX_BYTES) return LESSON_PICTURE_TOO_LARGE;
  if (file.size < 1) return LESSON_PICTURE_EMPTY;
  return null;
}
