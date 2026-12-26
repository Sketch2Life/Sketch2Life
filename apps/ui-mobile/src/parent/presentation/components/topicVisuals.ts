import { Ionicons } from '@expo/vector-icons';
import type { ImageSourcePropType } from 'react-native';

export type TopicVisual = Readonly<{
  image?: ImageSourcePropType;
  color: string;
  icon: keyof typeof Ionicons.glyphMap;
}>;

const TOPIC_VISUALS: Readonly<Record<string, TopicVisual>> = {
  animals: { image: require('../../../../assets/topics/topic-animals-landscape.png'), color: '#80C7F5', icon: 'paw-outline' },
  nature: { image: require('../../../../assets/topics/topic-nature-landscape.png'), color: '#82C7F5', icon: 'leaf-outline' },
  transport: { image: require('../../../../assets/topics/topic-transport.png'), color: '#B9E0FF', icon: 'car-outline' },
  professions: { image: require('../../../../assets/topics/topic-professions.png'), color: '#FFE3C2', icon: 'people-outline' },
  ocean: { image: require('../../../../assets/topics/topic-ocean.png'), color: '#B7EAF7', icon: 'fish-outline' },
  space: { image: require('../../../../assets/topics/topic-space-landscape.png'), color: '#30206F', icon: 'planet-outline' },
  'fairy-tale': { image: require('../../../../assets/topics/topic-fairy-tale.png'), color: '#F6D9F2', icon: 'sparkles-outline' },
  home: { color: '#F8E2C8', icon: 'home-outline' },
  food: { color: '#FFE2B8', icon: 'nutrition-outline' },
  kitchen: { color: '#FFE8D3', icon: 'restaurant-outline' },
  school: { color: '#DCEBFF', icon: 'school-outline' },
  neighborhood: { color: '#E9E0FF', icon: 'business-outline' },
  clothing: { color: '#FFE0EA', icon: 'shirt-outline' },
  toys: { color: '#FFF0B8', icon: 'game-controller-outline' },
  farm: { color: '#DDF3D7', icon: 'leaf-outline' },
  birds: { color: '#D9F1F5', icon: 'egg-outline' },
  insects: { color: '#E5F2C8', icon: 'bug-outline' },
  weather: { color: '#DCEBFA', icon: 'cloud-outline' },
  music: { color: '#F0DFFF', icon: 'musical-notes-outline' },
};

const SUBJECT_ICONS: Readonly<Record<string, keyof typeof Ionicons.glyphMap>> = {
  cat: 'paw-outline', dog: 'paw-outline', rabbit: 'paw-outline', turtle: 'paw-outline',
  horse: 'paw-outline', elephant: 'paw-outline', deer: 'paw-outline', bear: 'paw-outline',
  fish: 'fish-outline', whale: 'fish-outline', dolphin: 'fish-outline', octopus: 'fish-outline',
  crab: 'fish-outline', seahorse: 'fish-outline', starfish: 'fish-outline', shell: 'fish-outline',
  butterfly: 'bug-outline', snail: 'bug-outline', mushroom: 'leaf-outline', pinecone: 'leaf-outline',
  flower: 'leaf-outline', tree: 'leaf-outline', leaf: 'leaf-outline', plant: 'leaf-outline',
  car: 'car-outline', bicycle: 'bicycle-outline', train: 'train-outline', airplane: 'airplane-outline',
  boat: 'boat-outline', bus: 'bus-outline', scooter: 'bicycle-outline', truck: 'car-outline',
  rocket: 'planet-outline', planet: 'planet-outline', moon: 'moon-outline', star: 'star-outline',
  cloud: 'cloud-outline', rainbow: 'color-palette-outline', sun: 'sunny-outline',
  home: 'home-outline', school: 'school-outline', house: 'home-outline',
  apple: 'nutrition-outline', bread: 'restaurant-outline', cake: 'restaurant-outline',
  chicken: 'paw-outline', duck: 'paw-outline', astronaut: 'rocket-outline', farmer: 'leaf-outline',
  doctor: 'medkit-outline', teacher: 'book-outline', chef: 'restaurant-outline',
  firefighter: 'flame-outline', police: 'shield-outline',
  drum: 'musical-notes-outline', guitar: 'musical-notes-outline', ball: 'football-outline',
};

const SUBJECT_ART_BACKGROUNDS = ['#F1E7FF', '#DDF3E8', '#FFF0B8'] as const;

export function getTopicVisual(topicId: string): TopicVisual {
  return TOPIC_VISUALS[topicId] ?? { color: '#E9E0FF', icon: 'sparkles-outline' };
}

export function getDrawingSubjectVisual(subjectId: string, topicId: string, index: number): Readonly<{
  icon: keyof typeof Ionicons.glyphMap;
  backgroundColor: string;
}> {
  return {
    icon: SUBJECT_ICONS[subjectId] ?? getTopicVisual(topicId).icon,
    backgroundColor: SUBJECT_ART_BACKGROUNDS[index % SUBJECT_ART_BACKGROUNDS.length],
  };
}

/** A child-style drawing for each learning path lesson, by its title. */
const LESSON_PICTURES: Readonly<Record<string, ImageSourcePropType>> = {
  'con mèo': require('../../../../assets/lessons/cat.png'),
  'con chó': require('../../../../assets/lessons/dog.png'),
  'con gà': require('../../../../assets/lessons/chicken.png'),
  'con cá': require('../../../../assets/lessons/fish.png'),
  'con voi': require('../../../../assets/lessons/elephant.png'),
  'ô tô': require('../../../../assets/lessons/car.png'),
  'xe đạp': require('../../../../assets/lessons/bicycle.png'),
  'con thuyền': require('../../../../assets/lessons/boat.png'),
  'tàu hỏa': require('../../../../assets/lessons/train.png'),
  'máy bay': require('../../../../assets/lessons/airplane.png'),
  'bác sĩ': require('../../../../assets/lessons/doctor.png'),
  'giáo viên': require('../../../../assets/lessons/teacher.png'),
  'đầu bếp': require('../../../../assets/lessons/chef.png'),
  'lính cứu hỏa': require('../../../../assets/lessons/firefighter.png'),
  'công an': require('../../../../assets/lessons/police_officer.png'),
};

/** The lesson's own drawing, or nothing when the lesson has none. */
export function lessonPicture(title: string | null | undefined): ImageSourcePropType | undefined {
  return LESSON_PICTURES[(title ?? '').trim().toLocaleLowerCase('vi-VN').normalize('NFC')];
}

/** FEAT-115: words in a lesson topic, story title or drawing subject that pick one of the topic pictures. */
const PICTURE_WORDS: readonly (readonly [string, readonly string[]])[] = [
  ['ocean', ['đại dương', 'biển', 'cá', 'cua', 'sứa', 'bạch tuộc', 'cá heo', 'cá voi', 'sao biển', 'ocean', 'fish', 'sea']],
  ['transport', ['phương tiện', 'giao thông', 'thuyền', 'tàu', 'xe', 'máy bay', 'ô tô', 'boat', 'car', 'train', 'plane', 'bus']],
  ['space', ['sao', 'trăng', 'mặt trời', 'vũ trụ', 'tên lửa', 'hành tinh', 'space', 'moon', 'star', 'rocket']],
  ['animals', ['chó', 'mèo', 'thỏ', 'gà', 'vịt', 'voi', 'gấu', 'ngựa', 'rùa', 'chim', 'bướm', 'ong', 'kiến',
    'con vật', 'động vật', 'dog', 'cat', 'bird', 'animal', 'butterfly']],
  ['nature', ['thiên nhiên', 'cây', 'hoa', 'lá', 'rừng', 'núi', 'mưa', 'cầu vồng', 'vườn', 'tree', 'flower', 'nature', 'garden']],
  ['fairy-tale', ['cổ tích', 'công chúa', 'lâu đài', 'phép', 'rồng', 'tiên', 'fairy', 'castle', 'dragon']],
];

const FALLBACK_PICTURE: ImageSourcePropType = require('../../../../assets/home/home-story-hero.png');

/** The topic picture that fits the words best, else the home story picture. Never empty. */
export function pictureForText(...texts: readonly (string | null | undefined)[]): ImageSourcePropType {
  // Whole words only: "các" must not read as "cá".
  const words = ` ${texts.filter(Boolean).join(' ').toLocaleLowerCase('vi-VN').normalize('NFC').replace(/[^\p{L}\p{N}]+/gu, ' ')} `;
  if (words.trim()) {
    for (const [topic, keys] of PICTURE_WORDS) {
      if (keys.some((key) => words.includes(` ${key} `))) return TOPIC_VISUALS[topic]?.image ?? FALLBACK_PICTURE;
    }
  }
  return FALLBACK_PICTURE;
}
