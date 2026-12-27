import React from 'react';
import { Image, StyleSheet, View, type ImageSourcePropType } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import Svg, { Circle, Ellipse, Path, Polygon, Rect } from 'react-native-svg';
import { getDrawingSubjectVisual } from './topicVisuals';
import { palette, radius } from './ui';

const SUBJECT_PNGS: Readonly<Record<string, ImageSourcePropType>> = {
  doctor: require('../../../../assets/subjects/subject-doctor.png'),
  police: require('../../../../assets/subjects/subject-police.png'),
  astronaut: require('../../../../assets/subjects/subject-astronaut.png'),
  firefighter: require('../../../../assets/subjects/subject-firefighter.png'),
  chef: require('../../../../assets/subjects/subject-chef.png'),
  teacher: require('../../../../assets/subjects/subject-teacher.png'),
  farmer: require('../../../../assets/subjects/subject-farmer.png'),
  cat: require('../../../../assets/subjects/subject-cat.png'),
  dog: require('../../../../assets/subjects/subject-dog.png'),
  chicken: require('../../../../assets/subjects/subject-chicken.png'),
  fish: require('../../../../assets/subjects/subject-fish.png'),
  elephant: require('../../../../assets/subjects/subject-elephant.png'),
  rabbit: require('../../../../assets/subjects/subject-rabbit.png'),
  duck: require('../../../../assets/subjects/subject-duck.png'),
  bus: require('../../../../assets/subjects/subject-bus.png'),
  boat: require('../../../../assets/subjects/subject-boat.png'),
  car: require('../../../../assets/subjects/subject-car.png'),
  bicycle: require('../../../../assets/subjects/subject-bicycle.png'),
  train: require('../../../../assets/subjects/subject-train.png'),
  airplane: require('../../../../assets/subjects/subject-airplane.png'),
  truck: require('../../../../assets/subjects/subject-truck.png'),
};

function matchSubjectPng(subjectId: string, title: string): ImageSourcePropType | null {
  const text = `${subjectId} ${title}`.toLocaleLowerCase('vi-VN');
  if (/\b(doctor|bác sĩ|y tá)\b/.test(text)) return SUBJECT_PNGS.doctor;
  if (/\b(police|công an|cảnh sát)\b/.test(text)) return SUBJECT_PNGS.police;
  if (/\b(astronaut|phi hành gia|nhà du hành)\b/.test(text)) return SUBJECT_PNGS.astronaut;
  if (/\b(firefighter|cứu hỏa|lính cứu hỏa)\b/.test(text)) return SUBJECT_PNGS.firefighter;
  if (/\b(chef|đầu bếp|nấu ăn)\b/.test(text)) return SUBJECT_PNGS.chef;
  if (/\b(teacher|giáo viên|cô giáo|thầy giáo)\b/.test(text)) return SUBJECT_PNGS.teacher;
  if (/\b(farmer|nông dân)\b/.test(text)) return SUBJECT_PNGS.farmer;
  if (/\b(cat|mèo)\b/.test(text)) return SUBJECT_PNGS.cat;
  if (/\b(dog|chó|cún)\b/.test(text)) return SUBJECT_PNGS.dog;
  if (/\b(chicken|gà)\b/.test(text)) return SUBJECT_PNGS.chicken;
  if (/\b(fish|cá)\b/.test(text)) return SUBJECT_PNGS.fish;
  if (/\b(elephant|voi)\b/.test(text)) return SUBJECT_PNGS.elephant;
  if (/\b(rabbit|thỏ)\b/.test(text)) return SUBJECT_PNGS.rabbit;
  if (/\b(duck|vịt)\b/.test(text)) return SUBJECT_PNGS.duck;
  if (/\b(bus|xe buýt|xe bus)\b/.test(text)) return SUBJECT_PNGS.bus;
  if (/\b(boat|thuyền|thuyền buồm)\b/.test(text)) return SUBJECT_PNGS.boat;
  if (/\b(bicycle|xe đạp)\b/.test(text)) return SUBJECT_PNGS.bicycle;
  if (/\b(train|tàu hỏa|đoàn tàu)\b/.test(text)) return SUBJECT_PNGS.train;
  if (/\b(airplane|máy bay)\b/.test(text)) return SUBJECT_PNGS.airplane;
  if (/\b(truck|xe tải|xe chở hàng)\b/.test(text)) return SUBJECT_PNGS.truck;
  if (/\b(car|ô tô|xe hơi)\b/.test(text)) return SUBJECT_PNGS.car;
  return null;
}

type StickerKind =
  | 'cat'
  | 'dog'
  | 'rabbit'
  | 'turtle'
  | 'fish'
  | 'bird'
  | 'butterfly'
  | 'flower'
  | 'tree'
  | 'car'
  | 'rocket'
  | 'bear'
  | 'star'
  | 'doctor'
  | 'police'
  | 'farmer'
  | 'chef'
  | 'teacher'
  | 'firefighter';

function matchSticker(subjectId: string, title: string): StickerKind | null {
  const text = `${subjectId} ${title}`.toLocaleLowerCase('vi-VN');
  if (/\b(doctor|bác sĩ|y tá)\b/.test(text)) return 'doctor';
  if (/\b(police|công an|cảnh sát)\b/.test(text)) return 'police';
  if (/\b(farmer|nông dân)\b/.test(text)) return 'farmer';
  if (/\b(chef|đầu bếp|nấu ăn)\b/.test(text)) return 'chef';
  if (/\b(teacher|giáo viên|cô giáo|thầy giáo)\b/.test(text)) return 'teacher';
  if (/\b(firefighter|cứu hỏa|lính cứu hỏa)\b/.test(text)) return 'firefighter';
  if (/\b(cat|mèo)\b/.test(text)) return 'cat';
  if (/\b(dog|chó|cún)\b/.test(text)) return 'dog';
  if (/\b(rabbit|thỏ)\b/.test(text)) return 'rabbit';
  if (/\b(turtle|rùa)\b/.test(text)) return 'turtle';
  if (/\b(fish|dolphin|whale|cá|cá heo|cá voi|bạch tuộc|cua|sứa)\b/.test(text)) return 'fish';
  if (/\b(bird|duck|chicken|chim|vịt|gà)\b/.test(text)) return 'bird';
  if (/\b(butterfly|bướm|ong|bọ)\b/.test(text)) return 'butterfly';
  if (/\b(flower|hoa|nấm)\b/.test(text)) return 'flower';
  if (/\b(tree|leaf|plant|cây|lá)\b/.test(text)) return 'tree';
  if (/\b(car|bus|truck|train|xe|ô tô|tàu|máy bay|thuyền)\b/.test(text)) return 'car';
  if (/\b(rocket|planet|tên lửa|hành tinh|vũ trụ|phi hành)\b/.test(text)) return 'rocket';
  if (/\b(bear|gấu|voi|hươu|ngựa)\b/.test(text)) return 'bear';
  if (/\b(star|moon|sun|rainbow|sao|trăng|mặt trời|cầu vồng)\b/.test(text)) return 'star';
  return null;
}

const FALLBACK_TINTS = [palette.lavender, palette.leafSoft, palette.warningSoft, palette.skySoft] as const;

/** Colorful storybook vector sticker per drawing subject (Redesign v2), with icon fallback. */
export function SubjectSticker({
  subjectId,
  topicId,
  title,
  index,
  size = 62,
}: {
  subjectId: string;
  topicId: string;
  title: string;
  index: number;
  size?: number;
}): React.JSX.Element {
  const png = matchSubjectPng(subjectId, title);
  if (png) {
    return (
      <Image
        source={png}
        resizeMode="contain"
        style={{ width: size, height: size }}
        accessible={false}
      />
    );
  }
  const kind = matchSticker(subjectId, title);
  if (!kind) {
    const visual = getDrawingSubjectVisual(subjectId, topicId, index);
    return (
      <View
        accessible={false}
        style={[
          styles.fallback,
          {
            width: size,
            height: size,
            backgroundColor: FALLBACK_TINTS[index % FALLBACK_TINTS.length],
          },
        ]}
      >
        <Ionicons name={visual.icon} size={Math.round(size * 0.48)} color={palette.violet} accessible={false} />
      </View>
    );
  }

  return (
    <View accessible={false} style={{ width: size, height: size }}>
      <Svg width={size} height={size} viewBox="0 0 48 48">
        {renderStickerSvg(kind)}
      </Svg>
    </View>
  );
}

function renderStickerSvg(kind: StickerKind): React.JSX.Element {
  switch (kind) {
    case 'cat':
      return (
        <>
          <Circle cx="24" cy="24" r="23" fill="#FFE8D6" stroke="#F4A261" strokeWidth="2" />
          <Path d="M13 20 L11 10 L20 15 Z" fill="#F4A261" />
          <Path d="M35 20 L37 10 L28 15 Z" fill="#F4A261" />
          <Circle cx="24" cy="26" r="12" fill="#FFB870" />
          <Circle cx="19.5" cy="24" r="2.2" fill="#281451" />
          <Circle cx="28.5" cy="24" r="2.2" fill="#281451" />
          <Circle cx="16.5" cy="27.5" r="2.2" fill="#FF8FA3" opacity="0.7" />
          <Circle cx="31.5" cy="27.5" r="2.2" fill="#FF8FA3" opacity="0.7" />
          <Path d="M22 27.8 Q24 30 26 27.8" fill="none" stroke="#281451" strokeWidth="1.8" strokeLinecap="round" />
          <Polygon points="24,25.5 22.3,27 25.7,27" fill="#E05A47" />
        </>
      );
    case 'dog':
      return (
        <>
          <Circle cx="24" cy="24" r="23" fill="#FFF3D6" stroke="#F4B840" strokeWidth="2" />
          <Ellipse cx="12" cy="24" rx="4.5" ry="9" fill="#B56E3B" transform="rotate(14 12 24)" />
          <Ellipse cx="36" cy="24" rx="4.5" ry="9" fill="#B56E3B" transform="rotate(-14 36 24)" />
          <Circle cx="24" cy="25" r="11.5" fill="#F2B866" />
          <Ellipse cx="24" cy="28.5" rx="5" ry="4" fill="#FFF7E6" />
          <Circle cx="19.5" cy="22.5" r="2.1" fill="#281451" />
          <Circle cx="28.5" cy="22.5" r="2.1" fill="#281451" />
          <Ellipse cx="24" cy="26.5" rx="2.4" ry="1.8" fill="#281451" />
          <Path d="M22.5 29.5 Q24 32 25.5 29.5" fill="#FF6B81" />
        </>
      );
    case 'rabbit':
      return (
        <>
          <Circle cx="24" cy="24" r="23" fill="#FDE2F3" stroke="#E07AC1" strokeWidth="2" />
          <Ellipse cx="18" cy="14" rx="4" ry="9" fill="#FFFFFF" stroke="#E07AC1" strokeWidth="1.5" />
          <Ellipse cx="30" cy="14" rx="4" ry="9" fill="#FFFFFF" stroke="#E07AC1" strokeWidth="1.5" />
          <Ellipse cx="18" cy="14" rx="2" ry="6" fill="#FFB3D9" />
          <Ellipse cx="30" cy="14" rx="2" ry="6" fill="#FFB3D9" />
          <Circle cx="24" cy="28" r="11" fill="#FFFFFF" />
          <Circle cx="20" cy="26.5" r="2.1" fill="#281451" />
          <Circle cx="28" cy="26.5" r="2.1" fill="#281451" />
          <Circle cx="17" cy="29.5" r="2" fill="#FFA3C7" />
          <Circle cx="31" cy="29.5" r="2" fill="#FFA3C7" />
          <Path d="M22 30 Q24 32 26 30" fill="none" stroke="#281451" strokeWidth="1.8" strokeLinecap="round" />
        </>
      );
    case 'turtle':
      return (
        <>
          <Circle cx="24" cy="24" r="23" fill="#DDF5EB" stroke="#36B37E" strokeWidth="2" />
          <Ellipse cx="22" cy="28" rx="12" ry="8.5" fill="#2E9E6E" />
          <Ellipse cx="22" cy="28" rx="7.5" ry="4.8" fill="#5CD1A0" />
          <Circle cx="34" cy="22" r="5.5" fill="#82E0AA" />
          <Circle cx="35.5" cy="21" r="1.5" fill="#281451" />
          <Path d="M34 24 Q36 25.5 37.5 24" fill="none" stroke="#281451" strokeWidth="1.4" strokeLinecap="round" />
          <Circle cx="14" cy="34" r="3" fill="#82E0AA" />
          <Circle cx="29" cy="34" r="3" fill="#82E0AA" />
        </>
      );
    case 'fish':
      return (
        <>
          <Circle cx="24" cy="24" r="23" fill="#E6F4FD" stroke="#4DA6E8" strokeWidth="2" />
          <Path d="M33 24 L41 17 L41 31 Z" fill="#4DA6E8" />
          <Ellipse cx="22" cy="24" rx="12" ry="8.5" fill="#5CC2F2" />
          <Path d="M18 16 Q22 10 26 16" fill="#FFC84D" />
          <Circle cx="16.5" cy="22.5" r="2.2" fill="#281451" />
          <Circle cx="17.2" cy="21.7" r="0.8" fill="#FFFFFF" />
          <Path d="M12 26 Q14.5 28 17 26" fill="none" stroke="#281451" strokeWidth="1.6" strokeLinecap="round" />
        </>
      );
    case 'bird':
      return (
        <>
          <Circle cx="24" cy="24" r="23" fill="#E6F4FD" stroke="#62B6F5" strokeWidth="2" />
          <Circle cx="24" cy="25" r="11" fill="#62B6F5" />
          <Ellipse cx="24" cy="29" rx="6.5" ry="4.5" fill="#FFE699" />
          <Path d="M12 24 Q15 19 19 25 Q15 29 12 24 Z" fill="#7435D5" opacity="0.7" />
          <Circle cx="20.5" cy="22.5" r="2" fill="#281451" />
          <Circle cx="27.5" cy="22.5" r="2" fill="#281451" />
          <Polygon points="24,23.5 21.5,26.2 26.5,26.2" fill="#FA9C42" />
        </>
      );
    case 'butterfly':
      return (
        <>
          <Circle cx="24" cy="24" r="23" fill="#F4ECFF" stroke="#B78AF5" strokeWidth="2" />
          <Ellipse cx="16" cy="20" rx="7" ry="6" fill="#FF9BC2" />
          <Ellipse cx="32" cy="20" rx="7" ry="6" fill="#FF9BC2" />
          <Ellipse cx="17" cy="29" rx="5.5" ry="5" fill="#FFC84D" />
          <Ellipse cx="31" cy="29" rx="5.5" ry="5" fill="#FFC84D" />
          <Rect x="22" y="16" width="4" height="17" rx="2" fill="#54239A" />
          <Path d="M23 16 Q20 11 18 12" fill="none" stroke="#54239A" strokeWidth="1.6" strokeLinecap="round" />
          <Path d="M25 16 Q28 11 30 12" fill="none" stroke="#54239A" strokeWidth="1.6" strokeLinecap="round" />
        </>
      );
    case 'flower':
      return (
        <>
          <Circle cx="24" cy="24" r="23" fill="#FFF3D6" stroke="#FFC84D" strokeWidth="2" />
          <Circle cx="24" cy="14" r="5" fill="#FF8FA3" />
          <Circle cx="33" cy="20" r="5" fill="#FF8FA3" />
          <Circle cx="30" cy="30" r="5" fill="#FF8FA3" />
          <Circle cx="18" cy="30" r="5" fill="#FF8FA3" />
          <Circle cx="15" cy="20" r="5" fill="#FF8FA3" />
          <Circle cx="24" cy="23" r="6.5" fill="#FFC84D" />
          <Circle cx="22" cy="22" r="1.4" fill="#281451" />
          <Circle cx="26" cy="22" r="1.4" fill="#281451" />
          <Path d="M22 25 Q24 26.8 26 25" fill="none" stroke="#281451" strokeWidth="1.4" strokeLinecap="round" />
        </>
      );
    case 'tree':
      return (
        <>
          <Circle cx="24" cy="24" r="23" fill="#DDF5EB" stroke="#6AD4A8" strokeWidth="2" />
          <Rect x="21" y="27" width="6" height="11" rx="2" fill="#B56E3B" />
          <Circle cx="24" cy="20" r="9.5" fill="#36B37E" />
          <Circle cx="17" cy="23" r="6.5" fill="#43B98E" />
          <Circle cx="31" cy="23" r="6.5" fill="#43B98E" />
          <Circle cx="21" cy="17" r="2" fill="#FFC84D" />
          <Circle cx="28" cy="21" r="2" fill="#FF8FA3" />
        </>
      );
    case 'car':
      return (
        <>
          <Circle cx="24" cy="24" r="23" fill="#E6F4FD" stroke="#5CC2F2" strokeWidth="2" />
          <Path d="M12 24 L15 17 H31 L35 24 Z" fill="#F26E84" />
          <Rect x="10" y="23" width="28" height="9" rx="4" fill="#F26E84" />
          <Rect x="16" y="19" width="7" height="4.5" rx="1.5" fill="#E6F4FD" />
          <Rect x="25" y="19" width="6" height="4.5" rx="1.5" fill="#E6F4FD" />
          <Circle cx="16.5" cy="32" r="4" fill="#281451" />
          <Circle cx="16.5" cy="32" r="1.8" fill="#FFFFFF" />
          <Circle cx="31.5" cy="32" r="4" fill="#281451" />
          <Circle cx="31.5" cy="32" r="1.8" fill="#FFFFFF" />
        </>
      );
    case 'rocket':
      return (
        <>
          <Circle cx="24" cy="24" r="23" fill="#F1E7FF" stroke="#9B6EF3" strokeWidth="2" />
          <Path d="M24 9 Q31 16 30 29 H18 Q17 16 24 9 Z" fill="#FFFFFF" stroke="#7435D5" strokeWidth="1.8" />
          <Path d="M18 24 L13 30 L18 30 Z" fill="#F26E84" />
          <Path d="M30 24 L35 30 L30 30 Z" fill="#F26E84" />
          <Circle cx="24" cy="20" r="3.2" fill="#5CC2F2" stroke="#7435D5" strokeWidth="1.5" />
          <Path d="M21 30 L24 38 L27 30 Z" fill="#FFC84D" />
        </>
      );
    case 'bear':
      return (
        <>
          <Circle cx="24" cy="24" r="23" fill="#FFF3D6" stroke="#E8A900" strokeWidth="2" />
          <Circle cx="14" cy="16" r="5" fill="#C68642" />
          <Circle cx="34" cy="16" r="5" fill="#C68642" />
          <Circle cx="24" cy="26" r="12" fill="#D99B52" />
          <Ellipse cx="24" cy="29" rx="5.5" ry="4" fill="#FFE6C2" />
          <Circle cx="19.5" cy="23.5" r="2" fill="#281451" />
          <Circle cx="28.5" cy="23.5" r="2" fill="#281451" />
          <Circle cx="24" cy="27.5" r="1.8" fill="#281451" />
          <Path d="M22 30 Q24 31.8 26 30" fill="none" stroke="#281451" strokeWidth="1.6" strokeLinecap="round" />
        </>
      );
    case 'star':
      return (
        <>
          <Circle cx="24" cy="24" r="23" fill="#F1E7FF" stroke="#B78AF5" strokeWidth="2" />
          <Polygon
            points="24,10 27.6,18.2 36.5,19 29.8,24.8 31.8,33.5 24,28.8 16.2,33.5 18.2,24.8 11.5,19 20.4,18.2"
            fill="#FFC84D"
            stroke="#D99B16"
            strokeWidth="1.5"
          />
          <Circle cx="21.5" cy="22.5" r="1.4" fill="#281451" />
          <Circle cx="26.5" cy="22.5" r="1.4" fill="#281451" />
          <Path d="M22 25.5 Q24 27.2 26 25.5" fill="none" stroke="#281451" strokeWidth="1.4" strokeLinecap="round" />
        </>
      );
    case 'doctor':
      return (
        <>
          <Circle cx="24" cy="24" r="23" fill="#FFF3D6" stroke="#FFC84D" strokeWidth="2" />
          <Path d="M12 40 Q24 31 36 40" fill="#FFFFFF" stroke="#D8C2F8" strokeWidth="1.5" />
          <Circle cx="24" cy="22" r="9.5" fill="#FFD8B8" />
          <Path d="M14.5 21 Q24 11 33.5 21 Q28 16 14.5 21 Z" fill="#5A3825" />
          <Rect x="16" y="10" width="16" height="6" rx="2.5" fill="#FFFFFF" stroke="#E05A47" strokeWidth="1.2" />
          <Path d="M24 11.4 V14.6 M22.4 13 H25.6" stroke="#E05A47" strokeWidth="1.6" strokeLinecap="round" />
          <Circle cx="20.8" cy="22.5" r="1.7" fill="#281451" />
          <Circle cx="27.2" cy="22.5" r="1.7" fill="#281451" />
          <Path d="M21.8 26 Q24 28 26.2 26" fill="none" stroke="#281451" strokeWidth="1.5" strokeLinecap="round" />
        </>
      );
    case 'police':
      return (
        <>
          <Circle cx="24" cy="24" r="23" fill="#DDF5EB" stroke="#6AD4A8" strokeWidth="2" />
          <Path d="M12 40 Q24 31 36 40" fill="#2E9E6E" />
          <Circle cx="24" cy="23.5" r="9.2" fill="#FFD8B8" />
          <Path d="M13 17 Q24 9 35 17 L33 20 H15 Z" fill="#1B5E3C" />
          <Rect x="14" y="18.5" width="20" height="3" rx="1.5" fill="#FFC84D" />
          <Circle cx="24" cy="14.8" r="2.2" fill="#FFC84D" />
          <Circle cx="20.8" cy="24" r="1.7" fill="#281451" />
          <Circle cx="27.2" cy="24" r="1.7" fill="#281451" />
          <Path d="M21.8 27.5 Q24 29.4 26.2 27.5" fill="none" stroke="#281451" strokeWidth="1.5" strokeLinecap="round" />
        </>
      );
    case 'farmer':
      return (
        <>
          <Circle cx="24" cy="24" r="23" fill="#F1E7FF" stroke="#B78AF5" strokeWidth="2" />
          <Path d="M12 40 Q24 31 36 40" fill="#43B98E" />
          <Circle cx="24" cy="24" r="9" fill="#FFD8B8" />
          <Polygon points="24,8 9,20 39,20" fill="#FFC84D" stroke="#D99B16" strokeWidth="1.5" />
          <Circle cx="20.8" cy="24.5" r="1.7" fill="#281451" />
          <Circle cx="27.2" cy="24.5" r="1.7" fill="#281451" />
          <Circle cx="18" cy="26.8" r="1.8" fill="#FF9B9B" opacity="0.65" />
          <Circle cx="30" cy="26.8" r="1.8" fill="#FF9B9B" opacity="0.65" />
          <Path d="M21.8 28 Q24 30 26.2 28" fill="none" stroke="#281451" strokeWidth="1.5" strokeLinecap="round" />
        </>
      );
    case 'chef':
      return (
        <>
          <Circle cx="24" cy="24" r="23" fill="#FFF3E0" stroke="#FFB74D" strokeWidth="2" />
          <Path d="M12 41 Q24 32 36 41" fill="#FFFFFF" stroke="#E0D2C0" strokeWidth="1.4" />
          <Path d="M20 35 L24 38 L28 35" fill="#FF6B6B" />
          <Circle cx="24" cy="25.5" r="8.8" fill="#FFD8B8" />
          {/* Fluffy chef hat */}
          <Circle cx="18" cy="14" r="5" fill="#FFFFFF" stroke="#E0D2C0" strokeWidth="1.3" />
          <Circle cx="24" cy="12" r="5.6" fill="#FFFFFF" stroke="#E0D2C0" strokeWidth="1.3" />
          <Circle cx="30" cy="14" r="5" fill="#FFFFFF" stroke="#E0D2C0" strokeWidth="1.3" />
          <Rect x="16" y="15.5" width="16" height="4.5" rx="2" fill="#FFFFFF" stroke="#E0D2C0" strokeWidth="1.3" />
          <Circle cx="20.8" cy="25.5" r="1.7" fill="#281451" />
          <Circle cx="27.2" cy="25.5" r="1.7" fill="#281451" />
          <Circle cx="18" cy="27.8" r="1.8" fill="#FF9B9B" opacity="0.65" />
          <Circle cx="30" cy="27.8" r="1.8" fill="#FF9B9B" opacity="0.65" />
          <Path d="M21.8 29 Q24 31.2 26.2 29" fill="none" stroke="#281451" strokeWidth="1.6" strokeLinecap="round" />
        </>
      );
    case 'teacher':
      return (
        <>
          <Circle cx="24" cy="24" r="23" fill="#FFF0F6" stroke="#F78FB3" strokeWidth="2" />
          <Path d="M12 41 Q24 32 36 41" fill="#7435D5" />
          <Circle cx="24" cy="22" r="11" fill="#6B3E26" />
          <Circle cx="24" cy="24.5" r="8.8" fill="#FFD8B8" />
          <Path d="M15.2 22 C16 15 22 14 24 14 C26 14 32 15 32.8 22 C29 19 19 19 15.2 22 Z" fill="#6B3E26" />
          {/* Cute round glasses */}
          <Circle cx="20.5" cy="25" r="3.1" fill="none" stroke="#7435D5" strokeWidth="1.4" />
          <Circle cx="27.5" cy="25" r="3.1" fill="none" stroke="#7435D5" strokeWidth="1.4" />
          <Path d="M23.6 25 H24.4" stroke="#7435D5" strokeWidth="1.4" />
          <Circle cx="20.5" cy="25" r="1.4" fill="#281451" />
          <Circle cx="27.5" cy="25" r="1.4" fill="#281451" />
          <Circle cx="17.8" cy="28" r="1.7" fill="#FF9B9B" opacity="0.65" />
          <Circle cx="30.2" cy="28" r="1.7" fill="#FF9B9B" opacity="0.65" />
          <Path d="M21.8 29.2 Q24 31.2 26.2 29.2" fill="none" stroke="#281451" strokeWidth="1.5" strokeLinecap="round" />
        </>
      );
    case 'firefighter':
      return (
        <>
          <Circle cx="24" cy="24" r="23" fill="#FFE8E6" stroke="#FF7B7B" strokeWidth="2" />
          <Path d="M12 41 Q24 32 36 41" fill="#E53935" />
          <Rect x="18" y="36.5" width="12" height="2.4" rx="1.2" fill="#FFD54F" />
          <Circle cx="24" cy="25" r="8.8" fill="#FFD8B8" />
          {/* Red firefighter helmet */}
          <Path d="M14 20 C14 11 20 9 24 9 C28 9 34 11 34 20 Z" fill="#E53935" />
          <Rect x="12" y="18.5" width="24" height="3.2" rx="1.6" fill="#C62828" />
          <Polygon points="24,11.5 26.5,14 25.5,17.5 22.5,17.5 21.5,14" fill="#FFD54F" />
          <Circle cx="20.8" cy="25.2" r="1.7" fill="#281451" />
          <Circle cx="27.2" cy="25.2" r="1.7" fill="#281451" />
          <Circle cx="18" cy="27.5" r="1.8" fill="#FF9B9B" opacity="0.65" />
          <Circle cx="30" cy="27.5" r="1.8" fill="#FF9B9B" opacity="0.65" />
          <Path d="M21.8 29 Q24 31 26.2 29" fill="none" stroke="#281451" strokeWidth="1.5" strokeLinecap="round" />
        </>
      );
  }
}

const styles = StyleSheet.create({
  fallback: {
    borderRadius: radius.full,
    alignItems: 'center',
    justifyContent: 'center',
  },
});
