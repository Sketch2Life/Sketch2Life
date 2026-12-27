import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { readRunContents, runCardCopy, runContentFromDetail, runContentKey, type RunContent } from '../../../src/parent/application/parentRunContent';
import type { ParentActivityV1, ParentStoryRunSummary, ParentStoryRunV1 } from '../../../src/parent/domain/types';

const summary = (id: string, overrides: Partial<ParentStoryRunSummary> = {}): ParentStoryRunSummary => ({
  run_id: id, parent_profile_id: 'p', run_state: 'COMPLETED', revision: 1, deleting: false,
  can_cancel: false, can_delete: true, created_at: '2026-11-27T08:00:00Z', updated_at: '2026-11-27T08:00:00Z',
  ...overrides,
});
const activity = (title: string) => ({ title, objective: 'o' }) as ParentActivityV1;
const story = (title: string) => ({ title }) as NonNullable<ParentStoryRunV1['story']>;
const detail = (id: string, overrides: Partial<ParentStoryRunV1> = {}) => ({
  run_id: id, story: story('Hươu Nâu và Cánh Đồng'), subject_label: 'con hươu',
  main_activity: { state: 'SELECTED', selected: activity('Đếm lá trong vườn'), selected_at: null },
  ...overrides,
}) as ParentStoryRunV1;

describe('FEAT-105 what a past session was about', () => {
  it('takes the chosen activity, falling back to the one marked main after the video', () => {
    expect(runContentFromDetail(detail('a')).activity?.title).toBe('Đếm lá trong vườn');
    const afterVideo = detail('a', {
      main_activity: null,
      post_video_activities: [
        { ...activity('Vẽ thêm'), is_main: false },
        { ...activity('Kể lại truyện'), is_main: true },
      ],
    });
    expect(runContentFromDetail(afterVideo).activity?.title).toBe('Kể lại truyện');
    expect(runContentFromDetail(detail('a', { main_activity: null, post_video_activities: null })).activity).toBeNull();
  });

  it('names a card by its activity, then its story, then its drawing, then its date', () => {
    const run = summary('a');
    expect(runCardCopy(run, runContentFromDetail(detail('a')))).toEqual({
      title: 'Đếm lá trong vườn', about: 'Truyện: Hươu Nâu và Cánh Đồng', date: 'Buổi ngày 27/11/2026',
    });
    expect(runCardCopy(run, runContentFromDetail(detail('a', { main_activity: null })))).toEqual({
      title: 'Hươu Nâu và Cánh Đồng', about: 'Chưa chọn hoạt động', date: 'Buổi ngày 27/11/2026',
    });
    expect(runCardCopy(run, runContentFromDetail(detail('a', { main_activity: null, story: null })))).toEqual({
      title: 'con hươu', about: 'Chưa chọn hoạt động', date: 'Buổi ngày 27/11/2026',
    });
    expect(runCardCopy(run, undefined)).toEqual({ title: 'Buổi ngày 27/11/2026', about: null, date: null });
    expect(runCardCopy(run, null)).toEqual({ title: 'Buổi ngày 27/11/2026', about: null, date: null });
  });

  it('reads each listed run once, three at a time, and skips one that is being deleted', async () => {
    const runs = ['a', 'b', 'c', 'd', 'e'].map((id) => summary(id));
    runs.push(summary('gone', { deleting: true }));
    let open = 0;
    let most = 0;
    const asked: string[] = [];
    const found = new Map<string, RunContent | null>();
    await readRunContents(runs, async (id) => {
      asked.push(id);
      most = Math.max(most, ++open);
      await Promise.resolve();
      open -= 1;
      return detail(id);
    }, (key, content) => { found.set(key, content); });
    expect([...asked].sort()).toEqual(['a', 'b', 'c', 'd', 'e']);
    expect(most).toBe(3);
    expect(found.get(runContentKey(runs[0]!))?.story?.title).toBe('Hươu Nâu và Cánh Đồng');
    expect(found.size).toBe(5);
  });

  it('marks a run it could not read, or that answered as another run, and carries on', async () => {
    const found = new Map<string, RunContent | null>();
    await readRunContents([summary('bad'), summary('other'), summary('ok')], async (id) => {
      if (id === 'bad') throw new Error('offline');
      return detail(id === 'other' ? 'someone-else' : id);
    }, (key, content) => { found.set(key, content); }, 1);
    expect(found.get('bad:1')).toBeNull();
    expect(found.get('other:1')).toBeNull();
    expect(found.get('ok:1')?.subject).toBe('con hươu');
  });
});

describe('FEAT-105 history screen', () => {
  const source = (path: string) => readFileSync(`src/parent/presentation/${path}`, 'utf8');

  it('offers the details of a session, with cancel and delete inside them', () => {
    const screen = source('screens/StoryHistoryScreen.tsx');
    expect(screen).toContain('label="Chi tiết"');
    expect(screen).toContain('title="Chi tiết buổi học"');
    expect(screen).toContain('onBack={() => setOpenId(null)}');
    const details = screen.slice(screen.indexOf('function RunDetail('));
    expect(details).toContain('Lưu ý an toàn');
    expect(details).toContain('label="Hủy buổi đang mở"');
    expect(details).toContain('label="Yêu cầu xóa buổi"');
    expect(screen.slice(0, screen.indexOf('function RunDetail('))).not.toContain('<ConfirmButton');
  });

  it('keeps what it read in memory only, for the signed-in account', () => {
    const hook = source('navigation/useRunContents.ts');
    expect(hook).toContain('store.owner === owner');
    expect(hook).not.toMatch(/AsyncStorage|SecureStore|FileSystem/);
    const app = source('ParentExpoApp.tsx');
    expect(app).toContain("useRunContents(application, platform.runs, parent.step === 'history' || parent.step === 'home', accountSubject)");
  });
});
