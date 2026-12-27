// FEAT-105: what a listed session was about. The history list itself carries no content (FEAT-081 C3b),
// so the app reads each run's detail and keeps the result in memory only.
import type { ParentActivityV1, ParentStoryDisplayV1, ParentStoryRunSummary, ParentStoryRunV1 } from '../domain/types';
import { runHistoryDateLabel } from './parentRunHistory';

export type RunContent = {
  activity: ParentActivityV1 | null;
  story: ParentStoryDisplayV1 | null;
  subject: string | null;
  storyRevisionId?: string | null;
};

export type RunCardCopy = { title: string; about: string | null; date: string | null };

export function runContentFromDetail(run: ParentStoryRunV1): RunContent {
  const activity = run.main_activity?.selected
    ?? run.post_video_activities?.find((item) => item.is_main)
    ?? null;
  return {
    activity,
    story: run.story ?? null,
    subject: run.subject_label?.trim() || null,
    storyRevisionId: run.story_revision_id ?? null,
  };
}

/** The activity names a session; without one, its story or drawing does, and the date is the last resort. */
export function runCardCopy(run: ParentStoryRunSummary, content: RunContent | null | undefined): RunCardCopy {
  const date = runHistoryDateLabel(run);
  const activity = content?.activity?.title.trim();
  const story = content?.story?.title.trim();
  const title = activity || story || content?.subject;
  if (!title) return { title: date, about: null, date: null };
  const about = activity ? (story ? `Truyện: ${story}` : null) : 'Chưa chọn hoạt động';
  return { title, about, date };
}

export function runContentKey(run: ParentStoryRunSummary): string {
  return `${run.run_id}:${run.revision}`;
}

/** Reads the listed runs a few at a time. One that cannot be read is reported as null and does not stop the rest. */
export async function readRunContents(
  runs: readonly ParentStoryRunSummary[],
  read: (runId: string) => Promise<ParentStoryRunV1>,
  onRead: (key: string, content: RunContent | null) => void,
  concurrency = 3,
): Promise<void> {
  const waiting = runs.filter((run) => !run.deleting);
  const worker = async (): Promise<void> => {
    for (let run = waiting.shift(); run; run = waiting.shift()) {
      let content: RunContent | null = null;
      try {
        const found = await read(run.run_id);
        if (found.run_id === run.run_id) content = runContentFromDetail(found);
      } catch {
        // The card keeps its date; the details view offers to try again.
      }
      onRead(runContentKey(run), content);
    }
  };
  await Promise.all(Array.from({ length: Math.min(concurrency, waiting.length) }, worker));
}
