import React, { useEffect, useMemo, useState } from 'react';
import { ActivityIndicator, Image, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { buildLessonSlides, type LessonSlide } from '../../application/lessonSlides';
import type { LessonDetail } from '../../domain/types';
import { ProgressiveSvgGuide } from '../components/ProgressiveSvgGuide';
import { pictureForText } from '../components/topicVisuals';
import { ButtonRow, Card, Notice, PrimaryButton, ScreenFrame, SecondaryButton, TextButton, palette, radius, textSize } from '../components/ui';
import type { LessonGuideState } from '../navigation/useLessonGuide';
import type { LessonBlockSlidesState } from '../navigation/useLessonBlockSlides';
import { BlockSlide } from '../components/BlockSlide';

type Props = {
  lesson: LessonDetail;
  guide: LessonGuideState;
  /** FEAT-118: the same block slides the teacher builds on the web; the plain slides below are used when the server has none. */
  blocks?: LessonBlockSlidesState;
  photoSource?: (photoId: string) => Promise<{ uri: string; headers: Record<string, string> }>;
  videoSource?: (videoId: string) => Promise<{ uri: string; headers: Record<string, string> }>;
  /** Shown on the last slide: on the lesson path it moves on to the photo, in the library it closes. */
  finishLabel: string;
  onFinish: () => void;
  /** On the lesson path the parent may move on from any slide. */
  skipLabel?: string;
  onSkip?: () => void;
  onBack: () => void;
};

/** FEAT-117: one lesson, one slide at a time, with the strokes of each drawing step when a guide exists. */
export function LessonSlidesScreen(props: Props): React.JSX.Element {
  const { blocks, photoSource, videoSource } = props;
  if (blocks?.status === 'loading') {
    return (
      <ScreenFrame title="Xem giáo án" onBack={props.onBack}>
        <View style={styles.guideWait} accessibilityRole="progressbar" accessibilityLabel="Đang tải giáo án"><ActivityIndicator color={palette.violet} /><Text style={styles.muted}>Đang tải giáo án…</Text></View>
      </ScreenFrame>
    );
  }
  if (blocks?.status === 'ready' && blocks.slides && photoSource && videoSource) {
    return <BlockLessonSlides {...props} deck={blocks.slides.slides} photoSource={photoSource} videoSource={videoSource} />;
  }
  return <PlainLessonSlides {...props} />;
}

/** The slides as blocks, in the order the server sent them. View only. */
function BlockLessonSlides({ lesson, deck, photoSource, videoSource, finishLabel, onFinish, skipLabel, onSkip, onBack }: Props & {
  deck: ReadonlyArray<import('../../domain/lessonBlocks').LessonBlockSlide>;
  photoSource: NonNullable<Props['photoSource']>;
  videoSource: NonNullable<Props['videoSource']>;
}): React.JSX.Element {
  const [index, setIndex] = useState(0);
  useEffect(() => { setIndex(0); }, [lesson.lesson_id, lesson.version_id]);
  const at = Math.min(index, deck.length - 1);
  const slide = deck[at]!;
  const last = at === deck.length - 1;
  // The real animal photo of the lesson's OBSERVE slide, shown beside the drawing for the child to look at.
  const referencePhotoId = useMemo(() => {
    for (const item of deck) {
      if (item.layout !== 'OBSERVE') continue;
      const photo = item.blocks.find((block) => block.type === 'PHOTO');
      if (photo && photo.type === 'PHOTO') return photo.photo_id;
    }
    return undefined;
  }, [deck]);
  return (
    <ScreenFrame
      title="Xem giáo án"
      onBack={onBack}
      scrollKey={`${lesson.version_id}:${at}`}
      footer={<>
        <ButtonRow>
          <SecondaryButton label="Trước" disabled={at === 0} onPress={() => setIndex(Math.max(0, at - 1))} />
          {last
            ? <PrimaryButton label={finishLabel} onPress={onFinish} />
            : <PrimaryButton label="Tiếp" onPress={() => setIndex(Math.min(deck.length - 1, at + 1))} />}
        </ButtonRow>
        {onSkip && skipLabel && !last ? <TextButton label={skipLabel} onPress={onSkip} /> : null}
      </>}
    >
      <View style={styles.progress} accessible accessibilityLabel={`Trang ${at + 1} trên ${deck.length}`}>
        <Text style={styles.progressText}>{at + 1} / {deck.length}</Text>
        <View style={styles.dots}>
          {deck.map((item, dot) => <View key={`${item.title}-${dot}`} style={[styles.dot, dot === at && styles.dotOn, item.layout === 'DRAW_STEPS' && styles.dotDrawing]} />)}
        </View>
      </View>
      <Card style={styles.slide}>
        <BlockSlide key={`${lesson.version_id}:${at}`} slide={slide} photoSource={photoSource} videoSource={videoSource} referencePhotoId={referencePhotoId} />
      </Card>
    </ScreenFrame>
  );
}

function PlainLessonSlides({ lesson, guide, finishLabel, onFinish, skipLabel, onSkip, onBack }: Props): React.JSX.Element {
  const slides = buildLessonSlides(lesson, guide.view?.stages ?? null);
  const [index, setIndex] = useState(0);
  useEffect(() => { setIndex(0); }, [lesson.lesson_id, lesson.version_id]);
  const at = Math.min(index, slides.length - 1);
  const slide = slides[at]!;
  const last = at === slides.length - 1;

  return (
    <ScreenFrame
      title="Xem giáo án"
      onBack={onBack}
      scrollKey={`${lesson.version_id}:${at}`}
      footer={<>
        <ButtonRow>
          <SecondaryButton label="Trước" disabled={at === 0} onPress={() => setIndex(Math.max(0, at - 1))} />
          {last
            ? <PrimaryButton label={finishLabel} onPress={onFinish} />
            : <PrimaryButton label="Tiếp" onPress={() => setIndex(Math.min(slides.length - 1, at + 1))} />}
        </ButtonRow>
        {onSkip && skipLabel && !last ? <TextButton label={skipLabel} onPress={onSkip} /> : null}
      </>}
    >
      <View style={styles.progress} accessible accessibilityLabel={`Trang ${at + 1} trên ${slides.length}`}>
        <Text style={styles.progressText}>{at + 1} / {slides.length}</Text>
        <View style={styles.dots}>
          {slides.map((item, dot) => (
            <View key={`${item.kind}-${dot}`} style={[styles.dot, dot === at && styles.dotOn, item.kind === 'drawing' && styles.dotDrawing]} />
          ))}
        </View>
      </View>
      <Card style={styles.slide}>
        <SlideBody slide={slide} lesson={lesson} guide={guide} />
      </Card>
    </ScreenFrame>
  );
}

function SlideBody({ slide, lesson, guide }: { slide: LessonSlide; lesson: LessonDetail; guide: LessonGuideState }): React.JSX.Element {
  if (slide.kind === 'overview') {
    return (
      <View style={styles.gap}>
        <Image source={pictureForText(slide.topic, slide.title)} resizeMode="cover" style={styles.cover} accessible={false} />
        <Text accessibilityRole="header" style={styles.title}>{slide.title}</Text>
        {slide.subject ? (
          <View style={styles.subject}>
            <Ionicons name="color-palette-outline" size={20} color={palette.violet} accessible={false} />
            <Text style={styles.subjectText}>Cùng bé vẽ: {slide.subject}</Text>
          </View>
        ) : null}
        {slide.objectives.length ? (
          <View style={styles.gapSmall}>
            <Text style={styles.heading}>Bé sẽ khám phá</Text>
            {slide.objectives.map((item, row) => (
              <View key={`${row}-${item}`} style={styles.bulletRow}>
                <View style={styles.bullet} />
                <Text style={styles.body}>{item}</Text>
              </View>
            ))}
          </View>
        ) : null}
      </View>
    );
  }

  if (slide.kind === 'drawing') {
    const view = guide.view;
    return (
      <View style={styles.gap}>
        <Text style={styles.stepPill}>Bước vẽ {slide.number} / {slide.count}</Text>
        <Text accessibilityRole="header" style={styles.stepText}>{slide.text}</Text>
        {view && slide.stageIndex !== null ? (
          <ProgressiveSvgGuide
            key={`${view.guide.guide_id}:${slide.number}`}
            document={view.document}
            guide={view.guide}
            stageIndex={slide.stageIndex}
            referenceIllustration={view.referenceIllustration}
            sourceExactPathSequence={view.sourceExactPathSequence}
            showFinalReferenceAlongside={false}
          />
        ) : guide.status === 'loading' ? (
          <View style={styles.guideWait} accessibilityRole="progressbar" accessibilityLabel="Đang tải nét vẽ mẫu">
            <ActivityIndicator color={palette.violet} />
            <Text style={styles.muted}>Đang tải nét vẽ mẫu…</Text>
          </View>
        ) : guide.status === 'failed' ? (
          <Notice text={guide.message || 'Chưa tải được nét vẽ mẫu.'} tone="warning" actionLabel="Thử lại" onAction={guide.retry} />
        ) : (
          <Text style={styles.muted}>
            {lesson.drawing_subject.trim()
              ? `Chưa có nét vẽ mẫu cho “${lesson.drawing_subject.trim()}”. Bé làm theo lời hướng dẫn ở trên.`
              : 'Giáo án này chưa có nét vẽ mẫu. Bé làm theo lời hướng dẫn ở trên.'}
          </Text>
        )}
      </View>
    );
  }

  if (slide.kind === 'talk') {
    return (
      <View style={styles.gap}>
        <View style={styles.subject}>
          <Ionicons name="chatbubble-ellipses-outline" size={20} color={palette.violet} accessible={false} />
          <Text accessibilityRole="header" style={styles.heading}>{slide.title}</Text>
        </View>
        <Text style={styles.bodyLarge}>{slide.body}</Text>
      </View>
    );
  }

  const activity = slide.activity;
  return (
    <View style={styles.gap}>
      <Text style={styles.stepPill}>Hoạt động {slide.number} / {slide.count}</Text>
      <Text accessibilityRole="header" style={styles.title}>{activity.title}</Text>
      {activity.objective.trim() ? <Text style={styles.bodyLarge}>{activity.objective}</Text> : null}
      {activity.materials_text.trim() ? <Detail label="Chuẩn bị" text={activity.materials_text} /> : null}
      {activity.preparation_text.trim() ? <Detail label="Sắp xếp trước" text={activity.preparation_text} /> : null}
      {activity.instructions_text.trim() ? <Detail label="Cách làm" text={activity.instructions_text} /> : null}
      {activity.observation_notes.trim() ? <Detail label="Quan sát" text={activity.observation_notes} /> : null}
      {activity.safety_notes.trim() ? <Notice text={`Lưu ý an toàn: ${activity.safety_notes}`} tone="warning" /> : null}
    </View>
  );
}

function Detail({ label, text }: { label: string; text: string }): React.JSX.Element {
  return (
    <View style={styles.gapSmall}>
      <Text style={styles.heading}>{label}</Text>
      <Text style={styles.body}>{text}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  progress: { alignItems: 'center', gap: 8 },
  progressText: { color: palette.muted, fontSize: textSize.small, fontWeight: '700' },
  dots: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'center', gap: 6, maxWidth: '100%' },
  dot: { width: 8, height: 8, borderRadius: radius.full, backgroundColor: palette.line },
  dotDrawing: { backgroundColor: palette.lavender, borderWidth: 1, borderColor: palette.violet },
  dotOn: { width: 22, backgroundColor: palette.violet, borderColor: palette.violet },
  slide: { padding: 20, minHeight: 320 },
  gap: { gap: 14 },
  gapSmall: { gap: 6 },
  cover: { width: '100%', height: 170, borderRadius: radius.m },
  title: { color: palette.ink, fontSize: 22, lineHeight: 29, fontWeight: '800' },
  subject: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  subjectText: { color: palette.ink, fontSize: textSize.body + 1, lineHeight: 22, fontWeight: '700', flexShrink: 1 },
  heading: { color: palette.ink, fontSize: textSize.body + 1, lineHeight: 22, fontWeight: '800' },
  bulletRow: { flexDirection: 'row', gap: 10, alignItems: 'flex-start' },
  bullet: { width: 7, height: 7, borderRadius: radius.full, backgroundColor: palette.violet, marginTop: 8 },
  body: { color: palette.ink, fontSize: textSize.body, lineHeight: 23, flexShrink: 1 },
  bodyLarge: { color: palette.ink, fontSize: 17, lineHeight: 26 },
  stepPill: { alignSelf: 'flex-start', color: palette.violetDeep, fontSize: textSize.small, fontWeight: '800', paddingHorizontal: 12, paddingVertical: 6, borderRadius: radius.full, backgroundColor: palette.lavender, overflow: 'hidden' },
  stepText: { color: palette.ink, fontSize: 19, lineHeight: 28, fontWeight: '700' },
  guideWait: { alignItems: 'center', gap: 8, paddingVertical: 40 },
  muted: { color: palette.muted, fontSize: textSize.body, lineHeight: 22 },
});
