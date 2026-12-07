import React, { useState } from 'react';
import { Pressable, StyleSheet, Text, useWindowDimensions, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { palette, radius } from '../components/ui';

export type ParentMainTab = 'home' | 'lessons' | 'activity' | 'profiles';

type Props = {
  activeTab: ParentMainTab;
  onNavigate: (tab: ParentMainTab) => void;
  /** FEAT-115 rev 4: tabs with something waiting for an answer get a red dot. */
  badges?: Partial<Record<ParentMainTab, boolean>>;
  onStart: () => void;
  startLabel: 'Bắt đầu' | 'Tiếp tục';
};

const tabs: { id: ParentMainTab; label: string; icon: React.ComponentProps<typeof Ionicons>['name'] }[] = [
  { id: 'home', label: 'Trang chủ', icon: 'home-outline' },
  { id: 'lessons', label: 'Giáo án', icon: 'library-outline' },
  { id: 'activity', label: 'Video', icon: 'film-outline' },
  { id: 'profiles', label: 'Cài đặt', icon: 'settings-outline' },
];

const barHeight = 64;

export function ParentBottomBar({ activeTab, onNavigate, onStart, startLabel, badges = {} }: Props): React.JSX.Element {
  const [startFocused, setStartFocused] = useState(false);
  const { bottom, left, right } = useSafeAreaInsets();
  const { fontScale } = useWindowDimensions();
  const contentHeight = Math.max(barHeight, Math.ceil(48 + 18 * fontScale));
  const totalBarHeight = contentHeight + bottom;

  return (
    <View style={[styles.bar, { height: totalBarHeight, flexBasis: totalBarHeight, paddingLeft: left, paddingRight: right }]}>
      <View style={[styles.tabList, { height: contentHeight }]} accessibilityRole="tablist">
        {tabs.slice(0, 2).map((tab) => (
          <ParentBottomBarItem key={tab.id} tab={tab} active={activeTab === tab.id} badge={Boolean(badges[tab.id])} onNavigate={onNavigate} />
        ))}
        <View style={styles.centerSlot} accessible={false}>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={startLabel === 'Tiếp tục' ? 'Tiếp tục buổi sáng tạo đang mở' : 'Mở luồng sáng tạo'}
            onPress={onStart}
            onFocus={() => setStartFocused(true)}
            onBlur={() => setStartFocused(false)}
            style={({ pressed }) => [styles.startButton, startFocused && styles.focusRing, pressed && styles.startPressed]}
          >
            <Ionicons name={startLabel === 'Tiếp tục' ? 'play' : 'camera-outline'} size={26} color={palette.actionText} accessible={false} />
          </Pressable>
        </View>
        {tabs.slice(2).map((tab) => (
          <ParentBottomBarItem key={tab.id} tab={tab} active={activeTab === tab.id} badge={Boolean(badges[tab.id])} onNavigate={onNavigate} />
        ))}
      </View>
    </View>
  );
}

function ParentBottomBarItem({
  tab,
  active,
  badge,
  onNavigate,
}: {
  tab: (typeof tabs)[number];
  active: boolean;
  badge: boolean;
  onNavigate: Props['onNavigate'];
}): React.JSX.Element {
  const [focused, setFocused] = useState(false);

  return (
    <Pressable
      accessibilityRole="tab"
      accessibilityLabel={badge ? `${tab.label}, có mục mới` : tab.label}
      accessibilityState={{ selected: active }}
      onPress={() => onNavigate(tab.id)}
      onFocus={() => setFocused(true)}
      onBlur={() => setFocused(false)}
      style={({ pressed }) => [styles.item, active && styles.activeItem, focused && styles.focusRing, pressed && styles.pressed]}
    >
      <View>
        <Ionicons name={active && tab.id === 'home' ? 'home' : tab.icon} size={24} color={active ? palette.violet : palette.muted} accessible={false} />
        {badge ? <View style={styles.badgeDot} accessible={false} /> : null}
      </View>
      <Text numberOfLines={2} style={[styles.label, active && styles.activeLabel]}>{tab.label}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  bar: { height: barHeight, flexBasis: barHeight, backgroundColor: palette.white, borderTopWidth: 1, borderTopColor: palette.line },
  tabList: { height: barHeight, flexDirection: 'row', alignItems: 'center', paddingHorizontal: 8, paddingVertical: 6 },
  item: { flex: 1, minWidth: 0, minHeight: 50, alignItems: 'center', justifyContent: 'center', gap: 2, borderRadius: radius.s, borderWidth: 2, borderColor: 'transparent' },
  activeItem: { backgroundColor: palette.lavender },
  centerSlot: { flex: 1, minWidth: 0, alignItems: 'center', justifyContent: 'center' },
  startButton: { width: 52, height: 52, borderRadius: radius.full, backgroundColor: palette.violet, alignItems: 'center', justifyContent: 'center' },
  startPressed: { opacity: 0.82 },
  focusRing: { borderColor: palette.focus, borderWidth: 3 },
  pressed: { opacity: 0.82 },
  label: { color: palette.muted, fontSize: 12, lineHeight: 15, fontWeight: '700', textAlign: 'center' },
  badgeDot: { position: 'absolute', top: -2, right: -6, width: 11, height: 11, borderRadius: radius.full, backgroundColor: palette.dangerFill, borderWidth: 2, borderColor: palette.white },
  activeLabel: { color: palette.violet, fontWeight: '800' },
});
