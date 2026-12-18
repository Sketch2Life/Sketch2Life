import React from 'react';
import { ActivityIndicator, Image, Pressable, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import type { ParentTopicCardV1 } from '../../domain/types';
import { Notice, PrimaryButton, ScreenFrame, SectionTitle, TextButton, palette, radius } from '../components/ui';
import { getTopicVisual } from '../components/topicVisuals';

type Props = {
  topic: string; selectedTopicId: string; cards: ReadonlyArray<ParentTopicCardV1>;
  loading: boolean; error: string; canContinue: boolean;
  onSelect: (card: ParentTopicCardV1) => void; onTopic: (value: string) => void;
  onRefresh: () => void; onContinue: () => void; onSkip: () => void; onBack: () => void;
};

const CARD_THEMES: Readonly<Record<string, { bg: string; border: string; activeBg: string }>> = {
  professions: { bg: '#FFF8F0', border: '#FFD8B0', activeBg: '#F4ECFF' },
  transport: { bg: '#F1F8FF', border: '#C5E2FF', activeBg: '#F4ECFF' },
  animals: { bg: '#F2FBF5', border: '#BCEAD0', activeBg: '#F4ECFF' },
};

export function TopicScreen(props: Props): React.JSX.Element {
  return (
    <ScreenFrame
      stage={0}
      title="Chọn chủ đề"
      onBack={props.onBack}
      footer={<>
        <PrimaryButton label="Chọn điều bé muốn vẽ" busy={props.loading} disabled={!props.canContinue} onPress={props.onContinue} />
        <TextButton label="Bỏ qua chủ đề" onPress={props.onSkip} />
      </>}
    >
      <View style={styles.heading}>
        <View style={styles.headingTitle}><SectionTitle>Bé muốn khám phá gì?</SectionTitle></View>
        {/* FEAT-113: the three topics are fixed, so there is nothing to shuffle. */}
      </View>
      {props.error ? <Notice text={props.error} tone="error" /> : null}
      {props.loading && props.cards.length === 0 ? (
        <View style={styles.loading}>
          <ActivityIndicator color={palette.violet} />
          <Text style={styles.description}>Đang chọn gợi ý…</Text>
        </View>
      ) : null}

      <View style={styles.list}>
        {props.cards.map((card) => {
          const visual = getTopicVisual(card.topic_id);
          const theme = CARD_THEMES[card.topic_id] ?? { bg: palette.white, border: palette.cardBorder, activeBg: '#F4ECFF' };
          const selected = props.selectedTopicId === card.topic_id && props.topic === card.title_vi;
          return (
            <Pressable
              key={card.topic_id}
              accessibilityRole="button"
              accessibilityState={{ selected }}
              accessibilityLabel={`${card.title_vi}. ${card.description_vi}`}
              onPress={() => props.onSelect(card)}
              style={({ pressed }) => [
                styles.card,
                { backgroundColor: selected ? theme.activeBg : theme.bg, borderColor: selected ? palette.violet : theme.border },
                selected && styles.cardSelected,
                pressed && styles.pressed,
              ]}
            >
              <View style={[styles.imageFrame, { backgroundColor: visual.color }]}>
                {visual.image ? (
                  <Image source={visual.image} resizeMode="cover" style={styles.image} accessible={false} />
                ) : (
                  <Ionicons name={visual.icon} size={36} color={palette.violet} accessible={false} />
                )}
                {selected ? (
                  <View style={styles.starBadge} accessible={false}>
                    <Ionicons name="star" size={13} color={palette.ink} accessible={false} />
                  </View>
                ) : null}
              </View>

              <View style={styles.copy}>
                <Text numberOfLines={1} style={[styles.title, selected && styles.titleSelected]}>{card.title_vi}</Text>
                <Text style={styles.description} numberOfLines={2}>{card.description_vi}</Text>
              </View>

              <View style={[styles.checkCircle, selected && styles.checkCircleSelected]} accessible={false}>
                {selected ? <Ionicons name="checkmark" size={16} color={palette.white} accessible={false} /> : null}
              </View>
            </Pressable>
          );
        })}
      </View>
      <Field label="Chủ đề riêng" value={props.selectedTopicId === 'custom' ? props.topic : ''} onChangeText={props.onTopic} maxLength={120} showCount placeholder="Ví dụ: Khu vườn phép thuật" />
    </ScreenFrame>
  );
}

const styles = StyleSheet.create({
  heading: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  headingTitle: { flex: 1, minWidth: 0 },
  list: { gap: 14 },
  card: {
    flexDirection: 'row',
    alignItems: 'center',
    padding: 10,
    paddingRight: 14,
    borderRadius: radius.m,
    borderWidth: 1.8,
    gap: 14,
    shadowColor: palette.violetDeep,
    shadowOffset: { width: 0, height: 6 },
    shadowOpacity: 0.08,
    shadowRadius: 12,
    elevation: 3,
  },
  cardSelected: {
    borderWidth: 2.5,
    shadowOpacity: 0.16,
    elevation: 5,
  },
  pressed: { opacity: 0.86 },
  imageFrame: {
    width: 124,
    height: 94,
    alignItems: 'center',
    justifyContent: 'center',
    borderRadius: radius.s,
    overflow: 'hidden',
  },
  image: { height: '100%', width: '100%' },
  starBadge: {
    position: 'absolute',
    top: 6,
    right: 6,
    width: 24,
    height: 24,
    borderRadius: radius.full,
    backgroundColor: palette.sun,
    borderWidth: 2,
    borderColor: palette.white,
    alignItems: 'center',
    justifyContent: 'center',
  },
  copy: { flex: 1, minWidth: 0, gap: 4 },
  title: { color: palette.ink, fontSize: 17, lineHeight: 22, fontWeight: '800' },
  titleSelected: { color: palette.violet },
  description: { color: palette.muted, fontSize: 13, lineHeight: 19 },
  checkCircle: {
    width: 26,
    height: 26,
    borderRadius: radius.full,
    borderWidth: 2,
    borderColor: palette.idle,
    backgroundColor: palette.white,
    alignItems: 'center',
    justifyContent: 'center',
  },
  checkCircleSelected: {
    borderColor: palette.violet,
    backgroundColor: palette.violet,
  },
  loading: { alignItems: 'center', flexDirection: 'row', gap: 10 },
});
