import React from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { ScreenFrame, palette, radius } from '../components/ui';
import type { ProfileSharesState, ShareDeliveriesState } from '../navigation/useProfileShares';
import { ShareDeliveriesContent } from './ShareDeliveriesScreen';
import { ShareGrantsContent } from './ShareGrantsScreen';

export type TeacherTab = 'share' | 'lessons';

type Props = {
  childName: string;
  tab: TeacherTab;
  onTab: (tab: TeacherTab) => void;
  shares: ProfileSharesState;
  deliveries: ShareDeliveriesState;
  onBack: () => void;
};

const tabs: { id: TeacherTab; label: string; icon: React.ComponentProps<typeof Ionicons>['name'] }[] = [
  { id: 'share', label: 'Chia sẻ', icon: 'share-social-outline' },
  { id: 'lessons', label: 'Bài đã dạy', icon: 'book-outline' },
];

/** FEAT-115: sharing a child with a teacher and the lessons that teacher taught, on one screen. */
export function TeacherScreen({ childName, tab, onTab, shares, deliveries, onBack }: Props): React.JSX.Element {
  return (
    <ScreenFrame title={`Giáo viên của ${childName}`} onBack={onBack} safeAreaEdges={['top', 'right', 'left']}>
      <View style={styles.segments} accessibilityRole="tablist">
        {tabs.map((item) => {
          const active = item.id === tab;
          return (
            <Pressable
              key={item.id}
              accessibilityRole="tab"
              accessibilityLabel={item.label}
              accessibilityState={{ selected: active }}
              onPress={() => onTab(item.id)}
              style={({ pressed }) => [styles.segment, active && styles.segmentActive, pressed && styles.pressed]}
            >
              <Ionicons name={item.icon} size={18} color={active ? palette.actionText : palette.violetDeep} accessible={false} />
              <Text style={[styles.segmentText, active && styles.segmentTextActive]}>{item.label}</Text>
            </Pressable>
          );
        })}
      </View>
      {tab === 'share'
        ? <ShareGrantsContent childName={childName} shares={shares} onOpenLessons={() => onTab('lessons')} />
        : <ShareDeliveriesContent deliveries={deliveries} />}
    </ScreenFrame>
  );
}

const styles = StyleSheet.create({
  segments: { flexDirection: 'row', padding: 4, gap: 4, borderRadius: radius.full, backgroundColor: palette.lavender },
  segment: { flex: 1, minHeight: 44, borderRadius: radius.full, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 6 },
  segmentActive: { backgroundColor: palette.violet },
  segmentText: { color: palette.violetDeep, fontSize: 15, lineHeight: 20, fontWeight: '800' },
  segmentTextActive: { color: palette.actionText },
  pressed: { opacity: 0.82 },
});
