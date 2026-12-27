import type { GuideSlideSet, GuideSlideSubject, PresentationRevision } from "../../../shared/api/teacherPresentationApi";
import type { SlideBlock } from "../../../shared/slides/slideBlocks";

/*
 * Which slides of a lesson are a drawing-guide set. Replacing a set removes slides, so a title or a position is never
 * enough: every slide from the opening to the closing one must carry the title AND content of a slide of that
 * subject's built guide. Anything else in between, and nothing is removed.
 */

export const GUIDE_OPENING = "Hôm nay mình vẽ";
export const GUIDE_CLOSING = "Ôn lại";

type Slide = PresentationRevision["slides"][number];
export type BuiltSlide = GuideSlideSet["slides"][number];
export type GuideAge = "3_4" | "5_6";
/** The built guides looked up so far; null when one could not be had (its slides then count as the teacher's). */
export type BuiltSets = Readonly<Record<string, readonly BuiltSlide[] | null>>;

export const setKey = (subjectId: string, age: GuideAge) => `${subjectId}:${age}`;

export interface GuideCandidate { at: number; subjectId: string; name: string; age: GuideAge; key: string }
export interface GuideRun { from: number; to: number; subjectId: string; name: string; age: GuideAge }

/** Every slide that could open a set, with the guide it has to be compared against. */
export function guideCandidates(list: readonly Slide[], subjects: readonly GuideSlideSubject[]): GuideCandidate[] {
  return list.flatMap((slide, at) => {
    if (!(slide.layout === "TITLE" || slide.layout === "FREE") || !slide.title.startsWith(GUIDE_OPENING)) return [];
    const name = slide.title.slice(GUIDE_OPENING.length).trim();
    const subject = subjects.find((item) => item.name_vi === name);
    if (!subject) return [];
    const end = list.findIndex((item, index) => index > at && item.title === GUIDE_CLOSING);
    const age: GuideAge = list.slice(at, end < 0 ? list.length : end).some((item) => item.title.includes("5–6")) ? "5_6" : "3_4";
    return [{ at, subjectId: subject.subject_id, name, age, key: setKey(subject.subject_id, age) }];
  });
}

interface Content { texts: Set<string>; photos: Set<string>; draws: boolean }

/** What a slide holds, the same for a saved block slide, a free slide and a slide of a built guide. */
function contentOf(slide: { title: string; body_text?: string; blocks?: SlideBlock[] }): Content {
  const content: Content = { texts: new Set(), photos: new Set(), draws: false };
  const say = (value: string | undefined) => {
    for (const line of (value ?? "").split("\n")) {
      const words = line.replace(/^•\s*/, "").trim().slice(0, 200);
      // Short words and headings are the same on any slide: they prove nothing.
      if (words.length >= 8 && words !== slide.title && words !== "Lưu ý an toàn") content.texts.add(words);
    }
  };
  const read = (block: SlideBlock) => {
    if (block.type === "TEXT") say(block.text);
    else if (block.type === "BULLETS" || block.type === "SAFETY") block.items.forEach(say);
    else if (block.type === "PHOTO") { content.photos.add(block.photo_id); say(block.caption); }
    else if (block.type === "QUESTIONS") block.items.forEach((item) => say(item.text));
    else if (block.type === "VOCAB") block.items.forEach((item) => say(item.plain));
    else if (block.type === "DRAW_STEPS") content.draws = true;
    else if (block.type === "CANVAS") {
      for (const element of block.elements) {
        if (element.type === "TEXT") say(element.text);
        else if (element.type === "IMAGE" && element.photo_id) content.photos.add(element.photo_id);
        else if (element.type === "WIDGET") read(element.block);
      }
    }
  };
  say(slide.body_text);
  (slide.blocks ?? []).forEach(read);
  return content;
}

const shares = (a: Set<string>, b: Set<string>) => [...a].some((value) => b.has(value));

export function isSlideOf(slide: Slide, built: BuiltSlide): boolean {
  if (slide.title !== built.title) return false;
  const mine = contentOf(slide);
  const theirs = contentOf(built);
  return shares(theirs.photos, mine.photos) || (theirs.draws && mine.draws) || shares(theirs.texts, mine.texts);
}

/** The whole sets of a lesson: opening to closing, every slide recognised, none of them twice. */
export function findGuideSets(list: readonly Slide[], subjects: readonly GuideSlideSubject[], built: BuiltSets): GuideRun[] {
  return guideCandidates(list, subjects).flatMap(({ at, subjectId, name, age, key }) => {
    const guide = built[key];
    const closing = list.findIndex((slide, index) => index > at && slide.title === GUIDE_CLOSING);
    if (!guide || closing < 0) return [];
    const claimed = new Set<number>();
    const whole = list.slice(at, closing + 1).every((slide) => {
      const match = guide.findIndex((item, index) => !claimed.has(index) && isSlideOf(slide, item));
      claimed.add(match);
      return match >= 0;
    });
    return whole ? [{ from: at, to: closing + 1, subjectId, name, age }] : [];
  });
}

/** The set a new one takes the place of: the same subject's, else the first. */
export const setToReplace = (runs: readonly GuideRun[], subjectId: string): GuideRun | null =>
  runs.find((run) => run.subjectId === subjectId) ?? runs[0] ?? null;

/** `added` in place of `target`, else after the slide `afterId`; a lesson of one blank slide is simply filled. */
export function placeGuide(current: readonly Slide[], added: readonly Slide[], target: GuideRun | null, afterId: string): Slide[] {
  const blank = current.length === 1 && !current[0].title && !current[0].body_text && !current[0].media && !(current[0].blocks ?? []).length;
  const after = current.findIndex((slide) => slide.slide_id === afterId);
  const [from, to] = blank ? [0, 1] : target ? [target.from, target.to] : after < 0 ? [current.length, current.length] : [after + 1, after + 1];
  return [...current.slice(0, from), ...added, ...current.slice(to)].map((slide, index) => ({ ...slide, position: index + 1 }));
}
