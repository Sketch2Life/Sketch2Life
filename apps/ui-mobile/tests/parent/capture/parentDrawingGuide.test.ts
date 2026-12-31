import { readFileSync } from 'node:fs';
import { describe, expect, it, vi } from 'vitest';
import { guideLearningRange } from '../../../src/parent/domain/svgGuide';
import { ParentApi } from '../../../src/parent/infrastructure/http/ParentApi';

vi.mock('../../../src/parent/infrastructure/config', () => ({
  parentConfig: { firebaseApiKey: 'synthetic-firebase-key', apiBaseUrl: 'https://parent.example.test' },
}));

const componentSource = readFileSync(new URL('../../../src/parent/presentation/components/ProgressiveSvgGuide.tsx', import.meta.url), 'utf8');
const screenSource = readFileSync(new URL('../../../src/parent/presentation/screens/SketchGuideScreen.tsx', import.meta.url), 'utf8');

describe('FEAT-099 one guide for every age', () => {
  it('sends the topic only: no level and no age', async () => {
    const fetcher = vi.fn(async () => new Response('{}', { status: 200 }));
    const api = new ParentApi({ getIdToken: async () => 'synthetic-token' }, fetcher as unknown as typeof fetch, 'https://parent.example.test');

    await api.generateSketchGuide('con gà');

    const body = JSON.parse(String((fetcher.mock.calls[0] as unknown as [string, RequestInit])[1].body));
    expect(body).toEqual({ contract: 'SvgTopicStrokeGuideRequestV1', topic: 'con gà' });
  });

  it('offers no age choice on the screen', () => {
    expect(screenSource).not.toContain('3–5 tuổi');
    expect(screenSource).not.toContain('6–10 tuổi');
    expect(screenSource).not.toContain('onLevelChange');
  });
});

describe('FEAT-097 the screen', () => {
  it('highlights and animates the paths in order without overlaying markers', () => {
    expect(componentSource).toContain('Animated.sequence(');
    expect(componentSource).not.toContain('Animated.parallel(');
    expect(componentSource).toContain('stroke={CURRENT_STROKE}');
    expect(componentSource).toContain('stroke={COMPLETED_STROKE}');
    expect(componentSource).not.toMatch(/<Circle|<Polygon|<SvgText/);
    expect(componentSource).toContain('Xem lại cách vẽ');
  });

  it('does not call the recipe a third-party picture', () => {
    expect(screenSource).toContain('Mẫu vẽ của Sketch2Life · người lớn xem trước');
  });
});

describe('FEAT-097 which subject the guide is for', () => {
  it('uses the current drawing idea and can fall back to the selected subject', () => {
    const controller = readFileSync(new URL('../../../src/parent/presentation/navigation/useParentController.ts', import.meta.url), 'utf8');

    expect(controller).toContain('sketchGuideRequestSubject(idea, intendedDrawingSubject)');
  });
});

describe('learning alongside the drawing', () => {
  it('keeps the current learning preview in sync when drawing and learning have different step counts', () => {
    expect(Array.from({ length: 8 }, (_, index) => guideLearningRange(index, 8, 6).start))
      .toEqual([0, 0, 1, 2, 3, 3, 4, 5]);
    expect(guideLearningRange(2, 4, 8)).toEqual({ start: 4, end: 6 });
    expect(guideLearningRange(3, 4, 8)).toEqual({ start: 6, end: 8 });
    expect(guideLearningRange(3, 8, 8)).toEqual({ start: 3, end: 4 });
    expect(guideLearningRange(0, 8, 0)).toEqual({ start: 0, end: 0 });
  });

  it('shows the explanation inline and opens the modal from the item or the next drawing step', () => {
    const cardSource = readFileSync(new URL('../../../src/parent/presentation/components/GuideLearningCard.tsx', import.meta.url), 'utf8');
    expect(cardSource).toContain('{step.knowledge.core_vi}</Text>');
    expect(cardSource).toContain('onPress={() => setOpen(true)}');
    expect(cardSource).toContain('setOpen(openOnAdvance);');
    expect(screenSource).toContain('setPopupStage(nextStage);');
    expect(screenSource).toContain('openOnAdvance={popupStage === stageIndex && index === 0}');
    expect(screenSource.indexOf('learning.steps.slice')).toBeLessThan(screenSource.indexOf('<ProgressiveSvgGuide'));
    expect(screenSource).not.toContain('Bài trước');
    expect(screenSource).not.toContain('Bài tiếp');
  });
});
