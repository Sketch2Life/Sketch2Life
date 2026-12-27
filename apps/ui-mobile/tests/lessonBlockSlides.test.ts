import { describe, expect, it } from 'vitest';
import { readLessonBlockSlides } from '../src/parent/domain/lessonBlocks';

const ok = {
  contract: 'ParentLessonSlidesV1',
  lesson_id: 'les-1',
  subject_id: 'cat',
  slides: [
    { title: 'Bài vẽ', layout: 'TITLE', blocks: [{ type: 'BULLETS', items: ['a'] }] },
    { title: 'Cùng vẽ', layout: 'DRAW_STEPS', blocks: [{ type: 'DRAW_STEPS', steps: [{ text: 'Vẽ thân', strokes: [[[1, 2], [3, 4]]] }] }] },
  ],
};

describe('lesson block slides (FEAT-118)', () => {
  it('reads the server answer', () => {
    const read = readLessonBlockSlides(ok);
    expect(read?.subjectId).toBe('cat');
    expect(read?.slides.map((slide) => slide.layout)).toEqual(['TITLE', 'DRAW_STEPS']);
  });

  it('skips a block it does not know and falls back to the plain layout', () => {
    const read = readLessonBlockSlides({ ...ok, slides: [{ title: 'x', layout: 'NEW_LAYOUT', blocks: [{ type: 'HOLOGRAM' }, { type: 'TEXT', text: 'hi' }] }] });
    expect(read?.slides[0].layout).toBe('TEXT');
    expect(read?.slides[0].blocks).toEqual([{ type: 'TEXT', text: 'hi' }]);
  });

  it('refuses an answer that is not a lesson slide set', () => {
    expect(readLessonBlockSlides(null)).toBeNull();
    expect(readLessonBlockSlides({ ...ok, contract: 'Other' })).toBeNull();
    expect(readLessonBlockSlides({ ...ok, slides: [] })).toBeNull();
    expect(readLessonBlockSlides({ ...ok, slides: [{ layout: 'TEXT', blocks: [] }] })).toBeNull();
  });
});
