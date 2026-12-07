import React from 'react';
import { StyleSheet, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import Svg, { Path } from 'react-native-svg';
import { palette } from './ui';

/**
 * A badge that looks drawn with a crayon: an uneven outline around a soft fill. The tint comes from a stable key,
 * so one group or one teacher keeps its colour from visit to visit. Colours are pairs that already read on cream and white.
 */
const crayons = [
  { fill: '#F1E7FF', line: '#7435D5' },
  { fill: '#FFF0C2', line: '#B07A00' },
  { fill: '#DDF3E7', line: '#1B7A4B' },
  { fill: '#FFE3DC', line: '#B4472E' },
] as const;

function tintFor(key: string): (typeof crayons)[number] {
  let hash = 0;
  for (let index = 0; index < key.length; index += 1) hash = (hash * 31 + key.charCodeAt(index)) % 9973;
  return crayons[hash % crayons.length];
}

// Two slightly different wobbles, picked by the key as well, so a list never looks stamped.
const wobbles = [
  'M26 4.5c11.2-.4 20.6 8.6 21.1 19.6.5 11.4-8.4 21.2-20 21.9-11.4.7-21.7-7.9-22.3-19.4C4.2 15.4 13.9 4.9 26 4.5z',
  'M27.4 4.8c10.9 1.2 19.5 10.1 19.7 21.1.2 11.2-9.3 20.5-20.6 20-11.5-.5-20.3-9.9-20-21.4.3-11.1 10-20.8 20.9-19.7z',
] as const;

export function CrayonBadge({ seed, icon, size = 52 }: {
  seed: string;
  icon: React.ComponentProps<typeof Ionicons>['name'];
  size?: number;
}): React.JSX.Element {
  const tint = tintFor(seed);
  const wobble = wobbles[seed.length % wobbles.length];
  return (
    <View style={[styles.wrap, { width: size, height: size }]} accessible={false} importantForAccessibility="no-hide-descendants">
      <Svg width={size} height={size} viewBox="0 0 52 52">
        <Path d={wobble} fill={tint.fill} stroke={tint.line} strokeWidth={2.4} strokeLinecap="round" strokeLinejoin="round" />
      </Svg>
      <View style={styles.icon}><Ionicons name={icon} size={size * 0.42} color={tint.line} /></View>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { alignItems: 'center', justifyContent: 'center' },
  icon: { ...StyleSheet.absoluteFillObject, alignItems: 'center', justifyContent: 'center' },
});

export const badgeInk = palette.ink;
