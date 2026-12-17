import React from 'react';
import { ActivityIndicator, Image, Pressable, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import type { ParentTopicCardV1 } from '../../domain/types';
import { Field, Notice, PrimaryButton, ScreenFrame, SectionTitle, TextButton, palette, radius } from '../components/ui';
import { getTopicVisual } from '../components/topicVisuals';

type Props = {
  topic: string; selectedTopicId: string; cards: ReadonlyArray<ParentTopicCardV1>;
  loading: boolean; error: string; canContinue: boolean;
  onSelect: (card: ParentTopicCardV1) => void; onTopic: (value: string) => void;
  onRefresh: () => void; onContinue: () => void; onSkip: () => void; onBack: () => void;
};

export function TopicScreen(props: Props): React.JSX.Element {
  return <ScreenFrame stage={0} title="Chọn chủ đề" onBack={props.onBack}
    footer={<>
      <PrimaryButton label="Chọn điều bé muốn vẽ" busy={props.loading} disabled={!props.canContinue} onPress={props.onContinue} />
      <TextButton label="Bỏ qua chủ đề" onPress={props.onSkip} />
    </>}
  >
    <View style={styles.heading}>
      <View style={styles.headingTitle}><SectionTitle>Bé muốn khám phá gì?</SectionTitle></View>
      <Pressable accessibilityRole="button" accessibilityLabel="Đổi ba chủ đề gợi ý" onPress={props.onRefresh} disabled={props.loading} style={styles.refresh}>
        {props.loading ? <ActivityIndicator size="small" color={palette.violet} /> : <Ionicons name="shuffle-outline" size={18} color={palette.violet} accessible={false} />}
        <Text style={styles.refreshLabel}>Đổi thẻ</Text>
      </Pressable>
    </View>
    {props.error ? <Notice text={props.error} tone="error" /> : null}
    {props.loading && props.cards.length === 0 ? <View style={styles.loading}><ActivityIndicator color={palette.violet} /><Text style={styles.description}>Đang chọn gợi ý…</Text></View> : null}
    <View style={styles.list}>
      {props.cards.map((card) => {
        const visual = getTopicVisual(card.topic_id);
        const selected = props.selectedTopicId === card.topic_id && props.topic === card.title_vi;
        return <Pressable key={card.topic_id} accessibilityRole="button" accessibilityState={{ selected }} accessibilityLabel={`${card.title_vi}. ${card.description_vi}`} onPress={() => props.onSelect(card)} style={({ pressed }) => [styles.row, selected && styles.selected, pressed && styles.pressed]}>
          <View style={[styles.imageFrame, { backgroundColor: visual.color }]}>
            {visual.image
              ? <Image source={visual.image} resizeMode="cover" style={styles.image} accessible={false} />
              : <Ionicons name={visual.icon} size={32} color={palette.violet} accessible={false} />}
          </View>
          <View style={styles.copy}>
            <Text style={styles.title}>{card.title_vi}</Text>
            <Text style={styles.description} numberOfLines={2}>{card.description_vi}</Text>
          </View>
          {selected ? <Ionicons name="checkmark-circle" size={24} color={palette.violet} accessible={false} /> : null}
        </Pressable>;
      })}
    </View>
    <Field label="Chủ đề riêng" value={props.selectedTopicId === 'custom' ? props.topic : ''} onChangeText={props.onTopic} maxLength={120} showCount placeholder="Ví dụ: Khu vườn phép thuật" />
  </ScreenFrame>;
}

const styles = StyleSheet.create({
  heading: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  headingTitle: { flex: 1, minWidth: 0 },
  refresh: { alignItems: 'center', backgroundColor: palette.lavender, borderRadius: radius.full, flexDirection: 'row', gap: 6, minHeight: 48, justifyContent: 'center', paddingHorizontal: 14 },
  refreshLabel: { color: palette.violetDeep, fontSize: 13, fontWeight: '800' },
  list: { gap: 10 },
  row: { flexDirection: 'row', alignItems: 'center', gap: 14, padding: 10, borderRadius: radius.m, borderWidth: 2, borderColor: 'transparent', backgroundColor: palette.white },
  selected: { borderColor: palette.violet, backgroundColor: palette.lavender },
  pressed: { opacity: 0.82 },
  imageFrame: { width: 96, height: 72, alignItems: 'center', justifyContent: 'center', borderRadius: radius.s, overflow: 'hidden' },
  image: { height: '100%', width: '100%' },
  copy: { flex: 1, minWidth: 0, gap: 2 },
  title: { color: palette.ink, fontSize: 15, lineHeight: 20, fontWeight: '800' },
  description: { color: palette.muted, fontSize: 13, lineHeight: 18 },
  loading: { alignItems: 'center', flexDirection: 'row', gap: 10 },
});
