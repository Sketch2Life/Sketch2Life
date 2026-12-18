import React from 'react';
import { Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import { Image, Pressable, StyleSheet, Text, View, type ImageSourcePropType } from 'react-native';
import { Notice, ScreenFrame, palette, radius } from '../components/ui';

type Props = { error: string; onTopic: () => void; onLesson: () => void; onPreschool: () => void; onBack: () => void };

export function LearningPathScreen({ error, onTopic, onLesson, onPreschool, onBack }: Props): React.JSX.Element {
  return (
    <ScreenFrame title="Bắt đầu buổi học" onBack={onBack}>
      {error ? <Notice text={error} tone="error" /> : null}

      <View style={styles.container}>
        <Text style={styles.prompt}>Bé muốn bắt đầu theo cách nào hôm nay?</Text>

        <View style={styles.cards}>
          <PathCard
            image={require('../../../../assets/topics/topic-animals-landscape.png')}
            badge="Sáng tạo tự do"
            badgeIcon="sparkles"
            label="Theo chủ đề"
            detail="Chọn thế giới bé thích và tự do vẽ tranh"
            spoken="Khám phá chủ đề"
            gradient={['#FFFFFF', '#FFF7E0']}
            borderColor="#FFD166"
            badgeBg="#FFF0C2"
            badgeColor="#9A5B00"
            titleColor="#3B2300"
            detailColor="#7A5412"
            arrowBg="#F59F00"
            onPress={onTopic}
          />

          <PathCard
            image={require('../../../../assets/topics/topic-nature-landscape.png')}
            badge="Giáo án có sẵn"
            badgeIcon="book-outline"
            label="Theo bài giảng"
            detail="Học theo giáo án có sẵn gợi ý và nét vẽ mẫu"
            spoken="Chọn bài giảng"
            gradient={['#FFFFFF', '#E6FAF0']}
            borderColor="#7BD9AE"
            badgeBg="#D5F5E5"
            badgeColor="#14633E"
            titleColor="#10442B"
            detailColor="#246B48"
            arrowBg="#1E9E66"
            onPress={onLesson}
          />

          <PathCard
            image={require('../../../../assets/topics/topic-nature-landscape.png')}
            badge="Lộ trình cho bé"
            badgeIcon="list-outline"
            label="Lộ trình cho bé"
            detail="Đi theo từng bước đã chọn sẵn cho bé mẫu giáo"
            spoken="Lộ trình cho bé"
            gradient={['#FFFFFF', '#F4ECFF']}
            borderColor="#C9B2F5"
            badgeBg="#E9DDFB"
            badgeColor="#4B2C8F"
            titleColor="#2E1A5E"
            detailColor="#5B3FA0"
            arrowBg="#7C4DDB"
            onPress={onPreschool}
          />
        </View>

        <View style={styles.tipBanner}>
          <View style={styles.tipIcon}>
            <Ionicons name="film-outline" size={18} color={palette.violet} />
          </View>
          <Text style={styles.tipText}>
            Mọi cách đều biến tranh bé vẽ thành phim hoạt hình có giọng kể tiếng Việt.
          </Text>
        </View>
      </View>
    </ScreenFrame>
  );
}

/** Balanced storybook path card: generous 3D art window + crisp pastel footer + vibrant arrow CTA. */
function PathCard({
  image,
  badge,
  badgeIcon,
  label,
  detail,
  spoken,
  gradient,
  borderColor,
  badgeBg,
  badgeColor,
  titleColor,
  detailColor,
  arrowBg,
  onPress,
}: {
  image: ImageSourcePropType;
  badge: string;
  badgeIcon: 'sparkles' | 'book-outline' | 'list-outline';
  label: string;
  detail: string;
  spoken: string;
  gradient: readonly [string, string];
  borderColor: string;
  badgeBg: string;
  badgeColor: string;
  titleColor: string;
  detailColor: string;
  arrowBg: string;
  onPress: () => void;
}): React.JSX.Element {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={`${spoken}. ${detail}`}
      onPress={onPress}
      style={({ pressed }) => [styles.cardWrap, { borderColor }, pressed && styles.pressed]}
    >
      <LinearGradient colors={gradient} start={{ x: 0, y: 0 }} end={{ x: 0, y: 1 }} style={styles.cardGradient}>
        <View style={styles.artWrap}>
          <Image source={image} resizeMode="cover" style={styles.art} accessible={false} />
        </View>
        <View style={styles.footer}>
          <View style={styles.copy}>
            <View style={[styles.badge, { backgroundColor: badgeBg }]}>
              <Ionicons name={badgeIcon} size={13} color={badgeColor} accessible={false} />
              <Text style={[styles.badgeText, { color: badgeColor }]}>{badge}</Text>
            </View>
            <Text style={[styles.label, { color: titleColor }]}>{label}</Text>
            <Text style={[styles.detail, { color: detailColor }]}>{detail}</Text>
          </View>
          <View style={[styles.arrowCircle, { backgroundColor: arrowBg }]} accessible={false}>
            <Ionicons name="arrow-forward" size={20} color={palette.white} accessible={false} />
          </View>
        </View>
      </LinearGradient>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  container: { gap: 16 },
  prompt: { color: palette.muted, fontSize: 15, lineHeight: 22, fontWeight: '700' },
  cards: { gap: 16 },
  cardWrap: {
    borderRadius: radius.m,
    borderWidth: 2,
    overflow: 'hidden',
    backgroundColor: palette.white,
    shadowColor: palette.violetDeep,
    shadowOffset: { width: 0, height: 8 },
    shadowOpacity: 0.1,
    shadowRadius: 16,
    elevation: 4,
  },
  pressed: { opacity: 0.88 },
  cardGradient: { width: '100%' },
  artWrap: { width: '100%', height: 184, backgroundColor: palette.lavender },
  art: { width: '100%', height: '100%' },
  footer: {
    paddingHorizontal: 16,
    paddingVertical: 14,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: 12,
  },
  copy: { flex: 1, minWidth: 0, gap: 4 },
  badge: {
    flexDirection: 'row',
    alignItems: 'center',
    alignSelf: 'flex-start',
    gap: 5,
    paddingHorizontal: 10,
    paddingVertical: 3,
    borderRadius: radius.full,
    marginBottom: 2,
  },
  badgeText: { fontSize: 13, lineHeight: 17, fontWeight: '800' },
  label: { fontSize: 19, lineHeight: 24, fontWeight: '800' },
  detail: { fontSize: 13, lineHeight: 19, fontWeight: '600' },
  arrowCircle: {
    width: 44,
    height: 44,
    borderRadius: radius.full,
    alignItems: 'center',
    justifyContent: 'center',
    shadowColor: palette.violetDeep,
    shadowOffset: { width: 0, height: 3 },
    shadowOpacity: 0.16,
    shadowRadius: 6,
    elevation: 3,
  },
  tipBanner: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    paddingHorizontal: 14,
    paddingVertical: 12,
    borderRadius: radius.m,
    backgroundColor: palette.lavenderWash,
    borderWidth: 1,
    borderColor: palette.cardBorder,
  },
  tipIcon: {
    width: 34,
    height: 34,
    borderRadius: radius.full,
    backgroundColor: palette.white,
    alignItems: 'center',
    justifyContent: 'center',
  },
  tipText: { flex: 1, color: palette.violetDeep, fontSize: 13, lineHeight: 19, fontWeight: '600' },
});
