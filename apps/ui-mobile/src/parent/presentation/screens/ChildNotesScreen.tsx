import React from 'react';
import { ActivityIndicator, StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import {
  CONTEXT_TEXT_MAX_CHARS,
  contextKindLabel,
  formatFamilyDate,
  type ContextEntryKind,
} from '../../application/parentFamily';
import { Card, Field, Notice, PrimaryButton, ScreenFrame, SectionTitle, palette, radius, textSize } from '../components/ui';
import type { ChildNotesState } from '../navigation/useChildNotes';

type Props = { childName: string; notes: ChildNotesState; onBack: () => void };

const kinds: { kind: ContextEntryKind; icon: React.ComponentProps<typeof Ionicons>['name'] }[] = [
  { kind: 'OBSERVATION', icon: 'eye-outline' },
  { kind: 'ACHIEVEMENT', icon: 'star-outline' },
  { kind: 'OUTSIDE_EXPERIENCE', icon: 'compass-outline' },
];

function Chip({ label, selected, onPress, icon }: {
  label: string;
  selected: boolean;
  onPress: () => void;
  icon?: React.ComponentProps<typeof Ionicons>['name'];
}): React.JSX.Element {
  return (
    <TouchableOpacity
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ selected }}
      onPress={onPress}
      activeOpacity={0.85}
      style={[styles.chip, selected && styles.chipOn]}
    >
      {icon ? <Ionicons name={icon} size={16} color={selected ? palette.actionText : palette.violetDeep} accessible={false} /> : null}
      <Text style={[styles.chipText, selected && styles.chipTextOn]}>{label}</Text>
    </TouchableOpacity>
  );
}

export function ChildNotesScreen({ childName, notes, onBack }: Props): React.JSX.Element {
  const firstLoad = notes.loading && !notes.loaded;
  return (
    <ScreenFrame title={`Ghi chú về ${childName}`} onBack={onBack} safeAreaEdges={['top', 'right', 'left']}>
      {notes.error ? <Notice text={notes.error} tone="error" actionLabel="Tải lại" onAction={notes.reload} /> : null}

      {firstLoad ? (
        <View style={styles.center} accessibilityRole="progressbar" accessibilityLabel="Đang tải ghi chú"><ActivityIndicator color={palette.violet} /></View>
      ) : null}

      {notes.loaded ? (
        <>
          <SectionTitle>Điều bố mẹ ghi lại</SectionTitle>
          {notes.entriesError ? <Notice text={notes.entriesError} tone="error" actionLabel="Tải lại ghi chú" onAction={notes.reload} /> : null}
          {notes.entriesLoaded ? <>
          <Card style={styles.card}>
            <View style={styles.chips}>
              {kinds.map(({ kind, icon }) => (
                <Chip key={kind} icon={icon} label={contextKindLabel[kind]} selected={notes.entryKind === kind} onPress={() => notes.setEntryKind(kind)} />
              ))}
            </View>
            <Field
              label="Ghi nhanh"
              value={notes.entryText}
              onChangeText={notes.setEntryText}
              multiline
              textAlignVertical="top"
              placeholder="Hôm nay bé tự vẽ được con mèo"
              maxLength={CONTEXT_TEXT_MAX_CHARS + 50}
            />
            <Text style={[styles.counter, notes.entryInvalid && styles.over]}>
              {notes.entryInvalid ? `Quá ${notes.entryText.length - CONTEXT_TEXT_MAX_CHARS} ký tự` : `Còn ${CONTEXT_TEXT_MAX_CHARS - notes.entryText.length} ký tự`}
            </Text>
            <PrimaryButton
              label={notes.entrySaving ? 'Đang lưu…' : 'Thêm ghi chú'}
              busy={notes.entrySaving}
              icon="add"
              disabled={!notes.canAddEntry}
              onPress={notes.addEntry}
            />
          </Card>

          {notes.entries.length === 0 ? (
            <Text style={styles.quiet}>Chưa có ghi chú nào. Một dòng ngắn cũng giúp truyện của bé sát với bé hơn.</Text>
          ) : (
            <Card style={styles.list}>
              {notes.entries.map((entry, index) => (
                <View key={entry.context_entry_id} style={[styles.entry, index > 0 && styles.entryDivider]}>
                  <Text style={styles.entryKind}>{contextKindLabel[entry.entry_kind]}</Text>
                  <Text style={styles.entryText}>{entry.short_text}</Text>
                  <Text style={styles.entryDate}>{formatFamilyDate(entry.approximate_date ?? entry.created_at)}</Text>
                </View>
              ))}
            </Card>
          )}
          </> : null}
        </>
      ) : null}
    </ScreenFrame>
  );
}

const styles = StyleSheet.create({
  center: { paddingVertical: 36, alignItems: 'center' },
  card: { gap: 12, borderRadius: radius.m },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  chip: { minHeight: 48, flexDirection: 'row', alignItems: 'center', gap: 6, paddingHorizontal: 14, borderRadius: radius.full, backgroundColor: palette.lavender },
  chipOn: { backgroundColor: palette.violet },
  chipText: { color: palette.violetDeep, fontSize: textSize.small, fontWeight: '700' },
  chipTextOn: { color: palette.actionText },
  counter: { alignSelf: 'flex-end', color: palette.muted, fontSize: textSize.small },
  over: { color: palette.error, fontSize: textSize.small, fontWeight: '800' },
  quiet: { color: palette.muted, fontSize: textSize.body, lineHeight: 22, paddingHorizontal: 4 },
  list: { padding: 0, overflow: 'hidden' },
  entry: { gap: 3, padding: 16 },
  entryDivider: { borderTopWidth: 1, borderTopColor: palette.line },
  entryKind: { color: palette.violetDeep, fontSize: textSize.small, fontWeight: '800' },
  entryText: { color: palette.ink, fontSize: textSize.body, lineHeight: 22 },
  entryDate: { color: palette.muted, fontSize: textSize.small },
});
