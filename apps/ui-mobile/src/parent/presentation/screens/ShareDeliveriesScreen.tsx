import React from 'react';
import { ActivityIndicator, StyleSheet, Text, View } from 'react-native';
import { formatShareDate } from '../../application/parentShares';
import { CrayonBadge } from '../components/CrayonBadge';
import { Card, Notice, ScreenFrame, SecondaryButton, palette, radius, textSize } from '../components/ui';
import type { ShareDeliveriesState } from '../navigation/useProfileShares';

type Props = { childName: string; deliveries: ShareDeliveriesState; onBack: () => void };

/** Lessons the teacher taught this child, newest first. A closed share keeps its history but adds no new lessons. */
export function ShareDeliveriesScreen({ childName, deliveries, onBack }: Props): React.JSX.Element {
  return (
    <ScreenFrame title={`Bài đã dạy ${childName}`} onBack={onBack} safeAreaEdges={['top', 'right', 'left']}>
      <ShareDeliveriesContent deliveries={deliveries} />
    </ScreenFrame>
  );
}

/** FEAT-115: the taught lessons without a frame, so the teacher screen can hold them. */
export function ShareDeliveriesContent({ deliveries }: Pick<Props, 'deliveries'>): React.JSX.Element {
  const empty = deliveries.loaded && deliveries.lessons.length === 0 && !deliveries.error;
  return (
    <>
      {deliveries.error ? <Notice text={deliveries.error} tone="error" actionLabel="Tải lại" onAction={deliveries.reload} /> : null}
      {!deliveries.loaded && deliveries.loading ? (
        <View style={styles.center} accessibilityLabel="Đang tải bài đã dạy" accessibilityRole="progressbar"><ActivityIndicator color={palette.violet} /></View>
      ) : null}

      {deliveries.lessons.length > 0 ? (
        <Card style={styles.card}>
          {deliveries.lessons.map((lesson, index) => (
            <View key={lesson.key} style={[styles.row, index > 0 && styles.divider]}>
              <CrayonBadge seed={lesson.title ?? lesson.key} icon="book-outline" />
              <View style={styles.body}>
                <Text style={styles.title}>{lesson.title ?? 'Bài học không có tên'}</Text>
                <Text style={styles.when}>{`Dạy ngày ${formatShareDate(lesson.delivered_at)}`}</Text>
                {lesson.ended ? <Text style={styles.ended}>Chia sẻ đã kết thúc</Text> : null}
              </View>
            </View>
          ))}
        </Card>
      ) : null}

      {empty ? (
        <Card style={styles.emptyCard}>
          <CrayonBadge seed="empty-lessons" icon="book-outline" size={64} />
          <Text style={styles.emptyTitle}>Chưa có bài nào</Text>
          <Text style={styles.emptyBody}>
            {deliveries.hasOpenShare
              ? 'Khi giáo viên dạy một bài cho bé, bài đó sẽ hiện ở đây.'
              : 'Bạn cần chia sẻ hồ sơ của bé với giáo viên trước. Sau đó các bài giáo viên dạy sẽ hiện ở đây.'}
          </Text>
          <SecondaryButton label="Tải lại" disabled={deliveries.loading} onPress={deliveries.reload} />
        </Card>
      ) : null}
    </>
  );
}

const styles = StyleSheet.create({
  card: { padding: 0, overflow: 'hidden', borderRadius: radius.m },
  row: { flexDirection: 'row', gap: 14, padding: 16, alignItems: 'center' },
  divider: { borderTopWidth: 1, borderTopColor: palette.line },
  body: { flex: 1, minWidth: 0, gap: 2 },
  title: { color: palette.ink, fontSize: textSize.body + 1, fontWeight: '800', lineHeight: 22 },
  when: { color: palette.muted, fontSize: textSize.small, lineHeight: 18 },
  ended: { color: palette.violetDeep, fontSize: textSize.small, lineHeight: 18, fontWeight: '700' },
  center: { paddingVertical: 36, alignItems: 'center' },
  emptyCard: { alignItems: 'center', gap: 12, paddingVertical: 28, paddingHorizontal: 22 },
  emptyTitle: { color: palette.ink, fontSize: textSize.section, fontWeight: '800', textAlign: 'center' },
  emptyBody: { color: palette.muted, fontSize: textSize.body, lineHeight: 22, textAlign: 'center', maxWidth: 300 },
});
