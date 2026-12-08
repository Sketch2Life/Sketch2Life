import { listSvgCatalogAssets, type SvgCatalogAssetResponseV1 } from "../../../shared/api/teacherSvgCatalogApi";

/** Lower case, no Vietnamese tone or letter marks, single spaces: for comparing names only. */
export function foldVietnamese(value: string): string {
  return value
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/đ/g, "d")
    .replace(/Đ/g, "D")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
}

/** 0 when the drawing does not fit the words; a larger number is a closer fit. */
export function scoreSvgAsset(asset: Pick<SvgCatalogAssetResponseV1, "title_vi" | "topic_key" | "readiness">, words: string): number {
  const wanted = foldVietnamese(words);
  if (!wanted) return 0;
  const title = foldVietnamese(asset.title_vi);
  const topic = foldVietnamese(asset.topic_key);
  const wantedWords = wanted.split(" ");
  const hasAll = (text: string) => {
    const parts = new Set(text.split(" "));
    return wantedWords.every((word) => parts.has(word));
  };
  let score = 0;
  if (title === wanted || topic === wanted) score = 100;
  else if (hasAll(title)) score = 70;
  else if (hasAll(topic)) score = 60;
  else if (wanted.split(" ").length > 1 && (` ${wanted} `).includes(` ${title} `) && title) score = 50;
  if (score && asset.readiness === "STROKE_READY") score += 5;
  return score;
}

const MAX_SUBJECT_QUERIES = 5;

/**
 * Search phrases for a lesson, most specific first: the drawing subject, the subject without its
 * first word, shorter forms of both (extra words dropped from the end), then the topic.
 */
export function lessonSvgQueries(subject: string, topic: string): string[] {
  const seen = new Set<string>();
  const queries: string[] = [];
  const add = (value: string) => {
    const text = value.trim().replace(/\s+/g, " ");
    const key = foldVietnamese(text);
    if (text.length < 2 || text.length > 100 || !key || seen.has(key)) return;
    seen.add(key);
    queries.push(text);
  };
  add(subject);
  // "Con cá vàng" also tries "cá vàng": the catalog often names the thing without its classifier.
  const subjectWords = subject.trim().split(/\s+/).filter(Boolean);
  const tailWords = subjectWords.slice(1);
  if (tailWords.length) add(tailWords.join(" "));
  // "Con bướm vàng" also tries "con bướm", then "bướm": a describing word at the end is dropped.
  for (let count = subjectWords.length - 1; count >= 2; count -= 1) add(subjectWords.slice(0, count).join(" "));
  for (let count = tailWords.length - 1; count >= 1; count -= 1) add(tailWords.slice(0, count).join(" "));
  queries.length = Math.min(queries.length, MAX_SUBJECT_QUERIES);
  add(topic);
  return queries;
}

/**
 * The approved catalog drawing that best fits a lesson, or null when none fits. Only whole-word
 * matches count, so a short word does not pull in an unrelated drawing.
 */
export async function findLessonSvg(
  organizationId: string,
  subject: string,
  topic: string,
  signal?: AbortSignal,
): Promise<SvgCatalogAssetResponseV1 | null> {
  for (const query of lessonSvgQueries(subject, topic)) {
    const page = await listSvgCatalogAssets(organizationId, { query, reviewState: "APPROVED", limit: 25, signal });
    let best: SvgCatalogAssetResponseV1 | null = null;
    let bestScore = 0;
    for (const asset of page.items) {
      const score = scoreSvgAsset(asset, query);
      if (score > bestScore) { best = asset; bestScore = score; }
    }
    if (best) return best;
  }
  return null;
}
