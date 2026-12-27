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

type IconName = React.ComponentProps<typeof Ionicons>['name'];

const tabs: { id: ParentMainTab; label: string; icon: IconName }[] = [
  { id: 'home', label: 'Trang chủ', icon: 'home-outline' },
  { id: 'lessons', label: 'Giáo án', icon: 'library-outline' },
  { id: 'activity', label: 'Video', icon: 'film-outline' },
  { id: 'profiles', label: 'Cài đặt', icon: 'settings-outline' },
];

const activeIcons: Record<ParentMainTab, IconName> = {
  home: 'home',
  lessons: 'library',
  activity: 'film',
  profiles: 'settings',
};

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
          <View style={styles.startHalo} accessible={false}>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={startLabel === 'Tiếp tục' ? 'Tiếp tục buổi sáng tạo đang mở' : 'Mở luồng sáng tạo'}
              onPress={onStart}
              onFocus={() => setStartFocused(true)}
              onBlur={() => setStartFocused(false)}
              style={({ pressed }) => [styles.startButton, startFocused && styles.focusRing, pressed && styles.startPressed]}
            >
              <Ionicons
                name={startLabel === 'Tiếp tục' ? 'play' : 'camera-outline'}
                size={26}
                color={palette.actionText}
                style={startLabel === 'Tiếp tục' ? styles.playOffset : undefined}
                accessible={false}
              />
            </Pressable>
          </View>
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
        <Ionicons
          name={active ? activeIcons[tab.id] : tab.icon}
          size={24}
          color={active ? palette.violet : palette.muted}
          accessible={false}
        />
        {badge ? <View style={styles.badgeDot} accessible={false} /> : null}
      </View>
      <Text numberOfLines={2} style={[styles.label, active && styles.activeLabel]}>{tab.label}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  bar: {
    height: barHeight,
    flexBasis: barHeight,
    backgroundColor: palette.white,
    borderTopWidth: 1,
    borderTopColor: palette.cardBorder,
    overflow: 'visible',
    shadowColor: palette.violetDeep,
    shadowOffset: { width: 0, height: -4 },
    shadowOpacity: 0.06,
    shadowRadius: 12,
    elevation: 8,
  },
  tabList: {
    height: barHeight,
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: 8,
    paddingVertical: 6,
    overflow: 'visible',
  },
  item: {
    flex: 1,
    minWidth: 0,
    minHeight: 50,
    alignItems: 'center',
    justifyContent: 'center',
    gap: 2,
    borderRadius: radius.s,
    borderWidth: 2,
    borderColor: 'transparent',
  },
  activeItem: { backgroundColor: palette.lavender },
  centerSlot: {
    flex: 1,
    minWidth: 0,
    alignItems: 'center',
    justifyContent: 'center',
    overflow: 'visible',
  },
  startHalo: {
    width: 64,
    height: 64,
    marginTop: -24,
    borderRadius: radius.full,
    borderWidth: 2,
    borderColor: palette.sun,
    backgroundColor: palette.white,
    alignItems: 'center',
    justifyContent: 'center',
    shadowColor: palette.violet,
    shadowOffset: { width: 0, height: 7 },
    shadowOpacity: 0.34,
    shadowRadius: 14,
    elevation: 8,
  },
  startButton: {
    width: 54,
    height: 54,
    borderRadius: radius.full,
    backgroundColor: palette.violet,
    alignItems: 'center',
    justifyContent: 'center',
  },
  playOffset: { marginLeft: 2 },
  startPressed: { backgroundColor: palette.violetDeep },
  focusRing: { borderColor: palette.focus, borderWidth: 3 },
  pressed: { opacity: 0.82 },
  label: { color: palette.muted, fontSize: 12, lineHeight: 15, fontWeight: '700', textAlign: 'center' },
  badgeDot: {
    position: 'absolute',
    top: -2,
    right: -6,
    width: 11,
    height: 11,
    borderRadius: radius.full,
    backgroundColor: palette.dangerFill,
    borderWidth: 2,
    borderColor: palette.white,
  },
  activeLabel: { color: palette.violet, fontWeight: '800' },
});
