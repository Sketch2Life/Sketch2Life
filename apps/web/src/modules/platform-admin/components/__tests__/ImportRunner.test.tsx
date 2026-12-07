import { cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { ImportRunner } from "../ImportRunner";

afterEach(cleanup);

describe("ImportRunner", () => {
  it("is decorative and follows the progress position without leaving the track", () => {
    const view = render(<ImportRunner done={75} total={150} />);
    const track = view.container.querySelector(".pa-svg-runner");
    const picture = view.container.querySelector("picture");
    expect(track?.getAttribute("aria-hidden")).toBe("true");
    expect(view.container.querySelector("img")?.getAttribute("alt")).toBe("");
    expect(picture?.style.left).toBe("50%");

    view.rerender(<ImportRunner done={200} total={150} />);
    expect(picture?.style.left).toBe("100%");
    expect(picture?.style.transform).toBe("translateX(-100%)");
  });

  it("offers a still frame when motion is reduced", () => {
    const view = render(<ImportRunner done={0} total={150} />);
    expect(view.container.querySelector("source")?.getAttribute("media")).toBe("(prefers-reduced-motion: reduce)");
  });
});
