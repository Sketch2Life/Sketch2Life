import { describe, expect, it } from 'vitest';
import { hasWrittenDrawingGuide } from '../../../src/parent/presentation/navigation/parentFlowV1';

const STEPS = '1. Vẽ thân.\n2. Vẽ đầu.\n3. Vẽ chân.\n4. Tô màu.';

describe('the written drawing guide screen', () => {
  it('opens for a lesson that has written steps', () => {
    expect(hasWrittenDrawingGuide(STEPS, false)).toBe(true);
  });

  it('is skipped when the lesson has no steps, so no empty warning screen is shown', () => {
    expect(hasWrittenDrawingGuide('', false)).toBe(false);
    expect(hasWrittenDrawingGuide(null, false)).toBe(false);
    expect(hasWrittenDrawingGuide(undefined, false)).toBe(false);
  });

  it('is skipped for a learning path lesson, which has its own picture guide', () => {
    expect(hasWrittenDrawingGuide(STEPS, true)).toBe(false);
  });
});
