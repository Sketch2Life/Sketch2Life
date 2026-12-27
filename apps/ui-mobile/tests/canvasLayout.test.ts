import { describe, expect, it } from 'vitest';
import {
  arrowHead, canvasFontFamily, elementFrame, fitCanvas, landscapeSize, readableElements, safeVideoUrl, scaledInnerBox, starPoints,
} from '../src/parent/domain/canvasLayout';
import { isCanvasBlock, readLessonBlockSlides, type CanvasBlock } from '../src/parent/domain/lessonBlocks';

const text = (over: Record<string, unknown> = {}) => ({
  id: 't1', type: 'TEXT', x: 10, y: 20, w: 300, h: 80, rotation: 0, text: 'Xin chào', font: 'SANS', font_size: 40,
  bold: false, italic: false, align: 'left', color: '#112233', ...over,
});

const canvas = (elements: unknown) => ({ type: 'CANVAS', background: '#FFFFFF', elements }) as unknown as CanvasBlock;

describe('fitCanvas (FEAT-120)', () => {
  it('fills a landscape 16:9 container', () => {
    expect(fitCanvas({ w: 640, h: 360 })).toEqual({ scale: 0.5, offsetX: 0, offsetY: 0 });
  });
  it('letterboxes a portrait container', () => {
    const fit = fitCanvas({ w: 360, h: 800 });
    expect(fit.scale).toBeCloseTo(360 / 1280, 6);
    expect(fit.offsetX).toBeCloseTo(0, 6);
    expect(fit.offsetY).toBeCloseTo((800 - 720 * fit.scale) / 2, 6);
  });
  it('pillarboxes a very wide container', () => {
    const fit = fitCanvas({ w: 2000, h: 360 });
    expect(fit.scale).toBeCloseTo(0.5, 6);
    expect(fit.offsetX).toBeCloseTo((2000 - 640) / 2, 6);
    expect(fit.offsetY).toBeCloseTo(0, 6);
  });
  it('never returns a zero or non-finite scale', () => {
    for (const size of [{ w: 0, h: 0 }, { w: NaN, h: 100 }, { w: -5, h: Infinity }]) {
      const fit = fitCanvas(size as { w: number; h: number });
      expect(Number.isFinite(fit.scale) && fit.scale > 0).toBe(true);
      expect(Number.isFinite(fit.offsetX) && Number.isFinite(fit.offsetY)).toBe(true);
    }
  });
});

describe('landscapeSize: the card turned sideways', () => {
  it('turns a portrait screen 90 degrees and keeps the card inside it', () => {
    const screen = { width: 360, height: 800 };
    const box = landscapeSize(screen);
    expect(box.rotate).toBe(90);
    expect(box.frame).toEqual({ width: 800, height: 360, left: (360 - 800) / 2, top: (800 - 360) / 2 });
    // After the turn the frame is 360 wide and 800 high, exactly the screen.
    expect(box.frame.height).toBeLessThanOrEqual(screen.width);
    expect(box.frame.width).toBeLessThanOrEqual(screen.height);
    expect(box.card.width / box.card.height).toBeCloseTo(16 / 9, 6);
    expect(box.card.width).toBeLessThanOrEqual(box.frame.width);
    expect(box.card.height).toBeLessThan(box.frame.height); // room left for the close button
  });
  it('uses the long edge when the screen is tall enough', () => {
    const box = landscapeSize({ width: 300, height: 1000 });
    // 300 - 56 reserved for the button = 244 high card at most -> 433 wide, below the 1000 long edge.
    expect(box.card.height).toBeLessThanOrEqual(300 - 56);
    expect(box.card.width).toBeLessThanOrEqual(1000);
  });
  it('does not turn a screen that is already wide', () => {
    const box = landscapeSize({ width: 800, height: 360 });
    expect(box.rotate).toBe(0);
    expect(box.frame).toEqual({ width: 800, height: 360, left: 0, top: 0 });
    expect(box.card.height).toBeLessThanOrEqual(360);
  });
  it('survives a zero screen', () => {
    const box = landscapeSize({ width: 0, height: 0 });
    expect(Number.isFinite(box.card.width) && Number.isFinite(box.frame.left)).toBe(true);
  });
});

describe('element geometry', () => {
  it('scales the frame of an element and offsets it by the letterbox', () => {
    const fit = { scale: 0.5, offsetX: 4, offsetY: 6 };
    expect(elementFrame({ x: 10, y: 20, w: 300, h: 80 }, fit)).toEqual({ left: 9, top: 16, width: 150, height: 40 });
  });
  it('never gives an element a zero size', () => {
    const frame = elementFrame({ x: 0, y: 0, w: 0, h: -4 }, { scale: 0.5, offsetX: 0, offsetY: 0 });
    expect(frame.width).toBeGreaterThan(0);
    expect(frame.height).toBeGreaterThan(0);
  });
  it('keeps a scaled widget box centred on its own box', () => {
    const inner = scaledInnerBox(600, 400, 0.5);
    expect(inner).toEqual({ left: -150, top: -100, width: 600, height: 400, scale: 0.5 });
    // centre of the inner box = centre of the 300 x 200 outer box
    expect(inner.left + inner.width / 2).toBe(150);
    expect(inner.top + inner.height / 2).toBe(100);
  });
  it('draws a star with the web radii: outer min(w,h)/2, inner half', () => {
    const points = starPoints(100, 80).split(' ').map((pair) => pair.split(',').map(Number) as [number, number]);
    expect(points).toHaveLength(10);
    const radii = points.map(([x, y]) => Math.hypot(x - 50, y - 40));
    expect(radii[0]).toBeCloseTo(40, 2);
    expect(radii[1]).toBeCloseTo(20, 2);
    expect(points[0][0]).toBeCloseTo(50, 2); // first point straight up
    expect(points[0][1]).toBeCloseTo(0, 2);
  });
  it('puts the arrow head at the right end with the web pointer size', () => {
    expect(arrowHead(200, 60, 2)).toBe('200,30 190,25 190,35');
    expect(arrowHead(200, 60, 10)).toBe('200,30 170,15 170,45');
  });
});

describe('fonts and links', () => {
  it('maps the three fonts to native families on both systems', () => {
    expect(canvasFontFamily('SERIF', 'android')).toBe('serif');
    expect(canvasFontFamily('SERIF', 'ios')).toBe('Georgia');
    expect(canvasFontFamily('ROUNDED', 'ios')).toBe('Arial Rounded MT Bold');
    expect(canvasFontFamily('SANS', 'android')).toBe('sans-serif');
    expect(canvasFontFamily('NOPE' as 'SANS', 'android')).toBe('sans-serif');
  });
  it('opens only the normalised embed hosts the server stores', () => {
    expect(safeVideoUrl('https://www.youtube-nocookie.com/embed/abcdefghijk')).toBe('https://www.youtube-nocookie.com/embed/abcdefghijk');
    expect(safeVideoUrl('https://player.vimeo.com/video/123456')).toBe('https://player.vimeo.com/video/123456');
    for (const bad of [
      'http://www.youtube-nocookie.com/embed/abcdefghijk', 'https://evil.example/embed/abcdefghijk',
      'https://www.youtube-nocookie.com.evil.example/embed/abcdefghijk', 'https://www.youtube-nocookie.com@evil.example/embed/abcdefghijk',
      'https://www.youtube-nocookie.com/embed/abcdefghijk?x=1', 'https://player.vimeo.com/video/12ab', 'javascript:alert(1)', '', 42, null,
    ]) expect(safeVideoUrl(bad as string)).toBeNull();
  });
});

describe('malformed canvas data', () => {
  it('keeps only well-formed elements, in order, at most 60', () => {
    const good = text();
    const many = Array.from({ length: 70 }, (_, i) => text({ id: `e${i}` }));
    expect(readableElements(canvas([good, { type: 'HOLOGRAM', id: 'x' }, text({ id: 'n', x: NaN }), null])).map((el) => el.id)).toEqual(['t1']);
    expect(readableElements(canvas(many)).length).toBe(60);
  });
  it('skips a widget with no payload and tolerates a missing alt_text', () => {
    const widget = { id: 'w', type: 'WIDGET', x: 0, y: 0, w: 100, h: 100, rotation: 0 };
    const image = { id: 'i', type: 'IMAGE', x: 0, y: 0, w: 100, h: 100, rotation: 0, photo_id: 'p1' };
    const read = readableElements(canvas([widget, image]));
    expect(read.map((el) => el.id)).toEqual(['i']);
  });
  it('survives a canvas whose elements are not a list', () => {
    expect(readableElements(canvas('x'))).toEqual([]);
  });
  it('reads a FREE slide from the server and drops its broken elements', () => {
    const read = readLessonBlockSlides({
      contract: 'ParentLessonSlidesV1', lesson_id: 'l', slides: [{
        title: 'Tự do', layout: 'FREE',
        blocks: [{ type: 'CANVAS', background: '#FFFFFF', elements: [text(), { type: 'X' }] }],
      }],
    });
    expect(read?.slides[0].layout).toBe('FREE');
    const block = read!.slides[0].blocks[0];
    expect(isCanvasBlock(block)).toBe(true);
    expect(isCanvasBlock(block) && block.elements.map((el) => el.id)).toEqual(['t1']);
  });
  it('drops a CANVAS block that has no element list', () => {
    const read = readLessonBlockSlides({ contract: 'ParentLessonSlidesV1', lesson_id: 'l', slides: [{ title: 't', layout: 'FREE', blocks: [{ type: 'CANVAS' }] }] });
    expect(read?.slides[0].blocks).toEqual([]);
  });
});
