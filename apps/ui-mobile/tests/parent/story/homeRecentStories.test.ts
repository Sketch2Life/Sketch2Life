import { describe, expect, it } from 'vitest';
import type { ParentStoryRunV1 } from '../../../src/parent/domain/types';
import { recentPlayableStories } from '../../../src/parent/application/homeRecentStories';

function run(id: string, profile: string, date: string, playback: 'AVAILABLE' | 'HIDDEN' | 'UNAVAILABLE', state = 'COMPLETED'): ParentStoryRunV1 {
  return { run_id: id, parent_profile_id: profile, created_at: date, run_state: state, video: { playback: { state: playback } } } as ParentStoryRunV1;
}

describe('home recent stories', () => {
  it('shows at most two recent completed, playable stories for the selected child', () => {
    const found = recentPlayableStories([
      run('old', 'a', '2026-01-01', 'AVAILABLE'),
      run('hidden', 'a', '2026-04-01', 'HIDDEN'),
      run('other child', 'b', '2026-05-01', 'AVAILABLE'),
      run('incomplete', 'a', '2026-06-01', 'AVAILABLE', 'VIDEO_READY'),
      run('latest', 'a', '2026-03-01', 'AVAILABLE'),
      run('middle', 'a', '2026-02-01', 'AVAILABLE'),
    ], 'a');
    expect(found.map((item) => item.run_id)).toEqual(['latest', 'middle']);
  });
});
