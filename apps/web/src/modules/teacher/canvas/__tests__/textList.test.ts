import { describe, expect, it } from "vitest";
import { listModeOf, nextListMode, withList } from "../textList";

describe("list prefixes", () => {
  it("cycles none, bullets, numbers and back to exactly the typed text", () => {
    const typed = "Vẽ đầu\n\n  Vẽ đuôi ";
    const bullets = withList(typed, nextListMode(listModeOf(typed)));
    expect(bullets).toBe("• Vẽ đầu\n\n•   Vẽ đuôi ");
    const numbers = withList(bullets, nextListMode(listModeOf(bullets)));
    expect(numbers).toBe("1. Vẽ đầu\n\n2.   Vẽ đuôi ");
    expect(withList(numbers, nextListMode(listModeOf(numbers)))).toBe(typed);
  });

  it("treats a text as a list only when every written line has the prefix", () => {
    expect(listModeOf("• a\nb")).toBe("none");
    expect(listModeOf("1. a\n2. b")).toBe("number");
    expect(listModeOf("")).toBe("none");
    expect(withList(withList(withList("1. a\nb", "bullet"), "number"), "none")).toBe("1. a\nb");
  });
});
