import React from 'react';
import { Image, Pressable, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import type { ParentDrawingSubjectCardV1 } from '../../domain/types';
import { Field, Notice, PrimaryButton, ScreenFrame, SecondaryButton, palette, radius } from '../components/ui';
import { SubjectSticker } from '../components/SubjectSticker';
import { getTopicVisual } from '../components/topicVisuals';

type Props = {
  topic: string; topicId: string; cards: ReadonlyArray<ParentDrawingSubjectCardV1>;
  generationSource: 'CURATED_CATALOG' | 'CUSTOM_INPUT_REQUIRED' | null; selectedSubject: string;
  customSubject: string; loading: boolean; validating: boolean; error: string;
  validationMessage: string; canContinue: boolean;
  onSelect: (card: ParentDrawingSubjectCardV1) => void; onCustomSubject: (value: string) => void;
  onValidate: () => void; onRefresh: () => void; onContinue: () => void; onBack: () => void;
};

const TOPIC_BANNER_THEMES: Readonly<Record<string, { bg: string; border: string; accent: string }>> = {
  professions: { bg: '#FFF7EE', border: '#FFD8B0', accent: '#C85E0E' },
  transport: { bg: '#EEF7FF', border: '#C2E0FF', accent: '#1F6FD6' },
  animals: { bg: '#EEFAF2', border: '#B9E8CE', accent: '#18824D' },
};

export function DrawingSubjectScreen(props: Props): React.JSX.Element {
  const needsCustomSubject = props.generationSource === 'CUSTOM_INPUT_REQUIRED';
  const topicVisual = getTopicVisual(props.topicId);
  const bannerTheme = TOPIC_BANNER_THEMES[props.topicId] ?? { bg: '#F6F0FF', border: palette.lavenderDeep, accent: palette.violet };
  return (
    <ScreenFrame
      stage={0}
      title="Bé muốn vẽ gì?"
      onBack={props.onBack}
      footer={<PrimaryButton label="Tiếp tục" disabled={!props.canContinue || props.loading} onPress={props.onContinue} />}
    >
      <View style={[styles.header, { backgroundColor: bannerTheme.bg, borderColor: bannerTheme.border }]}>
        <View style={[styles.topicIcon, { backgroundColor: topicVisual.color }]}>
          {topicVisual.image ? (
            <Image source={topicVisual.image} resizeMode="cover" style={styles.topicImage} accessible={false} />
          ) : (
            <Ionicons name={topicVisual.icon} size={22} color={palette.violet} accessible={false} />
          )}
        </View>
        <View style={styles.topicMeta}>
          <Text style={[styles.topicCaption, { color: bannerTheme.accent }]}>Chủ đề đang chọn</Text>
          <Text style={styles.topic} numberOfLines={1}>{props.topic}</Text>
        </View>
        {/* FEAT-113: a topic lists all of its fixed subjects, so there is nothing to shuffle. */}
      </View>
      {props.error ? <Notice text={props.error} tone="error" /> : null}

      {/* 2-column sticker grid (Redesign v2) */}
      <View style={styles.grid}>
        {props.cards.map((card, index) => {
          const selected = props.selectedSubject === card.guide_subject;
          return (
            <Pressable
              key={card.subject_id}
              accessibilityRole="button"
              accessibilityState={{ selected }}
              onPress={() => props.onSelect(card)}
              style={({ pressed }) => [styles.card, selected && styles.selected, pressed && styles.pressed]}
            >
              {selected ? (
                <View style={styles.checkBadge} accessible={false}>
                  <Ionicons name="checkmark" size={14} color={palette.actionText} accessible={false} />
                </View>
              ) : null}
              <SubjectSticker
                subjectId={card.subject_id}
                topicId={props.topicId}
                title={card.title_vi}
                index={index}
                size={76}
              />
              <Text numberOfLines={2} style={styles.cardTitle}>{card.title_vi}</Text>
              {card.relation_to_topic_vi ? (
                <Text numberOfLines={2} style={styles.cardSub}>{card.relation_to_topic_vi}</Text>
              ) : null}
            </Pressable>
          );
        })}

        {props.cards.length > 0 && props.cards.length % 2 === 1 ? (
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Đổi gợi ý khác"
            disabled={props.loading}
            onPress={props.onRefresh}
            style={({ pressed }) => [styles.card, styles.refreshCard, pressed && styles.pressed]}
          >
            <View style={styles.refreshCircle} accessible={false}>
              <Ionicons name="shuffle" size={28} color={palette.violet} accessible={false} />
            </View>
            <Text style={styles.refreshTitle}>Đổi gợi ý khác</Text>
            <Text style={styles.cardSub}>Xem thêm chủ thể khác cùng chủ đề</Text>
          </Pressable>
        ) : null}
      </View>

      <View style={styles.customCard}>
        <Field
          label={needsCustomSubject ? 'Nhập thứ bé muốn vẽ' : 'Bé muốn vẽ thứ khác?'}
          value={props.customSubject}
          onChangeText={props.onCustomSubject}
          maxLength={120} showCount
          placeholder={needsCustomSubject ? 'Ví dụ: con vật bé thích' : 'Ví dụ: con hươu'}
          returnKeyType="done"
        />
        {needsCustomSubject || props.customSubject.trim().length > 0 ? (
          <SecondaryButton
            label={props.validating ? 'Đang kiểm tra…' : 'Kiểm tra chủ đề'}
            disabled={props.validating || props.customSubject.trim().length < 2}
            onPress={props.onValidate}
          />
        ) : null}
        {props.validationMessage ? (
          <Notice text={props.validationMessage} tone={props.canContinue ? 'success' : 'warning'} />
        ) : null}
      </View>
    </ScreenFrame>
  );
}

const styles = StyleSheet.create({
  header: {
    alignItems: 'center',
    flexDirection: 'row',
    gap: 12,
    padding: 10,
    paddingRight: 12,
    borderRadius: radius.m,
    borderWidth: 1.5,
    shadowColor: palette.violetDeep,
    shadowOffset: { width: 0, height: 3 },
    shadowOpacity: 0.06,
    shadowRadius: 8,
    elevation: 2,
  },
  topicIcon: {
    alignItems: 'center',
    borderRadius: radius.s,
    borderWidth: 2,
    borderColor: palette.white,
    height: 48,
    justifyContent: 'center',
    overflow: 'hidden',
    width: 60,
  },
  topicImage: { height: '100%', width: '100%' },
  topicMeta: { flex: 1, minWidth: 0, gap: 1 },
  topicCaption: { fontSize: 13, lineHeight: 17, fontWeight: '700' },
  topic: { color: palette.ink, fontSize: 18, lineHeight: 23, fontWeight: '800' },
  grid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    justifyContent: 'space-between',
    rowGap: 12,
  },
  card: {
    width: '48.2%',
    alignItems: 'center',
    backgroundColor: palette.white,
    borderColor: palette.line,
    borderRadius: radius.m,
    borderWidth: 1.5,
    gap: 8,
    minHeight: 132,
    paddingHorizontal: 10,
    paddingVertical: 14,
    shadowColor: palette.violetDeep,
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.06,
    shadowRadius: 10,
    elevation: 2,
  },
  selected: {
    backgroundColor: '#F4ECFF',
    borderColor: palette.violet,
    borderWidth: 2.5,
    shadowOpacity: 0.16,
    elevation: 4,
  },
  pressed: { opacity: 0.86 },
  checkBadge: {
    position: 'absolute',
    top: 8,
    right: 8,
    width: 24,
    height: 24,
    borderRadius: radius.full,
    backgroundColor: palette.violet,
    alignItems: 'center',
    justifyContent: 'center',
  },
  cardTitle: { width: '100%', color: palette.ink, fontSize: 15, lineHeight: 20, fontWeight: '800', textAlign: 'center' },
  cardSub: { width: '100%', color: palette.muted, fontSize: 13, lineHeight: 18, textAlign: 'center' },
  refreshCard: {
    backgroundColor: '#F7F2FF',
    borderColor: palette.lavenderDeep,
    borderStyle: 'dashed',
    justifyContent: 'center',
  },
  refreshCircle: {
    width: 62,
    height: 62,
    borderRadius: radius.full,
    backgroundColor: palette.white,
    borderWidth: 1.5,
    borderColor: palette.lavenderDeep,
    alignItems: 'center',
    justifyContent: 'center',
  },
  refreshTitle: { width: '100%', color: palette.violet, fontSize: 15, lineHeight: 20, fontWeight: '800', textAlign: 'center' },
  customCard: {
    backgroundColor: palette.white,
    borderRadius: radius.m,
    borderWidth: 1.5,
    borderColor: palette.lavender,
    padding: 14,
    gap: 10,
    shadowColor: palette.violetDeep,
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.05,
    shadowRadius: 10,
    elevation: 2,
  },
});
