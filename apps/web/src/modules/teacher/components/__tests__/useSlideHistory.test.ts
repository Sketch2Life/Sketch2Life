import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useSlideHistory } from "../useSlideHistory";

describe("useSlideHistory", () => {
  beforeEach(() => { vi.useFakeTimers(); vi.setSystemTime(new Date("2026-12-20T10:00:00Z")); });
  afterEach(() => vi.useRealTimers());

  it("undoes and redoes edits, and clears redo after a new edit", () => {
    const { result } = renderHook(() => useSlideHistory<string>("a"));
    act(() => result.current.set("b"));
    act(() => result.current.set("c"));
    expect(result.current.value).toBe("c");
    act(() => result.current.undo());
    expect(result.current.value).toBe("b");
    act(() => result.current.redo());
    expect(result.current.value).toBe("c");
    act(() => { result.current.undo(); result.current.undo(); });
    expect(result.current.value).toBe("a");
    expect(result.current.canUndo).toBe(false);
    act(() => result.current.set("d"));
    expect(result.current.canRedo).toBe(false);
  });

  it("merges keystrokes in one field into a single step, but not across fields or after a pause", () => {
    const { result } = renderHook(() => useSlideHistory<string>(""));
    act(() => result.current.set("x", { merge: "title" }));
    act(() => result.current.set("xy", { merge: "title" }));
    act(() => result.current.set("xyz", { merge: "title" }));
    act(() => result.current.undo());
    expect(result.current.value).toBe("");
    act(() => result.current.redo());
    act(() => result.current.set("xyz!", { merge: "body" }));
    act(() => result.current.undo());
    expect(result.current.value).toBe("xyz");
    act(() => result.current.redo());
    vi.advanceTimersByTime(3000);
    act(() => result.current.set("xyz!!", { merge: "body" }));
    act(() => result.current.undo());
    expect(result.current.value).toBe("xyz!");
  });

  it("reset replaces the value without leaving anything to undo", () => {
    const { result } = renderHook(() => useSlideHistory<string>("a"));
    act(() => result.current.set("b"));
    act(() => result.current.reset("server"));
    expect(result.current.value).toBe("server");
    expect(result.current.canUndo).toBe(false);
    expect(result.current.canRedo).toBe(false);
  });
});
