import React, { useEffect, useMemo, useState } from 'react';
import { StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { waitChecklist } from '../../application/videoWait';
import { loadTicks, saveTicks } from '../../infrastructure/device/videoWaitStorage';
import { Card, SectionTitle, palette, radius } from './ui';

type Props = {
  runId: string;
  activity: { title?: string | null; instructions_text?: string | null } | null;
};

/**
 * "Trong lúc chờ": a short outdoor checklist from the adult's own activity. The ticks stay on this device.
 * Nothing here talks to the server, so the screen costs no request while the video is made.
 */
export function WhileYouWaitSection({ runId, activity }: Props): React.JSX.Element {
  const items = useMemo(() => waitChecklist(activity), [activity]);
  const [ticked, setTicked] = useState<string[]>([]);

  useEffect(() => {
    let alive = true;
    void loadTicks(runId).then((ticks) => {
      if (alive) setTicked(ticks);
    });
    return () => {
      alive = false;
    };
  }, [runId]);

  function toggle(id: string): void {
    const next = ticked.includes(id) ? ticked.filter((item) => item !== id) : [...ticked, id];
    setTicked(next);
    void saveTicks(runId, next);
  }

  const done = items.filter((item) => ticked.includes(item.id)).length;
  const progress = items.length > 0 ? Math.round((done / items.length) * 100) : 0;
  return (
    <Card style={styles.card}>
      <View style={styles.headerRow}>
        <SectionTitle>Trong lúc chờ</SectionTitle>
        <View style={styles.counterPill}>
          <Text style={styles.counterText}>{done}/{items.length}</Text>
        </View>
      </View>
      <Text style={styles.hint}>Cùng bé thử vài việc nhỏ ngoài trời nhé.</Text>
      <View style={styles.progressTrack} accessible={false}>
        <View style={[styles.progressFill, { width: `${progress}%` }]} />
      </View>
      {items.map((item) => {
        const checked = ticked.includes(item.id);
        return (
          <TouchableOpacity
            key={item.id}
            accessibilityRole="checkbox"
            accessibilityState={{ checked }}
            onPress={() => toggle(item.id)}
            activeOpacity={0.85}
            style={[styles.row, checked ? styles.rowChecked : null]}
          >
            <View style={[styles.checkCircle, checked && styles.checkCircleDone]} accessible={false}>
              {checked ? <Ionicons name="checkmark" size={14} color={palette.actionText} accessible={false} /> : null}
            </View>
            <Text style={[styles.label, checked ? styles.labelChecked : null]}>{item.label}</Text>
          </TouchableOpacity>
        );
      })}
    </Card>
  );
}

const styles = StyleSheet.create({
  card: { gap: 10, minWidth: 0 },
  headerRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 8 },
  counterPill: { paddingHorizontal: 10, paddingVertical: 4, borderRadius: radius.full, backgroundColor: palette.leafSoft },
  counterText: { color: palette.success, fontSize: 13, lineHeight: 16, fontWeight: '800' },
  hint: { color: palette.muted, fontSize: 13, lineHeight: 18 },
  progressTrack: { height: 6, borderRadius: radius.full, backgroundColor: palette.line, overflow: 'hidden' },
  progressFill: { height: 6, borderRadius: radius.full, backgroundColor: palette.leafBorder },
  row: { flexDirection: 'row', alignItems: 'center', gap: 10, minHeight: 48, paddingVertical: 10, paddingHorizontal: 12, borderRadius: radius.s, borderWidth: 1.2, borderColor: palette.line, backgroundColor: palette.white },
  rowChecked: { backgroundColor: palette.leafSoft, borderColor: palette.leafBorder },
  checkCircle: { width: 22, height: 22, borderRadius: radius.full, borderWidth: 2, borderColor: palette.fieldBorder, backgroundColor: palette.white, alignItems: 'center', justifyContent: 'center' },
  checkCircleDone: { borderColor: palette.success, backgroundColor: palette.success },
  label: { flex: 1, color: palette.ink, fontSize: 14, lineHeight: 20, fontWeight: '600', minWidth: 0 },
  labelChecked: { color: palette.muted, textDecorationLine: 'line-through' },
});
