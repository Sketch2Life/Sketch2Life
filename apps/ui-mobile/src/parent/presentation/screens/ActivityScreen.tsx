import React from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import type { ParentActivitySuggestionSetV1, ParentSuggestedActivityV1 } from '../../domain/types';
import { Card, Notice, PrimaryButton, ScreenFrame, SectionTitle, SecondaryButton, palette } from '../components/ui';

type Props = {
  topic: string;
  subject: string;
  activities: ParentActivitySuggestionSetV1 | null;
  selectedIndex: number | null;
  loading: boolean;
  saving: boolean;
  attempted: boolean;
  error: string;
  onRetry?: () => void;
  onSelect: (index: number) => void;
  onContinue: () => void;
  onCancel?: () => void;
  onBack?: () => void;
};

export function ActivityScreen(props: Props): React.JSX.Element {
  const items = props.activities?.activities ?? [];
  const hasSelection = props.selectedIndex !== null && Boolean(items[props.selectedIndex]);

  return (
    <ScreenFrame stage={1}
      title="Hoạt động cùng bé"
      onBack={props.onBack}
      footer={props.activities && items.length > 0 ? <PrimaryButton
        label="Lưu và tiếp tục"
        busy={props.saving}
        disabled={!hasSelection || props.loading || props.saving}
        onPress={props.onContinue}
      /> : undefined}
    >
      <Card style={styles.contextCard}>
        <View style={styles.contextIcon}><Ionicons name="color-palette-outline" size={21} color={palette.violet} /></View>
        <View style={styles.contextCopy}>
          <Text numberOfLines={1} style={styles.contextSubject}>{props.subject.trim() || 'Chủ thể đã xác nhận'}</Text>
        </View>
        {props.topic.trim() ? <View style={styles.topicPill}><Text numberOfLines={1} style={styles.topicText}>{props.topic.trim()}</Text></View> : null}
      </Card>

      {props.loading && !props.activities ? (
        <Card style={styles.stateCard}><ActivityIndicator color={palette.violet} /><Text style={styles.description}>Đang soạn hoạt động…</Text><Text style={styles.description}>Lần đầu có thể mất vài phút.</Text></Card>
      ) : !props.activities ? (
        <Card style={styles.stateCard}>
          <SectionTitle>Chưa tải được hoạt động</SectionTitle>
          {props.error ? <Notice text={props.error} tone="error" /> : null}
          {props.onRetry ? <PrimaryButton label={props.attempted ? 'Tải lại danh sách' : 'Tải danh sách hoạt động'} busy={props.loading} disabled={props.loading} onPress={props.onRetry} /> : null}
        </Card>
      ) : (
        <>
          <View style={styles.resultsHeading}>
            <SectionTitle>Chọn một hoạt động</SectionTitle>
            {props.activities.selection_mode === 'AI_GENERATED_FALLBACK'
              ? <Text style={styles.description}>AI gợi ý mới, người lớn xem trước.</Text>
              : null}
          </View>
          {items.length === 0 && props.onRetry ? <Card style={styles.stateCard}>
            <Text style={styles.emptyTitle}>Chưa có hoạt động phù hợp</Text>
            <Text style={styles.description}>Hãy thử tải lại danh sách hoạt động.</Text>
            <SecondaryButton label="Tải lại danh sách" disabled={props.loading || props.saving} onPress={props.onRetry} />
          </Card> : null}
          {items.map((activity, index) => (
            <ActivityOption
              key={`${activity.source}-${activity.source_lesson_version_id ?? 'draft'}-${activity.source_activity_index ?? index}-${activity.title}`}
              activity={activity}
              selected={props.selectedIndex === index}
              onPress={() => props.onSelect(index)}
            />
          ))}
          {props.error ? <Notice text={props.error} tone="error" /> : null}
          {props.onRetry && props.attempted && props.error ? <SecondaryButton label="Tải lại danh sách" disabled={props.loading || props.saving} onPress={props.onRetry} /> : null}
        </>
      )}
    </ScreenFrame>
  );
}

function ActivityOption({ activity, selected, onPress }: { activity: ParentSuggestedActivityV1; selected: boolean; onPress: () => void }): React.JSX.Element {
  return (
    <Pressable accessibilityRole="radio" accessibilityState={{ checked: selected }} accessibilityLabel={`Chọn hoạt động ${activity.title}`} onPress={onPress} style={({ pressed }) => [styles.optionPressable, pressed && styles.pressed]}>
      <Card style={[styles.activityCard, selected && styles.activityCardSelected]}>
        <View style={styles.activityHeader}>
          <View style={[styles.activityIcon, selected && styles.activityIconSelected]}><Ionicons name={activityIcon(activity.activity_kind)} size={20} color={palette.violet} /></View>
          <View style={styles.activityTitleBlock}>
            <Text style={styles.activityTitle}>{activity.title}</Text>
            <Text style={styles.activityKind}>{activityKindLabel(activity.activity_kind)}, {activitySourceLabel(activity.source)}</Text>
          </View>
          <View style={[styles.radio, selected && styles.radioSelected]}>{selected ? <View style={styles.radioDot} /> : null}</View>
        </View>
        <Text style={styles.bodyText}>{activity.objective}</Text>
        {selected ? <ActivityDetails activity={activity} /> : null}
        {activity.safety_notes ? <View style={styles.safetyBox}><Ionicons name="shield-checkmark-outline" size={16} color="#87600A" /><Text style={styles.safetyText}>{activity.safety_notes}</Text></View> : null}
      </Card>
    </Pressable>
  );
}

function ActivityDetails({ activity }: { activity: ParentSuggestedActivityV1 }): React.JSX.Element {
  return (
    <View style={styles.details}>
      <Text style={styles.sourceText}>
        {activity.source_lesson_title ? `Bài học: ${activity.source_lesson_title}` : 'AI gợi ý, cần người lớn duyệt'}
      </Text>
      {activity.materials_text ? <Text style={styles.bodyText}>Chuẩn bị: {activity.materials_text}</Text> : null}
      {activity.preparation_text ? <Text style={styles.detailText}>{activity.preparation_text}</Text> : null}
      <View style={styles.instructionBox}>
        <Text style={styles.fieldLabel}>Cách làm</Text>
        <Text style={styles.bodyText}>{activity.instructions_text}</Text>
      </View>
      {activity.observation_notes ? <Text style={styles.detailText}>Quan sát: {activity.observation_notes}</Text> : null}
    </View>
  );
}

function activitySourceLabel(source: ParentSuggestedActivityV1['source']): string {
  if (source === 'PINNED_LESSON') return 'Bài học đã ghim';
  if (source === 'AI_GENERATED_DRAFT') return 'Gợi ý mới';
  return 'Bài học được chia sẻ';
}

function activityKindLabel(kind: ParentSuggestedActivityV1['activity_kind']): string {
  if (kind === 'indoor') return 'Trong nhà';
  if (kind === 'outdoor') return 'Ngoài trời';
  return 'Trong nhà hoặc ngoài trời';
}

function activityIcon(kind: ParentSuggestedActivityV1['activity_kind']): React.ComponentProps<typeof Ionicons>['name'] {
  if (kind === 'indoor') return 'home-outline';
  if (kind === 'outdoor') return 'leaf-outline';
  return 'sunny-outline';
}

const styles = StyleSheet.create({
  contextCard: { flexDirection: 'row', alignItems: 'center', gap: 10, backgroundColor: '#FFFEFF', paddingVertical: 10 },
  contextIcon: { width: 40, height: 40, borderRadius: 12, alignItems: 'center', justifyContent: 'center', backgroundColor: palette.lavender },
  contextCopy: { flex: 1, minWidth: 0, gap: 2 },
  contextSubject: { color: palette.ink, fontSize: 14, lineHeight: 19, fontWeight: '800' },
  description: { color: palette.muted, fontSize: 13, lineHeight: 19, flexShrink: 1 },
  topicPill: { alignSelf: 'center', backgroundColor: '#F4ECFF', borderRadius: 999, maxWidth: '38%', paddingHorizontal: 9, paddingVertical: 6 },
  topicText: { color: palette.violet, fontSize: 13, lineHeight: 18, fontWeight: '800' },
  stateCard: { gap: 14, backgroundColor: '#FFFEFF' },
  emptyTitle: { color: palette.ink, fontSize: 16, lineHeight: 22, fontWeight: '800' },
  resultsHeading: { gap: 5 },
  optionPressable: { minWidth: 0 },
  pressed: { opacity: 0.86 },
  activityCard: { gap: 12, backgroundColor: '#FFFEFF', borderWidth: 1.4, borderColor: palette.line },
  activityCardSelected: { borderWidth: 2.4, borderColor: palette.violet, backgroundColor: '#FBF7FF' },
  activityHeader: { flexDirection: 'row', alignItems: 'center', gap: 10, minWidth: 0 },
  activityIcon: { width: 42, height: 42, borderRadius: 12, alignItems: 'center', justifyContent: 'center', backgroundColor: '#F1E7FF' },
  activityIconSelected: { backgroundColor: '#E8D7FF' },
  activityTitleBlock: { flex: 1, minWidth: 0, gap: 3 },
  activityTitle: { color: palette.ink, fontSize: 15, lineHeight: 20, fontWeight: '800', flexShrink: 1 },
  activityKind: { color: palette.muted, fontSize: 13, lineHeight: 18 },
  radio: { width: 24, height: 24, borderRadius: 999, borderWidth: 1.7, borderColor: '#B6A4CA', alignItems: 'center', justifyContent: 'center' },
  radioSelected: { borderColor: palette.violet },
  radioDot: { width: 12, height: 12, borderRadius: 999, backgroundColor: palette.violet },
  details: { gap: 10 },
  fieldLabel: { color: palette.violet, fontSize: 13, lineHeight: 18, fontWeight: '800', letterSpacing: 0.45 },
  bodyText: { color: palette.ink, fontSize: 13, lineHeight: 19, flexShrink: 1 },
  detailText: { color: palette.muted, fontSize: 13, lineHeight: 18 },
  instructionBox: { gap: 4 },
  sourceText: { color: palette.muted, fontSize: 13, lineHeight: 18, fontWeight: '700' },
  safetyBox: { flexDirection: 'row', alignItems: 'flex-start', gap: 7, borderRadius: 12, padding: 10, backgroundColor: '#FFF5D9' },
  safetyText: { flex: 1, color: '#72530D', fontSize: 13, lineHeight: 18 },
});
