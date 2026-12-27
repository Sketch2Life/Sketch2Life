import type { Clip, GuideDoc, Learning, LearningStep } from "./guideApi";
import { isWholeDrawing, videoProvider } from "./guideEditorLogic";

const sentences = (text: string) => text.split(/(?<=[.!?])\s+/).map((part) => part.trim()).filter(Boolean);

/** The player address for a linked video: the privacy-enhanced one, related videos off (mirrors the backend). */
export function embedUrl(link: string, start: number, end: number): string | null {
  const provider = videoProvider(link);
  if (!provider) return null;
  const url = new URL(link.trim());
  const parts = url.pathname.split("/").filter(Boolean);
  if (provider === "youtube") {
    const ref = url.hostname.endsWith("youtu.be") ? parts[0] : parts[0] === "watch" ? url.searchParams.get("v") : parts[1];
    return `https://www.youtube-nocookie.com/embed/${ref}?start=${start}&end=${end}&rel=0&modestbranding=1&playsinline=1&fs=0&iv_load_policy=3`;
  }
  const ref = url.hostname === "player.vimeo.com" && parts[0] === "video" ? parts[1] : parts[parts.length - 1];
  return `https://player.vimeo.com/video/${ref}?dnt=1#t=${start}s`;
}

const clipOf = (text: string): Clip => ({ text: sentences(text).slice(0, 3).join(" ") || text });

/**
 * What the child gets from the draft as it stands, worked out here so the preview follows every keystroke.
 * A text the author did not touch keeps its recorded voice; a typed text has none yet and is read by the browser.
 */
export function liveLearning(builtin: Learning, doc: GuideDoc): Learning {
  const steps = builtin.steps.map((step): LearningStep => {
    const custom = doc.steps.find((item) => item.step_index === step.step_index);
    if (!custom) return step;
    const texts = custom.texts ?? {};
    const next: LearningStep = {
      ...step,
      term_vi: texts.term_vi ?? step.term_vi,
      callout_vi: texts.callout_vi ?? step.callout_vi,
      knowledge: {
        core_vi: texts.core_vi ?? step.knowledge.core_vi,
        more_vi: texts.more_vi ?? step.knowledge.more_vi,
        challenge_vi: texts.challenge_vi ?? step.knowledge.challenge_vi,
        answer_vi: texts.answer_vi ?? step.knowledge.answer_vi ?? "",
      },
      voice: step.voice && {
        core: texts.core_vi !== undefined ? clipOf(texts.core_vi) : step.voice.core,
        more: texts.more_vi !== undefined ? clipOf(texts.more_vi) : step.voice.more,
        challenge: texts.challenge_vi !== undefined ? clipOf(texts.challenge_vi) : step.voice.challenge,
        answer: texts.answer_vi !== undefined ? clipOf(texts.answer_vi) : step.voice.answer,
      },
    };
    if (custom.photo) {
      const upload = doc.uploads[custom.photo.photo_id];
      const stops: LearningStep["tour"] = [];
      for (const mark of custom.photo.marks) {
        if (mark.note && stops.every((stop) => stop.label !== mark.label)) stops.push({ label: mark.label, clip: clipOf(mark.note) });
      }
      const whole = isWholeDrawing(custom.photo.photo_id);
      next.photo = {
        photo_id: custom.photo.photo_id,
        aspect: upload?.aspect ?? (whole ? 1 : step.photo?.aspect ?? 1),
        focus: whole ? null : custom.photo.focus ?? step.photo?.focus ?? null,
        marks: custom.photo.marks,
        origin: upload ? "teacher" : "illustration",
      };
      next.tour = stops.length > 1 ? stops : [];
      if (!whole) next.closeup = null; // an older draft: one picture with its own rings, no whole drawing beside it
    }
    if (custom.closeup) {
      const upload = doc.uploads[custom.closeup.photo_id];
      next.closeup = { photo_id: custom.closeup.photo_id, aspect: upload?.aspect ?? 1, marks: [], focus: null, origin: upload ? "teacher" : "illustration" };
    }
    if (custom.videos) {
      next.embeds = custom.videos.flatMap((video) => {
        const url = embedUrl(video.url, video.start, video.end);
        return url ? [{ label_vi: video.label_vi, embed_url: url }] : [];
      });
    }
    return next;
  });
  return { ...builtin, steps };
}
