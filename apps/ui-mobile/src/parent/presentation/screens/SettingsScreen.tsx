import React from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { Card, ScreenFrame, SwitchIndicator } from '../components/ui';

type Props = {
  sketchGuideEnabled: boolean;
  onSketchGuideEnabled: (enabled: boolean) => void;
  onBack: () => void;
};

export function SettingsScreen(props: Props): React.JSX.Element {
  return (
    <ScreenFrame title="Trong buổi vẽ" onBack={props.onBack} safeAreaEdges={['top', 'right', 'left']}>
      <View style={styles.group}>
        <Card style={styles.settingCard}>
          <Pressable
            accessibilityRole="switch"
            accessibilityLabel="Gợi ý nét vẽ"
            accessibilityHint="Bật hoặc tắt gợi ý nét vẽ trong buổi này"
            accessibilityState={{ checked: props.sketchGuideEnabled }}
            onPress={() => props.onSketchGuideEnabled(!props.sketchGuideEnabled)}
            style={({ pressed }) => [styles.preferenceRow, pressed && styles.preferencePressed]}
          >
            <View style={[styles.rowIcon, styles.guideIcon]}><Ionicons name="color-wand-outline" size={19} color="#7435D5" accessible={false} /></View>
            <View style={styles.rowCopy}>
              <Text style={styles.rowTitle}>Gợi ý nét vẽ</Text>
            </View>
            <SwitchIndicator checked={props.sketchGuideEnabled} />
          </Pressable>
          <View style={styles.localOnlyNote}>
            <Ionicons name="information-circle-outline" size={17} color="#7435D5" accessible={false} />
            <Text style={styles.localOnlyText}>Chỉ cho buổi này, chưa lưu vào tài khoản.</Text>
          </View>
        </Card>
      </View>

    </ScreenFrame>
  );
}

const styles = StyleSheet.create({
  group: { gap: 7 },
  settingCard: { gap: 13, backgroundColor: '#FFFEFF', borderColor: '#E8DDF1', borderWidth: 1.2, borderRadius: 20 },
  preferenceRow: { minHeight: 52, flexDirection: 'row', alignItems: 'center', gap: 10 },
  preferencePressed: { opacity: 0.84 },
  rowIcon: { width: 38, height: 38, borderRadius: 12, alignItems: 'center', justifyContent: 'center', backgroundColor: '#F1E7FF' },
  guideIcon: { backgroundColor: '#F1E7FF' },
  rowCopy: { flex: 1, minWidth: 0, gap: 2 },
  rowTitle: { color: '#332342', fontSize: 13, lineHeight: 18, fontWeight: '800', flexShrink: 1 },
  localOnlyNote: { minHeight: 43, paddingHorizontal: 10, paddingVertical: 8, borderRadius: 12, flexDirection: 'row', alignItems: 'flex-start', gap: 7, backgroundColor: '#F1E7FF' },
  localOnlyText: { flex: 1, color: '#54239A', fontSize: 13, lineHeight: 18 },
});
