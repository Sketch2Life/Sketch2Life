import { describe, expect, it } from "vitest";
import {
  boxFromDrag, draftProblems, emptyDraft, markProblem, pointInPhoto, resetStep, setMarks, setText, setVideos,
  spokenOrder, videoProblem, videoProvider,
} from "../guideEditorLogic";

const mark = (label: string, note = "", x = 0.1) => ({ label, note, x, y: 0.1, w: 0.2, h: 0.2 });

describe("drawing a ring", () => {
  it("normalises a drag from any corner and keeps it inside the photo", () => {
    expect(boxFromDrag({ x: 0.6, y: 0.7 }, { x: 0.2, y: 0.3 })).toEqual({ x: 0.2, y: 0.3, w: 0.4, h: 0.4 });
    expect(boxFromDrag({ x: 0.8, y: 0.8 }, { x: 1.4, y: 1.2 })).toEqual({ x: 0.8, y: 0.8, w: 0.2, h: 0.2 });
  });
  it("turns a pointer position into photo fractions", () => {
    expect(pointInPhoto(150, 60, { left: 100, top: 10, width: 200, height: 100 })).toEqual({ x: 0.25, y: 0.5 });
    expect(pointInPhoto(0, 500, { left: 100, top: 10, width: 200, height: 100 })).toEqual({ x: 0, y: 1 });
  });
  it("refuses a tiny or unnamed ring and a note with a sentence too long to read", () => {
    expect(markProblem({ ...mark("Tai"), w: 0.01 })).toBe("Vòng quá nhỏ.");
    expect(markProblem(mark(" "))).toMatch(/Tên vòng/);
    expect(markProblem(mark("Tai", `${"a".repeat(101)}.`))).toMatch(/100 ký tự/);
    expect(markProblem(mark("Tai", "Tai nghe rất tốt."))).toBeNull();
  });
  it("reads each label once and only when there is more than one", () => {
    expect(spokenOrder([mark("Tai", "a."), mark("Tai", "b."), mark("Mắt", "c.")])).toEqual(["Tai", "Mắt"]);
    expect(spokenOrder([mark("Tai", "a."), mark("Mắt")])).toEqual([]);
  });
});

describe("editing a step", () => {
  it("keeps only what changed, and typing the built-in text back removes the override", () => {
    let draft = setText(emptyDraft("rabbit"), 2, "callout_vi", "Tai thỏ", "Tai");
    expect(draft.steps).toEqual([{ step_index: 2, texts: { callout_vi: "Tai thỏ" } }]);
    draft = setText(draft, 2, "callout_vi", "Tai", "Tai");
    expect(draft.steps).toEqual([]);
  });
  it("caps marks and videos and drops an emptied step", () => {
    const many = Array.from({ length: 10 }, (_, i) => mark(`m${i}`));
    expect(setMarks(emptyDraft("rabbit"), 1, "rabbit_head", many).steps[0].photo?.marks).toHaveLength(8);
    const video = { url: "https://youtu.be/dQw4w9WgXcQ", label_vi: "a", start: 0, end: 5 };
    expect(setVideos(emptyDraft("rabbit"), 1, [video, video, video, video]).steps[0].videos).toHaveLength(3);
    expect(setVideos(emptyDraft("rabbit"), 1, []).steps).toEqual([]);
  });
  it("resets one step without touching the others", () => {
    let draft = setText(emptyDraft("rabbit"), 1, "term_vi", "x", "y");
    draft = setText(draft, 3, "term_vi", "z", "y");
    expect(resetStep(draft, 1).steps.map((s) => s.step_index)).toEqual([3]);
  });
});

describe("video links", () => {
  it.each([
    ["https://www.youtube.com/watch?v=dQw4w9WgXcQ", "youtube"],
    ["https://youtu.be/dQw4w9WgXcQ?t=3", "youtube"],
    ["https://vimeo.com/123456789", "vimeo"],
    ["http://youtu.be/dQw4w9WgXcQ", null],
    ["https://youtube.com.evil.example/watch?v=dQw4w9WgXcQ", null],
    ["not a link", null],
  ])("%s -> %s", (link, expected) => expect(videoProvider(link)).toBe(expected));

  it("limits a clip to 15 seconds and needs a name", () => {
    const ok = { url: "https://youtu.be/dQw4w9WgXcQ", label_vi: "Thỏ ăn", start: 5, end: 20 };
    expect(videoProblem(ok)).toBeNull();
    expect(videoProblem({ ...ok, end: 21 })).toMatch(/15 giây/);
    expect(videoProblem({ ...ok, label_vi: "" })).toMatch(/Tên hiển thị/);
    expect(draftProblems(setVideos(emptyDraft("rabbit"), 4, [{ ...ok, end: 99 }]))[0]).toMatch(/^Bước 4/);
  });
});
