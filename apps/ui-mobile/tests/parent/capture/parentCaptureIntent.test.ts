import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';

describe('Parent learning path capture intent', () => {
  it('clears a pending camera/gallery shortcut before Topic or Lesson flow begins', () => {
    const source = readFileSync(new URL('../../../src/parent/presentation/ParentExpoApp.tsx', import.meta.url), 'utf8');
    const entryRoute = source.slice(source.indexOf("if (step === 'entry')"), source.indexOf("if (step === 'topic')"));

    expect(entryRoute).toContain('clearPendingCaptureIntent(); void parent.beginTopicPath();');
    expect(entryRoute).toContain('clearPendingCaptureIntent(); parent.beginLessonPath();');
    expect(source).toContain("function startCaptureFlow(source: 'camera' | 'gallery' | null");
    expect(source).toContain('setPendingCaptureSource(source);');
  });

  it('clears an idea from the previous run when beginning a new topic path', () => {
    const source = readFileSync(new URL('../../../src/parent/presentation/navigation/useParentController.ts', import.meta.url), 'utf8');
    const beginTopicPath = source.slice(source.indexOf('async function beginTopicPath()'), source.indexOf('async function loadTopicSuggestionSet('));

    expect(beginTopicPath).toContain("setIdea('');");
  });
});

describe('Parent run entry after the learning path', () => {
  const source = readFileSync(new URL('../../../src/parent/presentation/navigation/useParentController.ts', import.meta.url), 'utf8');
  const between = (from: string, to: string): string => source.slice(source.indexOf(from), source.indexOf(to));

  it('drops the pinned path lesson and its drawing guide when a topic path begins', () => {
    const topicPath = between('async function beginTopicPath()', 'async function loadTopicSuggestionSet(');

    for (const reset of ['setPathLesson(null);', 'setLesson(null);', 'setGuideDraft(null);', "setGuideBase64('');", "setGuideError('');"]) {
      expect(topicPath).toContain(reset);
    }
  });

  it('offers to cancel an open run whose child has left the preschool ages', () => {
    const offer = between('function offerCancelOfUnresumableRun(', 'async function cancelUnresumableRun(');
    const cancel = between('async function cancelUnresumableRun(', 'async function resumeActiveRun()');
    const resume = between('async function resumeActiveRun()', 'resumedProfile.current = selected;');
    const sibling = between('async function continueWithProfile(', 'async function beginTopicPath()');

    expect(offer).toContain("eligibility !== 'outside-preschool' && eligibility !== 'legacy-read-only'");
    expect(offer).toContain("text: 'Hủy buổi học'");
    expect(cancel).toContain('application.platform.cancelRunV1(runId, latest.run_revision');
    expect(resume).toContain('offerCancelOfUnresumableRun(run.run_id, selected);');
    expect(sibling).toContain('offerCancelOfUnresumableRun(preflight.activeRun.run_id, owner);');
  });
});
