import React, { useMemo } from 'react';
import { Image, StyleSheet, View, type ImageSourcePropType } from 'react-native';
import { palette, radius } from './ui';

type PetKind = 'fox' | 'bunny' | 'bear' | 'dino';
const PET_KINDS: readonly PetKind[] = ['bear', 'fox', 'bunny', 'dino'];

const PET_IMAGES: Readonly<Record<PetKind, ImageSourcePropType>> = {
  bear: require('../../../../assets/home/icons/avatar-bear.png'),
  fox: require('../../../../assets/home/icons/avatar-fox.png'),
  bunny: require('../../../../assets/home/icons/avatar-bunny.png'),
  dino: require('../../../../assets/home/icons/avatar-dino.png'),
};

function pickPet(seed: string): PetKind {
  const normalized = seed.trim();
  if (!normalized) return 'fox';
  let hash = 0;
  for (let index = 0; index < normalized.length; index += 1) {
    hash = (hash * 31 + normalized.charCodeAt(index)) >>> 0;
  }
  return PET_KINDS[hash % PET_KINDS.length] ?? 'fox';
}

type Props = {
  /** Deterministic key (profile_id or display name) so each child keeps the same cute companion. */
  seed: string;
  size?: number;
  ringColor?: string;
  ringWidth?: number;
};

/** FEAT-118: a 3D cartoon pet portrait per child, picked from the seed. A friendly fox when no child is chosen. */
export function ChildAvatar({ seed, size = 44, ringColor = palette.white, ringWidth = 2.5 }: Props): React.JSX.Element {
  const pet = useMemo(() => pickPet(seed), [seed]);

  return (
    <View
      accessible={false}
      style={[
        styles.frame,
        {
          width: size,
          height: size,
          borderWidth: ringWidth,
          borderColor: ringColor,
        },
      ]}
    >
      <Image source={PET_IMAGES[pet]} resizeMode="cover" style={styles.image} accessible={false} />
    </View>
  );
}

const styles = StyleSheet.create({
  frame: {
    borderRadius: radius.full,
    overflow: 'hidden',
    backgroundColor: palette.white,
    alignItems: 'center',
    justifyContent: 'center',
    shadowColor: palette.violetDeep,
    shadowOffset: { width: 0, height: 3 },
    shadowOpacity: 0.12,
    shadowRadius: 6,
    elevation: 3,
  },
  image: { width: '100%', height: '100%' },
});
