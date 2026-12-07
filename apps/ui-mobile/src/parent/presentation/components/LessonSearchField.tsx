import React, { useState } from 'react';
import { StyleSheet, TextInput, TouchableOpacity, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { palette, radius, textSize } from './ui';

/** The search line of the lesson library: always in view, with one tap to empty it. */
export function LessonSearchField({ value, onChange }: { value: string; onChange: (next: string) => void }): React.JSX.Element {
  const [focused, setFocused] = useState(false);

  return (
    <View style={[styles.box, focused && styles.boxFocused]}>
      <Ionicons name="search" size={20} color={palette.muted} accessible={false} />
      <TextInput
        accessibilityLabel="Tìm giáo án"
        value={value}
        onChangeText={onChange}
        onFocus={() => setFocused(true)}
        onBlur={() => setFocused(false)}
        placeholder="Tên bài hoặc chủ đề"
        placeholderTextColor={palette.muted}
        selectionColor={palette.violet}
        returnKeyType="search"
        autoCorrect={false}
        style={styles.input}
      />
      {value ? (
        <TouchableOpacity accessibilityRole="button" accessibilityLabel="Xóa chữ đang tìm" onPress={() => onChange('')} style={styles.clear}>
          <Ionicons name="close-circle" size={20} color={palette.muted} accessible={false} />
        </TouchableOpacity>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  box: { flex: 1, minWidth: 0, minHeight: 52, paddingLeft: 16, paddingRight: 4, borderRadius: radius.full, borderWidth: 2, borderColor: palette.line, backgroundColor: palette.white, flexDirection: 'row', alignItems: 'center', gap: 8 },
  boxFocused: { borderColor: palette.violet },
  input: { flex: 1, minWidth: 0, minHeight: 48, paddingVertical: 8, color: palette.ink, fontSize: textSize.body },
  clear: { width: 48, height: 48, alignItems: 'center', justifyContent: 'center' },
});
