import { describe, expect, it } from 'vitest';
import type { GuidePhotoMarkV1 } from '../src/parent/domain/svgGuide';
import { RING_COLORS, aroundBox, cameraView, labelsOf, ringColor, visibleMarks } from '../src/parent/domain/ringStyle';

const mark = (label: string, x: number, extra: Partial<GuidePhotoMarkV1> = {}): GuidePhotoMarkV1 => ({ label, note: '', x, y: 0.2, w: 0.2, h: 0.2, ...extra });
const marks = [mark('Tai', 0.1), mark('Tai', 0.6), mark('Mắt', 0.3), mark('Mũi', 0.4, { color: 'red' })];

// The same cases run in the web preview (guideRings.test.ts): they are the contract between preview and child.
describe('ring rules shared by the preview and the child popup', () => {
  it('gives parts that share a label one colour and the next part the next colour', () => {
    expect(labelsOf(marks)).toEqual(['Tai', 'Mắt', 'Mũi']);
    expect(ringColor(marks[0], marks)).toBe(RING_COLORS.orange);
    expect(ringColor(marks[1], marks)).toBe(RING_COLORS.orange);
    expect(ringColor(marks[2], marks)).toBe(RING_COLORS.blue);
  });
  it('takes the colour a teacher chose over the colour of the place', () => {
    expect(ringColor(marks[3], marks)).toBe(RING_COLORS.red);
  });
  it('shows every ring before the voice, only the told part during it, and none after', () => {
    expect(visibleMarks(marks, null, false)).toHaveLength(4);
    expect(visibleMarks(marks, 'Tai', false).map((m) => m.x)).toEqual([0.1, 0.6]);
    expect(visibleMarks(marks, 'Mắt', false)).toHaveLength(1);
    expect(visibleMarks(marks, null, true)).toEqual([]);
  });
  it('looks at the whole picture when several parts will be told, then at the part being told', () => {
    expect(cameraView(marks, null, null)).toEqual({ x: 0, y: 0, w: 1, h: 1 });
    const eye = cameraView(marks, null, 'Mắt');
    expect(eye.w).toBeCloseTo(0.3); expect(eye.x).toBeCloseTo(0.25);
    expect(cameraView([marks[2]], { x: 0.1, y: 0.1, w: 0.5, h: 0.5 }, null)).toEqual({ x: 0.1, y: 0.1, w: 0.5, h: 0.5 });
  });
  it('keeps the box around a part inside the picture', () => {
    const box = aroundBox([mark('Tai', 0.85)]);
    expect(box.x + box.w).toBeLessThanOrEqual(1.0000001);
    expect(box.w).toBeGreaterThanOrEqual(0.28);
  });
});
