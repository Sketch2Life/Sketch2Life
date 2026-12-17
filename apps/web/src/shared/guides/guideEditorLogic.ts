// Pure rules of the guide editor (FEAT-113 amendments 2 and 3): drawing a ring, editing one step of a draft
// without losing what the teacher left alone, and checking a video link before it is sent. The backend checks
// the same rules again; this file only gives the teacher the answer sooner.
import type { Box, Check, DraftStep, GuideDoc as GuideDraft, GuideStatus, Mark, PhotoChoice, TextKey, VideoLink } from "./guideApi";

export const MAX_MARKS = 8;
export const MAX_VIDEOS = 3;
export const MAX_CLIP_SECONDS = 15;
export const MIN_BOX = 0.02;
export const TEXT_LIMITS: Record<TextKey, number> = { term_vi: 40, callout_vi: 60, core_vi: 120, more_vi: 220, challenge_vi: 160, answer_vi: 160 };
export const MAX_NOTE = 140;

const clamp = (value: number) => Math.min(1, Math.max(0, value));
const round = (value: number) => Math.round(value * 1000) / 1000;

/** The rectangle a drag draws, as fractions of the photo, whichever corner the teacher started from. */
export function boxFromDrag(start: { x: number; y: number }, end: { x: number; y: number }): Box {
  const left = clamp(Math.min(start.x, end.x));
  const top = clamp(Math.min(start.y, end.y));
  const right = clamp(Math.max(start.x, end.x));
  const bottom = clamp(Math.max(start.y, end.y));
  return { x: round(left), y: round(top), w: round(right - left), h: round(bottom - top) };
}
export const isUsableBox = (box: Box) => box.w >= MIN_BOX && box.h >= MIN_BOX;

/** A pointer position inside the photo's on-screen rectangle, as fractions of its width and height. */
export function pointInPhoto(clientX: number, clientY: number, rect: { left: number; top: number; width: number; height: number }) {
  return { x: clamp((clientX - rect.left) / rect.width), y: clamp((clientY - rect.top) / rect.height) };
}

export const emptyDraft = (subjectId: string): GuideDraft => ({
  schema_version: "sketch2life.guide-customization.v1", subject_id: subjectId, status: "DRAFT", uploads: {}, steps: [],
});

function withStep(draft: GuideDraft, index: number, change: (step: DraftStep) => DraftStep | null): GuideDraft {
  const current = draft.steps.find((item) => item.step_index === index) ?? { step_index: index };
  const next = change(current);
  const others = draft.steps.filter((item) => item.step_index !== index);
  const kept = next && (next.texts || next.photo || next.closeup || (next.videos && next.videos.length)) ? [...others, next] : others;
  return { ...draft, steps: kept.sort((a, b) => a.step_index - b.step_index) };
}

/** Typing the built-in text back removes the override, so the step falls through to the built-in value again. */
export function setText(draft: GuideDraft, index: number, key: TextKey, value: string, builtin: string): GuideDraft {
  return withStep(draft, index, (step) => {
    const texts = { ...(step.texts ?? {}) };
    if (value.trim() === builtin.trim()) delete texts[key]; else texts[key] = value;
    return { ...step, texts: Object.keys(texts).length ? texts : undefined };
  });
}

export function setPhoto(draft: GuideDraft, index: number, photo: PhotoChoice | undefined): GuideDraft {
  return withStep(draft, index, (step) => ({ ...step, photo }));
}

export function setMarks(draft: GuideDraft, index: number, photoId: string, marks: Mark[], focus?: Box): GuideDraft {
  return withStep(draft, index, (step) => ({ ...step, photo: { photo_id: photoId, marks: marks.slice(0, MAX_MARKS), focus } }));
}

/** The picture of the part, shown large; ``undefined`` goes back to the built-in close-up. */
export function setCloseup(draft: GuideDraft, index: number, photoId: string | undefined): GuideDraft {
  return withStep(draft, index, (step) => ({ ...step, closeup: photoId ? { photo_id: photoId } : undefined }));
}

/** An older draft rings its own picture; the new way rings the whole drawing and keeps that picture as the close-up. */
export function moveToCloseup(draft: GuideDraft, index: number): GuideDraft {
  return withStep(draft, index, (step) => (step.photo && !step.photo.photo_id.startsWith("ill_")
    ? { ...step, photo: undefined, closeup: { photo_id: step.photo.photo_id } }
    : step));
}

/** Rings that sit on the whole drawing carry its id; any other id is a picture of the part, from an older draft. */
export const isWholeDrawing = (photoId: string | undefined | null) => !!photoId && photoId.startsWith("ill_");

export function setVideos(draft: GuideDraft, index: number, videos: VideoLink[]): GuideDraft {
  return withStep(draft, index, (step) => ({ ...step, videos: videos.slice(0, MAX_VIDEOS) }));
}

export function resetStep(draft: GuideDraft, index: number): GuideDraft {
  return withStep(draft, index, () => null);
}

const YOUTUBE_HOSTS = new Set(["youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be", "www.youtu.be"]);
const VIMEO_HOSTS = new Set(["vimeo.com", "www.vimeo.com", "player.vimeo.com"]);

/** Mirrors the backend: only https YouTube and Vimeo links are accepted. */
export function videoProvider(link: string): "youtube" | "vimeo" | null {
  let url: URL;
  try { url = new URL(link.trim()); } catch { return null; }
  if (url.protocol !== "https:") return null;
  const parts = url.pathname.split("/").filter(Boolean);
  if (YOUTUBE_HOSTS.has(url.hostname)) {
    const candidate = url.hostname.endsWith("youtu.be") ? parts[0]
      : parts[0] === "watch" ? url.searchParams.get("v")
      : parts.length >= 2 && ["embed", "shorts", "live"].includes(parts[0]) ? parts[1] : null;
    return candidate && /^[A-Za-z0-9_-]{11}$/.test(candidate) ? "youtube" : null;
  }
  if (VIMEO_HOSTS.has(url.hostname)) {
    const candidate = url.hostname === "player.vimeo.com" && parts[0] === "video" ? parts[1] : parts[parts.length - 1];
    return candidate && /^[0-9]{6,12}$/.test(candidate) ? "vimeo" : null;
  }
  return null;
}

/** Why a video row cannot be saved yet, in the teacher's words; null when it is fine. */
export function videoProblem(video: VideoLink): string | null {
  if (!videoProvider(video.url)) return "Chỉ nhận liên kết https của YouTube hoặc Vimeo.";
  if (!video.label_vi.trim() || video.label_vi.trim().length > 30) return "Tên hiển thị cần 1 đến 30 ký tự.";
  if (!Number.isInteger(video.start) || !Number.isInteger(video.end) || video.start < 0) return "Giây bắt đầu và kết thúc phải là số nguyên.";
  if (video.end - video.start <= 0 || video.end - video.start > MAX_CLIP_SECONDS) return `Đoạn phát dài 1 đến ${MAX_CLIP_SECONDS} giây.`;
  return null;
}

/** Why a mark cannot be saved yet; null when it is fine. */
export function markProblem(mark: Mark): string | null {
  if (!mark.label.trim() || mark.label.trim().length > 40) return "Tên vòng cần 1 đến 40 ký tự.";
  if (mark.note.length > MAX_NOTE) return `Lời giải thích tối đa ${MAX_NOTE} ký tự.`;
  if (mark.note && mark.note.split(/(?<=[.!?])\s+/).some((sentence) => sentence.length > 100)) return "Mỗi câu tối đa 100 ký tự để giọng đọc không bị cụt.";
  if (!isUsableBox(mark)) return "Vòng quá nhỏ.";
  return null;
}

/** Marks that share a label read once (the first with a note), so the order here is the order spoken. */
export function spokenOrder(marks: Mark[]): string[] {
  const seen: string[] = [];
  for (const mark of marks) if (mark.note && !seen.includes(mark.label)) seen.push(mark.label);
  return seen.length > 1 ? seen : [];
}

export function draftProblems(draft: GuideDraft): string[] {
  const out: string[] = [];
  for (const step of draft.steps) {
    for (const video of step.videos ?? []) { const p = videoProblem(video); if (p) out.push(`Bước ${step.step_index}: ${p}`); }
    for (const mark of step.photo?.marks ?? []) { const p = markProblem(mark); if (p) out.push(`Bước ${step.step_index}: ${p}`); }
  }
  return out;
}

export const SUBJECT_NAMES: Record<string, string> = {
  cat: "Mèo", dog: "Chó", chicken: "Gà", fish: "Cá", elephant: "Voi", rabbit: "Thỏ", duck: "Vịt", car: "Xe hơi",
  bicycle: "Xe đạp", boat: "Thuyền", train: "Tàu hỏa", airplane: "Máy bay", bus: "Xe buýt", truck: "Xe tải",
  doctor: "Bác sĩ", teacher: "Giáo viên", chef: "Đầu bếp", firefighter: "Lính cứu hỏa", police: "Cảnh sát",
  astronaut: "Phi hành gia", farmer: "Nông dân",
};
export const subjectName = (id: string) => SUBJECT_NAMES[id] ?? id;

export const VISIBILITY_LABELS: Record<"PRIVATE" | "SCHOOL" | "TEACHERS" | "PARENTS" | "PUBLIC", string> = {
  PRIVATE: "Riêng tư", SCHOOL: "Cả trường", TEACHERS: "Mọi giáo viên", PARENTS: "Phụ huynh", PUBLIC: "Công khai",
};
export const STATUS_LABELS: Record<GuideStatus, string> = {
  DRAFT: "Bản nháp", IN_REVIEW: "Đang chờ duyệt", PUBLISHED: "Đã xuất bản", APPROVED: "Đã được duyệt", REJECTED: "Cần sửa",
};

/** What a guide changes, step by step, for the reviewer: which of text, picture and video the author touched. */
export function changedParts(draft: GuideDraft): { step: number; parts: string[] }[] {
  return draft.steps.map((step) => ({
    step: step.step_index,
    parts: [
      ...(step.texts && Object.keys(step.texts).length ? ["chữ"] : []),
      ...(step.photo ? [isWholeDrawing(step.photo.photo_id) ? "vòng khoanh trên hình gốc" : "khoanh, phóng to"] : []),
      ...(step.closeup ? ["ảnh nhìn gần"] : []),
      ...(step.videos && step.videos.length ? ["video"] : []),
    ],
  })).filter((item) => item.parts.length);
}

export const errorsOf = (checks: Check[]) => checks.filter((check) => check.level === "error");

/** The first zoom, then each told part, as the child meets them; the review screen plays this order. */
export function tourOrder(focus: Box | null | undefined, stops: { label: string }[]): { kind: "zoom" | "stop"; label?: string }[] {
  return [...(focus ? [{ kind: "zoom" as const }] : []), ...stops.map((stop) => ({ kind: "stop" as const, label: stop.label }))];
}
