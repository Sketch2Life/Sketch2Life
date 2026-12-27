import { describe, expect, it } from "vitest";
import { blocksToCanvas } from "../blocksToCanvas";
import { findGuideSets, placeGuide, setToReplace, type BuiltSlide } from "../guideSet";

const built = (name: string): BuiltSlide[] => [
  { title: `Hôm nay mình vẽ ${name}`, body_text: `${name} là con vật nuôi trong nhà.`, layout: "TITLE", notes: "", blocks: [{ type: "BULLETS", items: [`${name} là con vật nuôi trong nhà.`, `Nhóm của ${name} là thú cưng.`] }] },
  { title: `Quan sát ${name}`, body_text: "", layout: "OBSERVE", notes: "", blocks: [{ type: "PHOTO", photo_id: `ph_${name}`, aspect: 1, marks: [], caption: "Con nhìn thấy những gì?", credit: "" }] },
  { title: `Cùng vẽ ${name}`, body_text: "", layout: "DRAW_STEPS", notes: "", blocks: [{ type: "DRAW_STEPS", steps: [{ text: "Vẽ đầu", strokes: [[[0, 0], [1, 1]]] }] }] },
  { title: "Ôn lại", body_text: "", layout: "TEXT", notes: "", blocks: [{ type: "TEXT", text: `Hôm nay mình đã biết về ${name}.` }] },
] as never;

type Slide = Parameters<typeof findGuideSets>[0][number];
let made = 0;
const slide = (title: string, patch: Partial<Slide> = {}): Slide => ({ slide_id: `s${made++}`, position: 1, title, body_text: "", media: null, media_state: null, layout: "FREE", blocks: [], ...patch });
/** A set as it is added today (free slides), or as it was saved before (block slides). */
const added = (name: string) => built(name).map((item) => slide(item.title, { blocks: [blocksToCanvas(item)] }));
const oldSet = (name: string) => built(name).map((item) => slide(item.title, { layout: item.layout, body_text: item.body_text, blocks: item.blocks }));
const own = (title: string) => slide(title, { blocks: [{ type: "CANVAS", background: "#FFFFFF", elements: [] }] });

const subjects = [{ subject_id: "cat", name_vi: "mèo" }, { subject_id: "dog", name_vi: "chó" }] as never;
const sets = { "cat:3_4": built("mèo"), "dog:3_4": built("chó") };
const runs = (list: Slide[]) => findGuideSets(list, subjects, sets);
const spans = (list: Slide[]) => runs(list).map((run) => [run.name, run.from, run.to]);

describe("which slides are a drawing set", () => {
  it("an untouched set, as free slides or as old block slides, with the lesson's own slides around it", () => {
    expect(spans([own("A"), ...added("mèo"), own("B")])).toEqual([["mèo", 1, 5]]);
    expect(spans([...oldSet("mèo"), own("B")])).toEqual([["mèo", 0, 4]]);
  });

  it("a set with a slide deleted is still a set", () => {
    const list = added("mèo");
    expect(spans([list[0], list[2], list[3]])).toEqual([["mèo", 0, 3]]);
  });

  it("the tester's case: a lone opening slide, the teacher's slides, and the teacher's own “Ôn lại”", () => {
    const list = [own("Mở đầu"), added("mèo")[0], own("Quan sát"), own("Tập vẽ"), own("Ôn lại")];
    expect(runs(list)).toEqual([]);
    // Even with the guide's title for it, a slide without the guide's content is the teacher's.
    expect(runs([added("mèo")[0], own("Quan sát mèo"), own("Ôn lại")])).toEqual([]);
  });

  it("a teacher's slide in the middle, a renamed slide or a copied slide: nothing to replace", () => {
    const list = added("mèo");
    expect(runs([list[0], own("Của cô"), ...list.slice(1)])).toEqual([]);
    expect(runs([list[0], { ...list[1], title: "Nhìn kỹ nhé" }, list[2], list[3]])).toEqual([]);
    expect(runs([list[0], list[1], { ...list[1], slide_id: "copy" }, list[2], list[3]])).toEqual([]);
    expect(runs(list.slice(0, 3))).toEqual([]);
  });

  it("is not recognised while its built guide cannot be had", () => {
    expect(findGuideSets(added("mèo"), subjects, { "cat:3_4": null })).toEqual([]);
  });

  it("two sets: the same subject's is replaced, else the first", () => {
    const list = [...added("mèo"), own("A"), ...added("chó")];
    expect(spans(list)).toEqual([["mèo", 0, 4], ["chó", 5, 9]]);
    expect(setToReplace(runs(list), "dog")?.name).toBe("chó");
    expect(setToReplace(runs(list), "fish")?.name).toBe("mèo");
  });
});

describe("where a set goes", () => {
  const titles = (list: Slide[]) => list.map((item) => item.title);
  const list = [own("A"), own("B")];
  it("after the current slide when nothing is replaced, removing nothing", () => {
    expect(titles(placeGuide(list, [own("x")], null, list[0].slide_id))).toEqual(["A", "x", "B"]);
  });
  it("in place of exactly the replaced run", () => {
    const whole = [own("A"), ...added("mèo"), own("B")];
    expect(titles(placeGuide(whole, [own("x")], runs(whole)[0], whole[0].slide_id))).toEqual(["A", "x", "B"]);
  });
  it("fills a lesson that is one blank slide", () => {
    expect(titles(placeGuide([slide("")], [own("x")], null, ""))).toEqual(["x"]);
  });
});
