import React from 'react';
import { StyleSheet, Text } from 'react-native';
import type { LessonDetail } from '../../domain/types';
import { Card, Notice, PrimaryButton, ScreenFrame, SectionTitle, TextButton, palette } from '../components/ui';
import { clampDrawingGuideIndex, parseDrawingGuideSteps } from '../navigation/parentFlowV1';

type Props = {
  lesson: LessonDetail;
  currentIndex: number;
  onIndexChange: (index: number) => void;
  onContinue: () => void;
  onBack: () => void;
};

export function DrawingGuideScreen(props: Props): React.JSX.Element {
  const guide = parseDrawingGuideSteps(props.lesson.drawing_steps_text);
  const stepCount = guide.kind === 'steps' ? guide.steps.length : 0;
  const currentIndex = clampDrawingGuideIndex(props.currentIndex, stepCount);
  const last = currentIndex + 1 >= stepCount;
  return (
    <ScreenFrame stage={0}
      title="Gợi ý vẽ (tùy chọn)"
      onBack={props.onBack}
      footer={<>
        <PrimaryButton
          label={last ? 'Xong, tiếp tục' : 'Bước tiếp'}
          onPress={last ? props.onContinue : () => props.onIndexChange(currentIndex + 1)}
        />
        {currentIndex > 0 ? <TextButton label="Bước trước" onPress={() => props.onIndexChange(currentIndex - 1)} /> : null}
        {last ? null : <TextButton label="Bỏ qua hướng dẫn" onPress={props.onContinue} />}
      </>}
    >
      <SectionTitle>{props.lesson.title}</SectionTitle>
      {guide.kind === 'steps' ? <Card style={styles.guideCard}>
        <Text accessibilityRole="header" style={styles.currentStep}>
          Bước {currentIndex + 1} / {stepCount}
        </Text>
        <Text style={styles.stepText}>{guide.steps[currentIndex]}</Text>
      </Card> : <Notice text="Hướng dẫn vẽ chưa khả dụng." tone="warning" />}
    </ScreenFrame>
  );
}

const styles = StyleSheet.create({
  guideCard: { backgroundColor: palette.white, gap: 14, minWidth: 0, padding: 20 },
  currentStep: { color: palette.ink, fontSize: 13, lineHeight: 18, fontWeight: '800', paddingHorizontal: 12, paddingVertical: 6, borderRadius: 999, backgroundColor: palette.lavender, alignSelf: 'flex-start', flexShrink: 1 },
  stepText: { color: palette.ink, fontSize: 18, lineHeight: 28, minWidth: 0, flexShrink: 1 },
});
