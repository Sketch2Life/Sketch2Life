import React from 'react';
import { ActivityIndicator, Image, Pressable, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import type { ParentDrawingSubjectCardV1 } from '../../domain/types';
import { Field, Notice, PrimaryButton, ScreenFrame, SecondaryButton, palette, radius } from '../components/ui';
import { getDrawingSubjectVisual, getTopicVisual } from '../components/topicVisuals';

type Props = {
  topic: string; topicId: string; cards: ReadonlyArray<ParentDrawingSubjectCardV1>;
  generationSource: 'CURATED_CATALOG' | 'CUSTOM_INPUT_REQUIRED' | null; selectedSubject: string;
  customSubject: string; loading: boolean; validating: boolean; error: string;
  validationMessage: string; canContinue: boolean;
  onSelect: (card: ParentDrawingSubjectCardV1) => void; onCustomSubject: (value: string) => void;
  onValidate: () => void; onRefresh: () => void; onContinue: () => void; onBack: () => void;
};

export function DrawingSubjectScreen(props: Props): React.JSX.Element {
  const needsCustomSubject = props.generationSource === 'CUSTOM_INPUT_REQUIRED';
  const topicVisual = getTopicVisual(props.topicId);
  return <ScreenFrame stage={0} title="Bé muốn vẽ gì?" onBack={props.onBack}
    footer={<PrimaryButton label="Tiếp tục" disabled={!props.canContinue || props.loading} onPress={props.onContinue} />}
  >
    <View style={styles.header}>
      <View style={[styles.topicIcon, { backgroundColor: topicVisual.color }]}>
        {topicVisual.image
          ? <Image source={topicVisual.image} resizeMode="cover" style={styles.topicImage} accessible={false} />
          : <Ionicons name={topicVisual.icon} size={22} color={palette.violet} accessible={false} />}
      </View>
      <Text style={styles.topic}>{props.topic}</Text>
      {!needsCustomSubject ? <Pressable accessibilityRole="button" accessibilityLabel="Đổi ba gợi ý đối tượng" onPress={props.onRefresh} disabled={props.loading} style={styles.shuffle}>
        {props.loading ? <ActivityIndicator size="small" color={palette.violet} /> : <Ionicons name="shuffle-outline" size={18} color={palette.violet} accessible={false} />}
        <Text style={styles.shuffleLabel}>Đổi thẻ</Text>
      </Pressable> : null}
    </View>
    {props.error ? <Notice text={props.error} tone="error" /> : null}
    <View style={styles.list}>
      {props.cards.map((card, index) => {
        const selected = props.selectedSubject === card.guide_subject;
        const visual = getDrawingSubjectVisual(card.subject_id, props.topicId, index);
        return <Pressable key={card.subject_id} accessibilityRole="button" accessibilityState={{ selected }} onPress={() => props.onSelect(card)} style={({ pressed }) => [styles.card, selected && styles.selected, pressed && styles.pressed]}>
          <View style={[styles.subjectArtwork, { backgroundColor: visual.backgroundColor }]}>
            <Ionicons name={visual.icon} size={24} color={palette.violet} accessible={false} />
          </View>
          <View style={styles.copy}><Text style={styles.cardTitle}>{card.title_vi}</Text>{card.relation_to_topic_vi ? <Text numberOfLines={2} style={styles.cardSub}>{card.relation_to_topic_vi}</Text> : null}</View>
          {selected ? <Ionicons name="checkmark-circle" size={24} color={palette.violet} accessible={false} /> : null}
        </Pressable>;
      })}
    </View>
    <Field
      label={needsCustomSubject ? 'Nhập thứ bé muốn vẽ' : 'Bé muốn vẽ thứ khác?'}
      value={props.customSubject}
      onChangeText={props.onCustomSubject} maxLength={120} showCount
      placeholder={needsCustomSubject ? 'Ví dụ: con vật bé thích' : 'Ví dụ: con hươu'}
      returnKeyType="done"
    />
    {needsCustomSubject || props.customSubject.trim().length > 0
      ? <SecondaryButton label={props.validating ? 'Đang kiểm tra…' : 'Kiểm tra chủ đề'} disabled={props.validating || props.customSubject.trim().length < 2} onPress={props.onValidate} />
      : null}
    {props.validationMessage ? <Notice text={props.validationMessage} tone={props.canContinue ? 'success' : 'warning'} /> : null}
  </ScreenFrame>;
}

const styles = StyleSheet.create({
  header: { alignItems: 'center', flexDirection: 'row', gap: 12 },
  topicIcon: { alignItems: 'center', borderRadius: 12, height: 44, justifyContent: 'center', overflow: 'hidden', width: 44 },
  topicImage: { height: '100%', width: '100%' },
  topic: { flex: 1, minWidth: 0, color: palette.ink, fontSize: 18, lineHeight: 24, fontWeight: '800' },
  shuffle: { alignItems: 'center', backgroundColor: palette.lavender, borderRadius: radius.full, flexDirection: 'row', gap: 6, minHeight: 48, justifyContent: 'center', paddingHorizontal: 14 },
  shuffleLabel: { color: palette.violetDeep, fontSize: 13, fontWeight: '800' },
  list: { gap: 10 },
  card: { alignItems: 'center', backgroundColor: palette.white, borderColor: 'transparent', borderRadius: radius.m, borderWidth: 2, flexDirection: 'row', gap: 12, minHeight: 72, paddingHorizontal: 12, paddingVertical: 10 },
  selected: { backgroundColor: palette.lavender, borderColor: palette.violet },
  pressed: { opacity: 0.82 },
  subjectArtwork: { alignItems: 'center', borderRadius: 12, height: 46, justifyContent: 'center', width: 46 },
  copy: { flex: 1, minWidth: 0, gap: 2 },
  cardTitle: { color: palette.ink, fontSize: 15, lineHeight: 20, fontWeight: '800' },
  cardSub: { color: palette.muted, fontSize: 13, lineHeight: 18 },
});
