import { readFileSync } from 'node:fs';
import { describe, expect, it, vi } from 'vitest';
import {
  dispatchHardwareBack,
  fallbackForStep,
  pushScreenBack,
  screenBack,
  setBackFallback,
} from '../../../src/parent/presentation/navigation/hardwareBack';

/** FEAT-102 revision 2: the acceptance checks that code and source text can answer. */

const read = (name: string): string => readFileSync(new URL(`../../../src/parent/presentation/${name}`, import.meta.url), 'utf8')
  .replaceAll('\r\n', '\n');
const screen = (name: string): string => read(`screens/${name}.tsx`);

describe('Android back', () => {
  it('does what the arrow of the screen on top does, and goes back to the one below when it is gone', () => {
    const below = vi.fn();
    const top = vi.fn();
    const removeBelow = pushScreenBack(screenBack(below, false));
    const removeTop = pushScreenBack(screenBack(top, false));
    expect(dispatchHardwareBack()).toBe(true);
    expect(top).toHaveBeenCalledTimes(1);
    expect(below).not.toHaveBeenCalled();
    removeTop();
    dispatchHardwareBack();
    expect(below).toHaveBeenCalledTimes(1);
    removeBelow();
  });

  it('keeps the parent on the screen while its arrow is disabled', () => {
    const back = vi.fn();
    const remove = pushScreenBack(screenBack(back, true));
    expect(dispatchHardwareBack()).toBe(true);
    expect(back).not.toHaveBeenCalled();
    remove();
  });

  it('decides for a screen without an arrow: tabs go home, flow steps stay, home and sign-in are the system’s', () => {
    expect((['profile', 'lesson-library', 'history'] as const).map((step) => fallbackForStep(step))).toEqual(['home', 'home', 'home']);
    expect((['home', 'auth'] as const).map((step) => fallbackForStep(step))).toEqual(['system', 'system']);
    expect((['context', 'handoff', 'video', 'story'] as const).map((step) => fallbackForStep(step))).toEqual(['stay', 'stay', 'stay', 'stay']);
  });

  it('asks the fallback only when no screen answers, and leaves the system alone when there is none', () => {
    expect(dispatchHardwareBack()).toBe(false);
    const fallback = vi.fn(() => true);
    const remove = setBackFallback(fallback);
    expect(dispatchHardwareBack()).toBe(true);
    const removeScreen = pushScreenBack(() => true);
    dispatchHardwareBack();
    expect(fallback).toHaveBeenCalledTimes(1);
    removeScreen();
    remove();
    expect(dispatchHardwareBack()).toBe(false);
  });

  it('is registered by every screen with an arrow and installed once by the app', () => {
    expect(read('components/ui.tsx')).toContain('useScreenBack(onBack, backDisabled)');
    expect(read('ParentExpoApp.tsx')).toContain('useAppBack(parent.step, () => parent.setStep(\'home\'))');
    expect(screen('AuthScreen')).toContain('useScreenBack(isRecovery ? () => changeMode(\'signin\') : undefined, busy)');
  });
});

describe('the main action stays in reach', () => {
  it('has a footer under the scroll and equal halves for two buttons', () => {
    const shared = read('components/ui.tsx');
    expect(shared).toContain('{footer ? <View style={styles.footer}>{footer}</View> : null}');
    expect(shared).toContain('export function ButtonRow');
  });

  it.each([
    'TopicScreen', 'DrawingSubjectScreen', 'IdeaScreen', 'SketchGuideScreen', 'DrawingGuideScreen', 'CaptureScreen',
    'UnderstandingScreen', 'TranscriptReviewScreen', 'ContextScreen', 'ActivityScreen', 'StoryScreen', 'VideoScreen',
    'ProfileFormScreen',
  ])('%s puts it in the footer', (name) => {
    expect(screen(name)).toContain('footer={');
  });
});

describe('screen faults found in the audit', () => {
  it('gives the two steps of a drawing guide their own halves', () => {
    expect(screen('SketchGuideScreen')).toContain('<ButtonRow>');
  });

  it('lets a parent remove a chosen lesson', () => {
    expect(screen('LessonPickerScreen')).toContain('label="Không dùng bài học" onPress={props.onClear}');
  });

  it('warns that text in a drawing can identify the child before it is sent (SRS 10.1)', () => {
    expect(screen('CaptureScreen')).toContain('Tranh có tên, trường hay địa chỉ của bé? Hãy che hoặc chụp lại trước khi gửi.');
  });

  it('moves a drawing lesson forward with the main button and keeps skipping quiet', () => {
    const guide = screen('DrawingGuideScreen');
    expect(guide).toContain('<TextButton label="Bỏ qua hướng dẫn" onPress={props.onContinue} />');
    expect(guide).toContain("'Xong, tiếp tục'");
  });

  it('opens a lesson under the row that was tapped', () => {
    expect(screen('LessonGalleryScreen')).toContain('props.selectedLesson?.lesson_id === lesson.lesson_id');
  });

  it('shows the details of the chosen activity only, and safety notes always', () => {
    const activity = screen('ActivityScreen');
    expect(activity).toContain('{selected ? <ActivityDetails activity={activity} /> : null}');
    expect(activity).toContain('{activity.safety_notes ?');
  });

  it('uses the shared header on notifications', () => {
    expect(screen('NotificationsScreen')).toContain('<ScreenFrame');
  });

  it('draws sign-in with the shared colours', () => {
    expect(read('components/AuthVisuals.tsx')).not.toContain('LinearGradient');
  });
});
