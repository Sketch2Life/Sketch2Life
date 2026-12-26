import { expect, it } from "vitest";
import cases from "../../../../../../../backend/src/sketch2life/resources/preschool_content_vi.json";
import { preschoolFactWarning, preschoolNotesWarning } from "../preschoolContent";

it.each(cases.pass)("permits %s", (text) => expect(preschoolFactWarning(text)).toBe(false));
it.each(cases.block)("warns about %s", (text) => expect(preschoolFactWarning(text)).toBe(true));
it("checks four short ideas and counts for the youngest children", () => {
  const notes = "Đây là mèo. Mèo có hai tai. Mèo kêu meo meo. Mèo sống trong nhà.";
  expect(preschoolNotesWarning(notes)).toBe(false);
  expect(preschoolNotesWarning(notes.replace("hai", "sáu"))).toBe(true);
  expect(preschoolNotesWarning(notes.replace("hai", "hai ".repeat(8)))).toBe(true);
  expect(preschoolNotesWarning(notes + " Mèo ngủ.")).toBe(true);
});
