export interface NotificationText {
  title: string;
  body?: string;
}

export interface NotificationLink {
  href: string;
  label: string;
}

/** The Teacher lesson page; `?lesson=` opens one saved lesson. */
export const TEACHER_LESSON_PATH = "/teacher/t02-lesson-authoring";

// Display text is kept in this file, one entry per `type:version` (owner decision 2026-12-08,
// FEAT-116 item 19). The server sends only the type, the version and opaque references; a
// producer parameter is never shown as text.
const templates: ReadonlyMap<string, NotificationText> = new Map([
  ["LESSON_PUBLIC_APPROVED:1", {
    title: "Giáo án đã được duyệt công khai",
    body: "Giáo án của bạn đã được hiển thị công khai.",
  }],
  ["LESSON_PUBLIC_CHANGES_REQUESTED:1", {
    title: "Quản lý trường yêu cầu chỉnh sửa giáo án",
    body: "Hãy mở giáo án, chỉnh sửa rồi gửi duyệt công khai lại.",
  }],
]);

// Notices that point at one Teacher lesson through the opaque `lesson_ref` parameter.
const lessonLinkTypes: ReadonlySet<string> = new Set([
  "LESSON_PUBLIC_APPROVED:1",
  "LESSON_PUBLIC_CHANGES_REQUESTED:1",
]);
const opaqueRef = /^[A-Za-z0-9_.:-]{1,64}$/;

export function resolveNotificationText(type: string, templateVersion: number): NotificationText {
  const key = `${type}:${templateVersion}`;
  // A type without an entry above shows the neutral title.
  return templates.get(key) ?? { title: "Thông báo mới" };
}

/** Where the notice leads, or `null` when its type has no page or its reference is not usable. */
export function resolveNotificationLink(
  type: string,
  templateVersion: number,
  safeParameters: Readonly<Record<string, boolean | number | string>>,
): NotificationLink | null {
  if (!lessonLinkTypes.has(`${type}:${templateVersion}`)) return null;
  const lessonRef = safeParameters.lesson_ref;
  if (typeof lessonRef !== "string" || !opaqueRef.test(lessonRef)) return null;
  return { href: `${TEACHER_LESSON_PATH}?lesson=${encodeURIComponent(lessonRef)}`, label: "Mở giáo án" };
}
