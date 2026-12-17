import React from 'react';
import { Ionicons } from '@expo/vector-icons';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { Notice, ScreenFrame, palette, radius } from '../components/ui';

type Props = { error: string; onTopic: () => void; onLesson: () => void; onPreschool: () => void; onBack: () => void };

export function LearningPathScreen({ error, onTopic, onLesson, onPreschool, onBack }: Props): React.JSX.Element {
  return <ScreenFrame title="Bắt đầu buổi học" onBack={onBack}>
    {error ? <Notice text={error} tone="error" /> : null}
    <PathTile icon="color-palette-outline" label="Theo chủ đề" spoken="Khám phá chủ đề" onPress={onTopic} />
    <PathTile icon="book-outline" label="Theo bài giảng" spoken="Chọn bài giảng" onPress={onLesson} />
    <PathTile icon="list-outline" label="Lộ trình cho bé" spoken="Lộ trình cho bé" onPress={onPreschool} />
  </ScreenFrame>;
}

/** One way to start: the whole tile is the control. */
function PathTile({ icon, label, spoken, onPress }: {
  icon: React.ComponentProps<typeof Ionicons>['name'];
  label: string;
  spoken: string;
  onPress: () => void;
}): React.JSX.Element {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={spoken}
      onPress={onPress}
      style={({ pressed }) => [styles.tile, pressed && styles.pressed]}
    >
      <View style={styles.icon}><Ionicons name={icon} size={30} color={palette.violet} accessible={false} /></View>
      <Text style={styles.label}>{label}</Text>
      <Ionicons name="chevron-forward" size={22} color={palette.violet} accessible={false} />
    </Pressable>
  );
}

const styles = StyleSheet.create({
  tile: { minHeight: 128, flexDirection: 'row', alignItems: 'center', gap: 16, padding: 20, borderRadius: radius.m, backgroundColor: palette.white },
  pressed: { backgroundColor: palette.lavender },
  icon: { width: 64, height: 64, borderRadius: radius.full, backgroundColor: palette.lavender, alignItems: 'center', justifyContent: 'center' },
  label: { flex: 1, minWidth: 0, color: palette.ink, fontSize: 18, lineHeight: 24, fontWeight: '800' },
});
