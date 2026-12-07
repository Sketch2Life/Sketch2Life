import React from 'react';
import { StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { quotaCardCopy, type QuotaCardState } from '../../application/parentQuotaCard';
import type { ParentVideoQuota } from '../../domain/types';
import { TextButton, palette, radius, textSize } from './ui';

type Props = {
  quota: ParentVideoQuota | null;
  state: QuotaCardState;
  onOpen: () => void;
  onRetry: () => void;
};

/** The video units left, readable the moment the settings screen opens; the whole card leads to the details. */
export function QuotaSummaryCard({ quota, state, onOpen, onRetry }: Props): React.JSX.Element {
  const copy = quotaCardCopy(quota, state);

  return (
    <View style={styles.wrap}>
      <TouchableOpacity accessibilityRole="button" accessibilityLabel={copy.spoken} onPress={onOpen} activeOpacity={0.88} style={styles.card}>
        <View style={styles.heading}>
          <Ionicons name="videocam-outline" size={22} color={palette.violet} accessible={false} />
          <Text style={styles.title}>Lượt tạo video</Text>
          <Text style={styles.more}>Chi tiết</Text>
          <Ionicons name="chevron-forward" size={18} color={palette.violet} accessible={false} />
        </View>
        {copy.left === null ? <Text style={styles.note}>{copy.note}</Text> : (
          <>
            <View style={styles.valueRow}>
              <Text style={styles.value}>{copy.left}</Text>
              <Text style={styles.unit}>lượt còn lại</Text>
            </View>
            <View style={styles.track}>
              <View style={[styles.progress, { width: `${copy.usedPercent}%` }]} />
            </View>
            <Text style={styles.note}>{copy.used}</Text>
            {copy.note ? <Text style={styles.warning}>{copy.note}</Text> : null}
          </>
        )}
      </TouchableOpacity>
      {state === 'failed' ? <TextButton label="Thử tải lại số lượt" onPress={onRetry} /> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: 4 },
  card: { backgroundColor: palette.lavender, borderRadius: radius.m, padding: 16, gap: 8 },
  heading: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  title: { flex: 1, minWidth: 0, color: palette.ink, fontSize: textSize.body, lineHeight: 20, fontWeight: '800' },
  more: { color: palette.violet, fontSize: textSize.small, lineHeight: 18, fontWeight: '800' },
  valueRow: { flexDirection: 'row', alignItems: 'baseline', gap: 8 },
  value: { color: palette.violetDeep, fontSize: 40, lineHeight: 48, fontWeight: '900' },
  unit: { flexShrink: 1, color: palette.ink, fontSize: textSize.body, lineHeight: 20, fontWeight: '700' },
  track: { height: 8, borderRadius: radius.full, backgroundColor: palette.white, overflow: 'hidden' },
  progress: { height: 8, borderRadius: radius.full, backgroundColor: palette.violet },
  note: { color: palette.muted, fontSize: textSize.small, lineHeight: 18 },
  warning: { color: palette.warning, fontSize: textSize.small, lineHeight: 18, fontWeight: '700' },
});
