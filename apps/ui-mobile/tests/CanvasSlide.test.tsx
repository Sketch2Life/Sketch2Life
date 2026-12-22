/**
 * FEAT-120 Task 14: the Parent app draws a free-form canvas slide. Real code under test: `CanvasSlide` and
 * `canvasLayout`. Replaced: React hooks (small test host), native primitives, `Linking`, the shared button.
 * Not covered: real rendering of react-native-svg, a device, the turn to landscape on a real screen.
 */
import React from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('react', async (importOriginal) => {
  const actual = await importOriginal<Record<string, unknown>>();
  const { hooks } = await import('./support/hookHost');
  const react = { ...(actual.default as object ?? actual), ...hooks };
  return { ...actual, ...hooks, default: react };
});
const opened: string[] = [];
vi.mock('react-native', () => ({
  View: 'View', Text: 'Text', Image: 'Image', TouchableOpacity: 'TouchableOpacity', Modal: 'Modal',
  StyleSheet: { create: <T,>(styles: T) => styles, flatten: (style: unknown) => style },
  Platform: { OS: 'android' },
  useWindowDimensions: () => ({ width: 360, height: 800 }),
  Linking: { openURL: async (url: string) => { opened.push(url); } },
}));
vi.mock('react-native-svg', () => ({
  default: 'Svg', Rect: 'Rect', Ellipse: 'Ellipse', Polygon: 'Polygon', Line: 'Line',
}));
vi.mock('../src/parent/presentation/components/ui', () => ({
  palette: { ink: '#281451', muted: '#70667C', line: '#EDE4F5', white: '#FFFFFF' },
  radius: { s: 12, m: 20, full: 999 },
  textSize: { body: 15, small: 13 },
  SecondaryButton: ({ label, onPress }: { label: string; onPress: () => void }) =>
    React.createElement('TouchableOpacity', { accessibilityLabel: label, onPress }, React.createElement('Text', null, label)),
}));

import { CanvasSlide } from '../src/parent/presentation/components/CanvasSlide';
import { readLessonBlockSlides, type CanvasBlock, type CanvasElement } from '../src/parent/domain/lessonBlocks';
import { createHost, type HostNode } from './support/hookHost';

const base = { x: 100, y: 50, w: 400, h: 100, rotation: 0 };
const TEXT = { ...base, id: 'a', type: 'TEXT', text: 'Con mèo', font: 'ROUNDED', font_size: 40, bold: true, italic: false, align: 'center', color: '#112233' } as CanvasElement;
const SHAPE = { ...base, id: 'b', type: 'SHAPE', shape: 'STAR', fill: '#FFC84D', stroke: 'none', stroke_width: 4, radius: 0, rotation: 30 } as CanvasElement;
const UPLOAD = { ...base, id: 'c', type: 'IMAGE', asset_ref: 'upl_123', alt_text: 'Mèo' } as CanvasElement;
const GUIDE = { ...base, id: 'd', type: 'IMAGE', photo_id: 'ph-1' } as CanvasElement;
const VIDEO = { ...base, id: 'e', type: 'VIDEO', url: 'https://www.youtube-nocookie.com/embed/abcdefghijk' } as CanvasElement;
const WIDGET = { ...base, id: 'f', type: 'WIDGET', block: { type: 'QUESTIONS', items: [{ text: 'Mèo kêu gì?' }] } } as CanvasElement;
const block = (...elements: CanvasElement[]): CanvasBlock => ({ type: 'CANVAS', background: '#FFFFFF', elements });
const tone = { accent: '#7435D5', tint: '#F4ECFD' };

function mount(canvas: CanvasBlock, extra: Record<string, unknown> = {}) {
  const photoSource = vi.fn(async (id: string) => ({ uri: `https://img/${id}`, headers: {} }));
  const host = createHost(() => <CanvasSlide block={canvas} photoSource={photoSource} tone={tone} renderWidget={(w) => <MockWidget type={w.type} />} {...extra} />);
  host.render();
  const card = host.nodes().find((n) => n.props.testID === 'canvas-card')!;
  (card.props.onLayout as (e: unknown) => void)({ nativeEvent: { layout: { width: 640, height: 360 } } });
  host.render();
  return { host, photoSource };
}
function MockWidget({ type }: { type: string }) { return <>{`widget:${type}`}</>; }
const byId = (host: ReturnType<typeof createHost>, id: string): HostNode => host.nodes().find((n) => n.props.testID === `canvas-el-${id}`)!;
const flat = (style: unknown): Record<string, unknown> =>
  Array.isArray(style) ? Object.assign({}, ...style.map(flat)) : ((style as Record<string, unknown>) ?? {});

beforeEach(() => { opened.length = 0; });

describe('CanvasSlide', () => {
  it('draws one view per element, in array order, at the scaled size', () => {
    const { host } = mount(block(TEXT, SHAPE, UPLOAD));
    const order = host.nodes().filter((n) => String(n.props.testID ?? '').startsWith('canvas-el-')).map((n) => n.props.testID);
    expect(order).toEqual(['canvas-el-a', 'canvas-el-b', 'canvas-el-c']);
    const frame = flat(byId(host, 'a').props.style);
    expect(frame).toMatchObject({ position: 'absolute', left: 50, top: 25, width: 200, height: 50 });
  });

  it('scales the font size and keeps the text style', () => {
    const { host } = mount(block(TEXT));
    const label = host.nodes().find((n) => n.type === 'Text' && host.textOf(n.children) === 'Con mèo')!;
    expect(flat(label.props.style)).toMatchObject({ fontSize: 20, color: '#112233', fontWeight: '700', textAlign: 'center', fontFamily: 'sans-serif-medium' });
  });

  it('sets the line height to 1.25 times the font size (same as the web editor) and lets text overflow its own box', () => {
    const { host } = mount(block(TEXT));
    const label = host.nodes().find((n) => n.type === 'Text' && host.textOf(n.children) === 'Con mèo')!;
    expect(flat(label.props.style)).toMatchObject({ fontSize: 20, lineHeight: 25 });
    expect(flat(byId(host, 'a').props.style).overflow).toBe('visible');
    expect(flat(host.nodes().find((n) => n.props.testID === 'canvas-card')!.props.style).overflow).toBe('hidden');
  });

  it('turns a rotated element about its own centre with the rotate transform', () => {
    const { host } = mount(block(SHAPE));
    expect(flat(byId(host, 'b').props.style).transform).toEqual([{ rotate: '30deg' }]);
  });

  it('draws shapes with the stage units in the view box so the stroke scales too', () => {
    const { host } = mount(block({ ...SHAPE, shape: 'RECT', stroke: '#000000', stroke_width: 8, radius: 12, rotation: 0 } as CanvasElement));
    const svg = host.nodes().find((n) => n.type === 'Svg')!;
    expect(svg.props.viewBox).toBe('0 0 400 100');
    expect(svg.props.width).toBe(200);
    const rect = host.nodes().find((n) => n.type === 'Rect')!;
    expect(rect.props).toMatchObject({ stroke: '#000000', strokeWidth: 8, rx: 12, fill: '#FFC84D' });
  });

  it('paints nothing for a "none" fill and stroke', () => {
    const { host } = mount(block({ ...SHAPE, shape: 'ELLIPSE', fill: 'none', stroke: 'none', rotation: 0 } as CanvasElement));
    const ellipse = host.nodes().find((n) => n.type === 'Ellipse')!;
    expect(ellipse.props).toMatchObject({ fill: 'none', strokeWidth: 0 });
  });

  it('shows a neutral tile for a teacher image that cannot be served yet', () => {
    const { host, photoSource } = mount(block(UPLOAD));
    expect(host.text()).toContain('Ảnh của giáo viên');
    expect(host.nodes().some((n) => n.type === 'Image')).toBe(false);
    expect(photoSource).not.toHaveBeenCalled();
  });

  it('loads a guide photo through photoSource', async () => {
    const { host, photoSource } = mount(block(GUIDE));
    await host.settle();
    expect(photoSource).toHaveBeenCalledWith('ph-1');
    const image = host.nodes().find((n) => n.type === 'Image')!;
    expect(image.props.source).toEqual({ uri: 'https://img/ph-1', headers: {} });
    expect(image.props.accessibilityLabel).toBe('');
  });

  it('opens a video link only on an allowed host', async () => {
    const { host } = mount(block(VIDEO));
    await host.press('Xem video');
    expect(opened).toEqual(['https://www.youtube-nocookie.com/embed/abcdefghijk']);
    opened.length = 0;
    const bad = mount(block({ ...VIDEO, url: 'https://evil.example/embed/abcdefghijk' } as CanvasElement));
    expect(bad.host.control('Xem video')).toBeUndefined();
    expect(bad.host.text()).toContain('Chưa mở được video');
    expect(opened).toEqual([]);
  });

  it('renders a widget through the given renderer and skips one with no payload', () => {
    const ok = mount(block(WIDGET));
    expect(ok.host.text()).toContain('widget:QUESTIONS');
    const broken = mount(block({ ...base, id: 'g', type: 'WIDGET' } as CanvasElement, TEXT));
    expect(byId(broken.host, 'g')).toBeUndefined();
    expect(byId(broken.host, 'a')).toBeDefined();
  });

  it('clips everything to the card', () => {
    const { host } = mount(block({ ...TEXT, x: 1200, y: 700 } as CanvasElement));
    const card = host.nodes().find((n) => n.props.testID === 'canvas-card')!;
    expect(flat(card.props.style)).toMatchObject({ overflow: 'hidden', backgroundColor: '#FFFFFF' });
  });

  it('does not crash on an empty canvas', () => {
    const { host } = mount(block());
    expect(host.nodes().some((n) => String(n.props.testID ?? '').startsWith('canvas-el-'))).toBe(false);
  });

  it('opens the sideways view with "Xoay ngang" and closes it with "Đóng"', async () => {
    const { host } = mount(block(TEXT));
    const modal = () => host.nodes().find((n) => n.type === 'Modal')!;
    expect(modal().props.visible).toBe(false);
    await host.press('Xoay ngang');
    expect(modal().props.visible).toBe(true);
    const frame = host.nodes().find((n) => n.props.testID === 'canvas-landscape-frame')!;
    expect(flat(frame.props.style).transform).toEqual([{ rotate: '90deg' }]);
    expect(flat(frame.props.style)).toMatchObject({ width: 800, height: 360 });
    expect(host.control('Đóng')?.props.accessibilityLabel).toBe('Đóng');
    await host.press('Đóng');
    expect(modal().props.visible).toBe(false);
  });
});

describe('CanvasSlide optional styling (FEAT-121)', () => {
  const label = (host: ReturnType<typeof createHost>, words = 'CON MÈO') => host.nodes().find((n) => n.type === 'Text' && host.textOf(n.children) === words)!;

  it('draws the text options, scaled with the card', () => {
    const { host } = mount(block({ ...TEXT, underline: true, strike: true, uppercase: true, letter_spacing: 4, line_height: 2, effect: 'SHADOW', opacity: 0.5 } as CanvasElement));
    expect(flat(label(host).props.style)).toMatchObject({
      textDecorationLine: 'underline line-through', letterSpacing: 2, lineHeight: 40,
      textShadowColor: '#000000', textShadowOffset: { width: 0, height: 2 }, textShadowRadius: 4,
    });
    expect(flat(byId(host, 'a').props.style).opacity).toBe(0.5);
    const highlight = mount(block({ ...TEXT, effect: 'HIGHLIGHT' } as CanvasElement));
    expect(flat(label(highlight.host, 'Con mèo').props.style).backgroundColor).toBe('#FEF08A');
  });

  it('crops, mirrors, rounds and frames a picture', async () => {
    const { host } = mount(block({ ...GUIDE, crop: { x: 0.25, y: 0, w: 0.5, h: 1 }, flip_x: true, radius: 20, stroke: '#FF0000', stroke_width: 4 } as CanvasElement));
    await host.settle();
    const image = host.nodes().find((n) => n.type === 'Image')!;
    expect(flat(image.props.style)).toMatchObject({ width: '200%', height: '100%', left: '-50%', top: '0%' });
    expect(flat(host.nodes().find((n) => n.props.testID === 'canvas-picture-d')!.props.style)).toMatchObject({ borderRadius: 10, borderWidth: 2, borderColor: '#FF0000', overflow: 'hidden' });
    expect(host.nodes().some((n) => JSON.stringify(flat(n.props.style).transform) === '[{"scaleX":-1},{"scaleY":1}]')).toBe(true);
  });

  it('reads nulls and wrong values as unset and keeps the element', () => {
    const read = readLessonBlockSlides({ contract: 'ParentLessonSlidesV1', lesson_id: 'l', slides: [{ title: 't', layout: 'FREE', blocks: [block(
      { ...TEXT, opacity: null, underline: 'yes', letter_spacing: 99, line_height: null, effect: 'GLOW', font_family: null } as unknown as CanvasElement,
      { ...GUIDE, crop: { x: 0.9, y: 0, w: 0.5, h: 1 }, flip_x: null, radius: -1, stroke: 'red' } as unknown as CanvasElement,
    )] }] })!;
    const elements = (read.slides[0]!.blocks[0] as CanvasBlock).elements;
    expect(elements).toEqual([TEXT, GUIDE]);
  });
});
