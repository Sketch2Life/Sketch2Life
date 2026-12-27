import { act, cleanup, render } from "@testing-library/react";
import { useRef } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { useKeepInside } from "../useKeepInside";

let box = { left: 0, top: 0, width: 0, height: 0 };
let resized: () => void = () => {};
function Panel() {
  const ref = useRef<HTMLDivElement>(null);
  useKeepInside(ref, true);
  return <div ref={(el) => {
    ref.current = el;
    // The measured box follows the margins the hook sets, as in a browser.
    if (el) el.getBoundingClientRect = () => {
      const left = box.left + (parseFloat(el.style.marginLeft) || 0);
      const top = box.top + (parseFloat(el.style.marginTop) || 0);
      return { left, top, width: box.width, height: box.height, right: left + box.width, bottom: top + box.height } as DOMRect;
    };
  }} data-testid="panel" />;
}
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

function mount(start: typeof box) {
  box = start;
  vi.stubGlobal("innerWidth", 1000);
  vi.stubGlobal("innerHeight", 600);
  vi.stubGlobal("ResizeObserver", class { constructor(cb: () => void) { resized = cb; } observe() {} disconnect() {} });
  return render(<Panel />).getByTestId("panel");
}

describe("useKeepInside", () => {
  it("pulls a panel back from the right edge, and again when its content grows", () => {
    const panel = mount({ left: 900, top: 50, width: 80, height: 100 });
    expect(panel.style.marginLeft).toBe("");
    box = { left: 900, top: 50, width: 260, height: 100 };
    act(() => resized());
    expect(panel.style.marginLeft).toBe("-168px");
  });

  it("keeps the other three sides inside too", () => {
    expect(mount({ left: -20, top: 50, width: 80, height: 100 }).style.marginLeft).toBe("28px");
    cleanup();
    expect(mount({ left: 10, top: 500, width: 80, height: 200 }).style.marginTop).toBe("-108px");
    cleanup();
    const tall = mount({ left: 10, top: 100, width: 80, height: 900 });
    expect(tall.style.marginTop).toBe("-92px");
    expect(tall.style.maxHeight).toBe("584px");
  });
});
