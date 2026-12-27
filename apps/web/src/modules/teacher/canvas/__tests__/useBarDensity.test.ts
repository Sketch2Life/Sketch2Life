import { expect, it } from "vitest";
import { useBarDensity } from "../useBarDensity";

it.each([[1100, "full"], [700, "compact"], [500, "min"]])("returns the toolbar density at %dpx", (width, mode) => {
  expect(useBarDensity(width)).toBe(mode);
});
