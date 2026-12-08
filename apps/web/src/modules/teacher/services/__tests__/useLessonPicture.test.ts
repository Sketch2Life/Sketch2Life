import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, renderHook, waitFor } from "@testing-library/react";
import { useLessonPicture } from "../useLessonPicture";

const mocks = vi.hoisted(() => ({ image: vi.fn() }));
vi.mock("../../../../shared/api/teacherLessonIllustrationApi", () => ({
  teacherLessonIllustrationApi: { image: mocks.image },
}));

const base = { organizationId: "org-test", lessonId: "lesson-1", imageRef: "upl_saved" as string | null, enabled: true };

beforeEach(() => {
  URL.createObjectURL = vi.fn(() => "blob:lesson-picture");
  URL.revokeObjectURL = vi.fn();
});
afterEach(() => { cleanup(); vi.clearAllMocks(); });

describe("lesson picture for the slide preview", () => {
  it("is loading first and ready once the backend returns the picture", async () => {
    mocks.image.mockResolvedValue(new Blob(["x"], { type: "image/png" }));
    const { result, unmount } = renderHook(() => useLessonPicture(base));
    expect(result.current).toEqual({ status: "loading" });
    await waitFor(() => expect(result.current).toEqual({ status: "ready", url: "blob:lesson-picture" }));
    expect(mocks.image).toHaveBeenCalledWith("org-test", "lesson-1", "upl_saved", expect.anything());
    unmount();
    expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:lesson-picture");
  });

  it("gives no picture when the backend cannot return it", async () => {
    mocks.image.mockRejectedValue(new Error("no picture"));
    const { result } = renderHook(() => useLessonPicture(base));
    await waitFor(() => expect(result.current).toBeNull());
  });

  it("asks nothing while the preview is closed or the lesson has no picture", () => {
    const closed = renderHook(() => useLessonPicture({ ...base, enabled: false }));
    expect(closed.result.current).toBeNull();
    const none = renderHook(() => useLessonPicture({ ...base, imageRef: null }));
    expect(none.result.current).toBeNull();
    const unsaved = renderHook(() => useLessonPicture({ ...base, lessonId: null }));
    expect(unsaved.result.current).toBeNull();
    expect(mocks.image).not.toHaveBeenCalled();
  });

  it("drops the picture when it is removed from the lesson", async () => {
    mocks.image.mockResolvedValue(new Blob(["x"], { type: "image/png" }));
    const { result, rerender } = renderHook((props: typeof base) => useLessonPicture(props), { initialProps: base });
    await waitFor(() => expect(result.current?.status).toBe("ready"));
    rerender({ ...base, imageRef: null });
    expect(result.current).toBeNull();
  });

  it("uses the file the Teacher has just chosen without asking the backend", async () => {
    const file = new File(["a"], "to.png", { type: "image/png" });
    const { result } = renderHook(() => useLessonPicture({ ...base, imageRef: "upl_new", localFile: file }));
    await waitFor(() => expect(result.current).toEqual({ status: "ready", url: "blob:lesson-picture" }));
    expect(URL.createObjectURL).toHaveBeenCalledWith(file);
    expect(mocks.image).not.toHaveBeenCalled();
  });
});
