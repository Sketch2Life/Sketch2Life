import React from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import type { LearningPath, PathLesson } from '../../application/learningPathViewModel';
import { Notice, ScreenFrame, SecondaryButton, palette } from '../components/ui';

type Props = { path: LearningPath | null; loading: boolean; error: string; onRetry: () => void; onSelect: (lesson: PathLesson) => void; onBack: () => void };

export function PreschoolPathScreen({ path, loading, error, onRetry, onSelect, onBack }: Props): React.JSX.Element {
  return <ScreenFrame title="Lộ trình cho bé" onBack={onBack}>
    {loading ? <Notice text="Đang tải lộ trình…" /> : null}
    {error ? <><Notice text={error} tone="error" /><SecondaryButton label="Thử lại" onPress={onRetry} /></> : null}
    {path?.topics.map((topic) => <View key={topic.topic_key} style={styles.section}>
      <Text style={styles.heading}>{topic.title_vi}</Text>
      {topic.lessons.map((lesson) => <Pressable key={lesson.pack_key} accessibilityRole="button"
        accessibilityState={{ disabled: !lesson.available || loading }} disabled={!lesson.available || loading}
        onPress={() => onSelect(lesson)} style={[styles.row, !lesson.available && styles.unavailable]}>
        <Text style={styles.title}>{lesson.order}. {lesson.title_vi}</Text>
        {!lesson.available ? <Text style={styles.muted}>Sắp có</Text> : null}
      </Pressable>)}
    </View>)}
  </ScreenFrame>;
}

const styles = StyleSheet.create({
  section: { gap: 8 }, heading: { fontSize: 18, fontWeight: '800', color: palette.ink },
  row: { backgroundColor: palette.white, padding: 16, borderRadius: 12, flexDirection: 'row', alignItems: 'center' },
  unavailable: { opacity: 0.5 }, title: { flex: 1, color: palette.ink, fontSize: 16 }, muted: { color: palette.muted },
});
