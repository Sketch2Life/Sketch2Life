import type { ParentStoryRunV1 } from '../domain/types';

/** Only confirmed playable runs belonging to the chosen child may appear on the home screen. */
export function recentPlayableStories(runs: readonly ParentStoryRunV1[], profileId: string): ParentStoryRunV1[] {
  return runs
    .filter((run) => run.parent_profile_id === profileId && run.run_state === 'COMPLETED' && run.video?.playback.state === 'AVAILABLE')
    .sort((left, right) => Date.parse(right.created_at) - Date.parse(left.created_at))
    .slice(0, 2);
}
