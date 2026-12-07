import React from 'react';
import { Pressable, StyleSheet, Text, TextInput, TouchableOpacity, View } from 'react-native';
import type { ParentSubjectRoleV1 } from '../../domain/types';
import { palette, SwitchIndicator } from '../components/ui';

type Props = {
  role: ParentSubjectRoleV1;
  onRename: (label: string) => void;
  onToggle: () => void;
  onMakeMain: () => void;
};

/** One non-main object of the drawing: editable name, "use in story" switch, promote button. */
export function SecondarySubjectRow({ role, onRename, onToggle, onMakeMain }: Props): React.JSX.Element {
  const used = role.role === 'secondary';
  return (
    <View style={[styles.row, !used && styles.rowOff]}>
      <TextInput
        accessibilityLabel={`Tên vật: ${role.label}`}
        value={role.label}
        onChangeText={onRename}
        maxLength={100}
        placeholder="Tên vật"
        placeholderTextColor={palette.muted}
        style={styles.input}
      />
      <View style={styles.controls}>
        <Pressable
          accessibilityRole="switch"
          accessibilityLabel={`Dùng ${role.label} trong truyện`}
          accessibilityState={{ checked: used }}
          onPress={onToggle}
          style={({ pressed }) => [styles.switchWrap, pressed && styles.switchPressed]}
        >
          <SwitchIndicator checked={used} />
          <Text style={styles.switchLabel}>Dùng trong truyện</Text>
        </Pressable>
        <TouchableOpacity
          accessibilityRole="button"
          accessibilityLabel={`Đặt ${role.label} làm chủ thể chính`}
          onPress={onMakeMain}
          style={styles.promote}
        >
          <Text style={styles.promoteLabel}>Đặt làm chủ thể chính</Text>
        </TouchableOpacity>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  row: { gap: 8, padding: 12, borderRadius: 12, backgroundColor: '#F8F3FF' },
  rowOff: { backgroundColor: '#F3EEF7' },
  input: {
    minHeight: 48, borderRadius: 12, borderWidth: 1.2, borderColor: palette.line,
    backgroundColor: '#fff', paddingHorizontal: 12, color: palette.ink, fontSize: 14,
  },
  controls: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 8, flexWrap: 'wrap' },
  switchWrap: { flexDirection: 'row', alignItems: 'center', gap: 8, minHeight: 48, paddingHorizontal: 4 },
  switchPressed: { opacity: 0.84 },
  switchLabel: { color: palette.muted, fontSize: 13, fontWeight: '700' },
  promote: { minHeight: 48, borderRadius: 12, paddingHorizontal: 12, alignItems: 'center', justifyContent: 'center', backgroundColor: '#EFE6FB' },
  promoteLabel: { color: palette.violet, fontSize: 13, fontWeight: '800' },
});
