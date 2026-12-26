import { describe, expect, it } from "vitest";
import { resolveNotificationLink, resolveNotificationText } from "../notificationTemplates";

describe("notification templates", () => {
  it("uses the neutral title for unknown types and versions", () => {
    expect(resolveNotificationText("UNREGISTERED_TYPE", 1)).toEqual({ title: "Thông báo mới" });
    expect(resolveNotificationText("CLASS_ARCHIVED", 9999)).toEqual({ title: "Thông báo mới" });
  });

  it("does not accept producer parameters as display text", () => {
    const safeParameters = { label: "DO_NOT_RENDER" };
    const text = resolveNotificationText("UNREGISTERED_TYPE", 1);
    expect(JSON.stringify(text)).not.toContain(safeParameters.label);
  });

  it("has Vietnamese text for the two Public lesson decisions (FEAT-116 item 19)", () => {
    expect(resolveNotificationText("LESSON_PUBLIC_APPROVED", 1)).toEqual({
      title: "Giáo án đã được duyệt công khai",
      body: "Giáo án của bạn đã được hiển thị công khai.",
    });
    expect(resolveNotificationText("LESSON_PUBLIC_CHANGES_REQUESTED", 1)).toEqual({
      title: "Quản lý trường yêu cầu chỉnh sửa giáo án",
      body: "Hãy mở giáo án, chỉnh sửa rồi gửi duyệt công khai lại.",
    });
    // Another version of the same type has no text yet.
    expect(resolveNotificationText("LESSON_PUBLIC_APPROVED", 2)).toEqual({ title: "Thông báo mới" });
  });

  it("links a lesson decision to the Teacher lesson page by its opaque reference", () => {
    const lessonRef = "8f1c2b7e-0000-4000-8000-000000000002";
    for (const type of ["LESSON_PUBLIC_APPROVED", "LESSON_PUBLIC_CHANGES_REQUESTED"]) {
      expect(resolveNotificationLink(type, 1, { lesson_ref: lessonRef, version_no: 3 })).toEqual({
        href: `/teacher/t02-lesson-authoring?lesson=${lessonRef}`,
        label: "Mở giáo án",
      });
    }
  });

  it("gives no link for another type, another version, or a reference that is not opaque", () => {
    expect(resolveNotificationLink("UNREGISTERED_TYPE", 1, { lesson_ref: "lesson-1" })).toBeNull();
    expect(resolveNotificationLink("LESSON_PUBLIC_APPROVED", 2, { lesson_ref: "lesson-1" })).toBeNull();
    expect(resolveNotificationLink("LESSON_PUBLIC_APPROVED", 1, {})).toBeNull();
    expect(resolveNotificationLink("LESSON_PUBLIC_APPROVED", 1, { lesson_ref: 7 })).toBeNull();
    expect(resolveNotificationLink("LESSON_PUBLIC_APPROVED", 1, { lesson_ref: "../school?x=1" })).toBeNull();
    expect(resolveNotificationLink("LESSON_PUBLIC_APPROVED", 1, { lesson_ref: "https://example.test/a" })).toBeNull();
  });
});
