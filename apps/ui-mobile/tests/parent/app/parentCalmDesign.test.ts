import { readdirSync, readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';

/** FEAT-102: the acceptance checks of the calm parent design that source text can answer. */

const presentation = new URL('../../../src/parent/presentation/', import.meta.url);

/** The visual preview harness is a development page behind a flag, not a screen a parent sees. */
const files = readdirSync(presentation, { recursive: true, encoding: 'utf8' })
  .map((name) => name.replaceAll('\\', '/'))
  .filter((name) => name.endsWith('.tsx') && name !== 'ParentVisualPreviewHarness.tsx')
  .map((name) => ({ name, source: readFileSync(new URL(name, presentation), 'utf8') }));

const screens = files.filter((file) => file.name.startsWith('screens/'));
const source = (name: string): string => files.find((file) => file.name === name)!.source;

function found(pattern: RegExp, within = files): string[] {
  return within.flatMap((file) => Array.from(file.source.matchAll(pattern), (match) => `${file.name}: ${match[0]}`));
}

describe('FEAT-102 calm parent design', () => {
  it('covers the parent screens', () => {
    expect(screens.length).toBeGreaterThan(25);
  });

  it('has no colour of the retired brown crayon set', () => {
    const retired = /#(342E28|5B5148|493A2F|9B5A19|FFF8EA|FFFEF8|FFF0B8|5A4100|5B211A|702F2A|F0EBE1|EAE4D9|4D473F|DDF1D8|234D2A|F7D7CF|DDEBFA|1F5D8F|254B69|E9DEF7)\b/gi;
    expect(found(retired)).toEqual([]);
    expect(found(/palette\.(outline|crayonMarker|butter|mint|lilac)\b|crayon[A-Z]\w*/g)).toEqual([]);
  });

  it('rounds corners with 12, 20 or a full circle only', () => {
    const other = /\bborder(?:Top|Bottom)?(?:Left|Right|Start|End)?Radius:\s*(?!(?:0|12|20|999)\b|radius\.)[\w.]+(?:\s*\/\s*\d+)?/g;
    // The corner a teacher gives a picture on a slide is content (FEAT-121), not a corner of the app.
    expect(found(other).filter((hit) => !/CanvasSlide\.tsx: borderRadius: el\.radius$/.test(hit))).toEqual([]);
  });

  it('sets no text under 13, except the bottom bar labels at 12', () => {
    const small = files.flatMap((file) => Array.from(file.source.matchAll(/fontSize:\s*([\d.]+)/g), (match) => ({
      where: file.name, size: Number(match[1]),
    })));
    expect(small.filter((text) => text.size < 13)).toEqual([{ where: 'screens/ParentBottomBar.tsx', size: 12 }]);
  });

  it('puts no sentence under a screen title and no step pill beside it', () => {
    expect(source('components/ui.tsx')).not.toContain('subtitle');
    expect(found(/<ScreenFrame[^>]*\s(?:subtitle|step)=/g)).toEqual([]);
    expect(found(/stepLabel/g)).toEqual([]);
  });

  it('writes no label in all capitals', () => {
    const capitals = found(/(?<![\p{L}_])\p{Lu}{2,}(?: \p{Lu}{1,})+(?![\p{L}_])/gu);
    // A licence name is written the way its owner writes it.
    expect(capitals.filter((hit) => !hit.endsWith(': CC BY'))).toEqual([]);
    expect(found(/textTransform:\s*'uppercase'/g)).toEqual([]);
  });

  it('shows a parent no version hash or internal id', () => {
    expect(found(/SHA-256|Mã bản/g)).toEqual([]);
  });

  it('draws one line through the four real steps', () => {
    const shared = source('components/ui.tsx');
    expect(shared).toContain("const flowStages = ['Tranh', 'Nhân vật', 'Truyện', 'Video'] as const;");
    expect(shared).toContain('export function StepPath');
    expect(source('screens/CaptureScreen.tsx')).toContain('stage={0}');
    expect(source('screens/UnderstandingScreen.tsx')).toContain('stage={1}');
    expect(source('screens/StoryScreen.tsx')).toContain('stage={2}');
    expect(source('screens/VideoScreen.tsx')).toContain('stage={3}');
  });

  it('names the tabs as the mockup does and keeps the camera button readable to a screen reader', () => {
    const bar = source('screens/ParentBottomBar.tsx');
    expect(bar).toContain("label: 'Video'");
    expect(bar).toContain("label: 'Cài đặt'");
    expect(bar).not.toContain('Sáng tạo</Text>');
    expect(bar).toContain("'Tiếp tục buổi sáng tạo đang mở' : 'Mở luồng sáng tạo'");
    expect(bar).toContain('const totalBarHeight = contentHeight + bottom;');
  });

  it('still says what the specification asks a screen to say', () => {
    expect(source('screens/CaptureScreen.tsx')).toContain('Ảnh chỉ gửi đi khi bạn bấm Nhận diện.');
    expect(source('screens/StoryScreen.tsx')).toContain('Truyện do AI viết, hãy đọc trước khi xác nhận.');
    expect(source('screens/StoryScreen.tsx')).toContain('còn ${props.rewritesLeft}');
    expect(source('screens/StoryScreen.tsx')).toContain('AI xem lại còn băn khoăn');
    expect(source('screens/StoryScreen.tsx')).toContain('Nguồn: {page.title} (Wikipedia)');
  });
});
