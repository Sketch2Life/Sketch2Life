import React from 'react';
import { Image, type ImageSourcePropType } from 'react-native';
import type { ChildGenderDraft } from '../navigation/workflowTypes';

type Props = {
  value: ChildGenderDraft;
  size?: number;
};

const GENDER_IMAGES: Readonly<Record<Exclude<ChildGenderDraft, ''>, ImageSourcePropType>> = {
  boy: require('../../../../assets/home/icons/gender-boy.png'),
  girl: require('../../../../assets/home/icons/gender-girl.png'),
  prefer_not_to_say: require('../../../../assets/home/icons/gender-star.png'),
};

/** 3D cartoon illustrations for the optional local-only child gender selector cards. */
export function GenderSticker({ value, size = 54 }: Props): React.JSX.Element {
  const source = value ? GENDER_IMAGES[value] : GENDER_IMAGES.prefer_not_to_say;
  return (
    <Image
      source={source}
      resizeMode="contain"
      style={{ width: size, height: size }}
      accessible={false}
    />
  );
}
