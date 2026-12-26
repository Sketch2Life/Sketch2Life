import React, { useMemo, useRef, useState } from 'react';
import { Animated, Image, Modal, Pressable, ScrollView, StyleSheet, Text, View, type ImageSourcePropType } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import { SafeAreaView } from 'react-native-safe-area-context';
import { quotaCardCopy, type QuotaCardState } from '../../application/parentQuotaCard';
import { runCardCopy, type RunContent } from '../../application/parentRunContent';
import type { LessonSummary, ParentProfileViewV1, ParentStoryRunSummary, ParentStoryRunV1, ParentVideoQuota } from '../../domain/types';
import { ChildAvatar } from '../components/ChildAvatar';
import { lessonPicture, pictureForText } from '../components/topicVisuals';
import { Notice, ScreenScrollView, palette, radius, type FlowStage } from '../components/ui';

type IconName = React.ComponentProps<typeof Ionicons>['name'];

type Props = {
  profiles: ParentProfileViewV1[];
  selectedProfile: ParentProfileViewV1 | null;
  activeRun: ParentStoryRunV1 | null;
  error: string;
  onManageProfiles: () => void;
  onCreateProfile?: () => void;
  onSelectProfile?: (profile: ParentProfileViewV1) => void;
  onOpenNotifications?: () => void;
  /** Unread notifications, or null while unknown. */
  unreadCount?: number | null;
  onOpenLessons: () => void;
  onResumeRun: () => void;
  onStart?: () => void;
  /** FEAT-115: what the home screen shows below the capture buttons. Each part hides itself when it has nothing. */
  quota?: ParentVideoQuota | null;
  quotaState?: QuotaCardState;
  onOpenQuota?: () => void;
  runs?: ParentStoryRunSummary[];
  runContents?: Record<string, RunContent | null>;
  runCovers?: Record<string, string>;
  onWatchRun?: (runId: string) => void;
  onOpenHistory?: () => void;
  lessons?: LessonSummary[];
  lessonStatus?: 'idle' | 'loading' | 'ready' | 'error';
  onRetryLessons?: () => void;
  onOpenLesson?: (lessonId: string) => void;
};

const terminalRunStates = new Set(['COMPLETED', 'FAILED', 'ABANDONED', 'DELETE_PENDING', 'DELETED']);
const RECENT_VIDEO_LIMIT = 6;
const ignore = (): void => undefined;

const LESSON_TILE_TINTS = ['#FFEFF4', '#FFF3D6', '#E4F5EB', '#E6F4FD'] as const;

const EXPLORE_LESSON_TILES: readonly {
  id: 'paint' | 'animals' | 'nature' | 'space';
  title: string;
  tint: string;
  icon: ImageSourcePropType;
}[] = [
  { id: 'paint', title: 'Vẽ & Tô màu', tint: '#FFEFF4', icon: require('../../../../assets/home/icons/lesson-paint.png') },
  { id: 'animals', title: 'Thế giới\nđộng vật', tint: '#FFF3D6', icon: require('../../../../assets/home/icons/lesson-animals.png') },
  { id: 'nature', title: 'Thiên nhiên\nquanh bé', tint: '#E4F5EB', icon: require('../../../../assets/home/icons/lesson-nature.png') },
  { id: 'space', title: 'Khám phá\nvũ trụ', tint: '#E6F4FD', icon: require('../../../../assets/home/icons/lesson-space.png') },
];

const STEP_ICONS: readonly ImageSourcePropType[] = [
  require('../../../../assets/home/icons/step-draw.png'),
  require('../../../../assets/home/icons/step-camera.png'),
  require('../../../../assets/home/icons/step-movie.png'),
];

function formatChildDisplayName(name: string): string {
  const clean = name.trim();
  if (!clean) return 'Chọn hồ sơ của bé';
  return /^(bé|con)\b/i.test(clean) ? clean : `Bé ${clean}`;
}

function formatChildMeta(profile: ParentProfileViewV1 | null): string {
  if (!profile) return 'Chạm để chọn hồ sơ bé';
  const age = profile.age_months >= 12 ? `${Math.floor(profile.age_months / 12)} tuổi` : `${profile.age_months} tháng`;
  const interest = profile.interests_summary?.trim();
  return interest ? `${age} · ${interest}` : age;
}

function stageProgressPercent(step: FlowStage | null): number {
  if (step === 0) return 24;
  if (step === 1) return 48;
  if (step === 2) return 72;
  if (step === 3) return 92;
  return 40;
}

export function HomeScreen({
  profiles,
  selectedProfile,
  activeRun,
  error,
  onManageProfiles,
  onCreateProfile = onManageProfiles,
  onSelectProfile,
  onOpenNotifications = ignore,
  unreadCount = null,
  onOpenLessons,
  onResumeRun,
  onStart = ignore,
  quota = null,
  quotaState = 'unavailable',
  onOpenQuota = ignore,
  runs = [],
  runContents = {},
  runCovers = {},
  onWatchRun = ignore,
  onOpenHistory = ignore,
  lessons = [],
  lessonStatus,
  onRetryLessons,
  onOpenLesson = ignore,
}: Props): React.JSX.Element {
  const [profilePickerVisible, setProfilePickerVisible] = useState(false);
  const visibleRun = activeRun && !terminalRunStates.has(activeRun.run_state) ? activeRun : null;
  const activeRunProfile = visibleRun
    ? profiles.find((profile) => profile.profile_id === visibleRun.parent_profile_id) ?? null
    : null;
  const selectedLabel = selectedProfile?.display_name?.trim() || '';
  const selectedSeed = selectedProfile?.profile_id || selectedLabel;
  const quotaLeft = quotaCardCopy(quota, quotaState).left;
  const videos = runs.filter((run) => run.run_state === 'COMPLETED' && !run.deleting).slice(0, RECENT_VIDEO_LIMIT);

  const orderedLessons = useMemo(() => {
    const shared = lessons.filter((item) => item.access_source === 'SHARED');
    const rest = lessons.filter((item) => item.access_source !== 'SHARED');
    return [...shared, ...rest];
  }, [lessons]);

  return (
    <View style={styles.root}>
      <LinearGradient
        colors={[palette.lavenderWash, '#F8F2FF', palette.background]}
        locations={[0, 0.55, 1]}
        style={styles.topWash}
        pointerEvents="none"
      />
      <SafeAreaView edges={['top', 'right', 'left']} style={styles.safeArea}>
        <ScreenScrollView
          style={styles.scroll}
          contentContainerStyle={styles.content}
          showsVerticalScrollIndicator={false}
          keyboardShouldPersistTaps="handled"
        >
          {/* Row 1: Brand logo left + Notification bell right */}
          <View style={styles.brandRow}>
            <Image
              source={require('../../../../assets/splash/logo.png')}
              resizeMode="contain"
              style={styles.logo}
              accessibilityLabel="Sketch2Life"
            />
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={unreadCount ? `Mở thông báo, ${unreadCount} chưa đọc` : 'Mở thông báo'}
              hitSlop={8}
              onPress={onOpenNotifications}
              style={({ pressed }) => [styles.round, pressed && styles.pressed]}
            >
              <Ionicons name="notifications-outline" size={22} color={palette.ink} accessible={false} />
              {unreadCount ? <View style={styles.unreadDot} accessible={false} /> : null}
            </Pressable>
          </View>

          {/* Row 2: Full-width Child Profile + Golden Star Quota Card */}
          <View style={styles.profileBar}>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={selectedLabel ? `Hồ sơ ${formatChildDisplayName(selectedLabel)}. Chọn hồ sơ khác` : 'Chọn hồ sơ của bé'}
              accessibilityHint="Mở danh sách hồ sơ trẻ trong gia đình"
              onPress={() => setProfilePickerVisible(true)}
              style={({ pressed }) => [styles.profileSelector, pressed && styles.pressed]}
            >
              <ChildAvatar seed={selectedSeed} size={46} ringColor={palette.white} ringWidth={2} />
              <View style={styles.profileCopy}>
                <View style={styles.profileTitleRow}>
                  <Text numberOfLines={1} style={styles.profileName}>{formatChildDisplayName(selectedLabel)}</Text>
                  <Ionicons name="chevron-down" size={16} color={palette.ink} accessible={false} />
                </View>
                <Text numberOfLines={1} style={styles.profileMeta}>{formatChildMeta(selectedProfile)}</Text>
              </View>
            </Pressable>

            {quotaLeft !== null ? (
              <Pressable
                accessibilityRole="button"
                accessibilityLabel={`Còn ${quotaLeft} lượt tạo video. Xem chi tiết`}
                onPress={onOpenQuota}
                style={({ pressed }) => [styles.quotaChip, pressed && styles.pressed]}
              >
                <Ionicons name="star" size={18} color="#F5A623" accessible={false} />
                <Text style={styles.quotaChipText}>{quotaLeft}</Text>
              </Pressable>
            ) : null}
          </View>

          {!profiles.length ? (
            <Pressable
              accessibilityRole="button"
              accessibilityLabel="Tạo hồ sơ cho bé"
              onPress={onCreateProfile}
              style={({ pressed }) => [styles.createProfileLink, pressed && styles.pressed]}
            >
              <Ionicons name="add-circle-outline" size={20} color={palette.violetDeep} accessible={false} />
              <Text style={styles.createProfileText}>Tạo hồ sơ cho bé để lưu hành trình sáng tạo</Text>
              <Ionicons name="chevron-forward" size={16} color={palette.violetDeep} accessible={false} />
            </Pressable>
          ) : null}

          {error ? <Notice text={error} tone="warning" /> : null}

          {/* Row 3: Full 3D Hero Card */}
          <HeroBanner onStart={onStart} />

          {/* Active in-progress session card when a session is running */}
          {visibleRun ? (
            <ContinueCard
              run={visibleRun}
              childName={activeRunProfile?.display_name ?? ''}
              otherChild={activeRunProfile !== null && activeRunProfile.profile_id !== selectedProfile?.profile_id}
              onPress={onResumeRun}
            />
          ) : null}

          {/* Row 4: 3 steps card with numbered violet badges & arrows */}
          <HowItWorks />

          {/* Row 5: Video của bé — only shown once the child has at least one completed video */}
          {videos.length > 0 ? (
            <View style={styles.section}>
              <SectionHeader icon="film" title="Video của bé" onMore={onOpenHistory} moreLabel="Xem tất cả video" />
              <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.rail}>
                {videos.map((run) => {
                  const content = runContents[run.run_id];
                  const copy = runCardCopy(run, content);
                  const coverUri = runCovers[run.run_id];
                  const picture: ImageSourcePropType = coverUri
                    ? { uri: coverUri }
                    : pictureForText(content?.story?.title, content?.subject, content?.activity?.title);
                  return (
                    <VideoCard
                      key={run.run_id}
                      picture={picture}
                      title={copy.title}
                      spoken={`Xem lại video ${copy.title}`}
                      onPress={() => onWatchRun(run.run_id)}
                    />
                  );
                })}
              </ScrollView>
            </View>
          ) : null}

          {/* Row 6: Giáo án cho bé — 4 compact pastel square tiles */}
          <View style={styles.section}>
            <SectionHeader icon="book" title="Giáo án cho bé" onMore={onOpenLessons} moreLabel="Mở kho giáo án" />
            {lessonStatus === 'loading' ? <Notice text="Đang tải giáo án…" /> : null}
            {lessonStatus === 'error' ? (
              <Notice tone="error" text="Chưa tải được giáo án." actionLabel="Thử lại" onAction={onRetryLessons} />
            ) : null}
            {orderedLessons.length > 0 ? (
              <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.rail}>
                {orderedLessons.map((lesson, index) => (
                  <Pressable
                    key={lesson.lesson_id}
                    accessibilityRole="button"
                    accessibilityLabel={`Giáo án ${lesson.title}`}
                    onPress={() => onOpenLesson(lesson.lesson_id)}
                    style={({ pressed }) => [
                      styles.lessonSquareTile,
                      { backgroundColor: LESSON_TILE_TINTS[index % LESSON_TILE_TINTS.length] },
                      pressed && styles.pressed,
                    ]}
                  >
                    <View style={styles.lessonTileImageWrap}>
                      <Image
                        source={lessonPicture(lesson.title) ?? pictureForText(lesson.topic, lesson.title)}
                        resizeMode={lessonPicture(lesson.title) !== undefined ? 'contain' : 'cover'}
                        style={styles.lessonTileImage}
                        accessible={false}
                      />
                    </View>
                    <Text numberOfLines={2} style={styles.lessonTileTitle}>{lesson.title}</Text>
                    {lesson.access_source === 'SHARED' ? (
                      <View style={styles.sharedDotPill} accessible={false}>
                        <Text style={styles.sharedDotText}>Thầy cô</Text>
                      </View>
                    ) : null}
                  </Pressable>
                ))}
              </ScrollView>
            ) : (
              <View style={styles.exploreRow}>
                {EXPLORE_LESSON_TILES.map((tile) => (
                  <Pressable
                    key={tile.id}
                    accessibilityRole="button"
                    accessibilityLabel={`Khám phá giáo án ${tile.title.replace('\n', ' ')}`}
                    onPress={onOpenLessons}
                    style={({ pressed }) => [styles.exploreTile, { backgroundColor: tile.tint }, pressed && styles.pressed]}
                  >
                    <Image source={tile.icon} resizeMode="contain" style={styles.exploreTileIcon} accessible={false} />
                    <Text numberOfLines={2} style={styles.exploreTileTitle}>{tile.title}</Text>
                  </Pressable>
                ))}
              </View>
            )}
          </View>
          {/* FEAT-115 rev 3: notes, teacher and groups live on the child page and in settings; the library has its tab. */}
        </ScreenScrollView>

        <ProfilePickerModal
          visible={profilePickerVisible}
          profiles={profiles}
          selectedProfileId={selectedProfile?.profile_id ?? null}
          onClose={() => setProfilePickerVisible(false)}
          onSelect={(profile) => {
            onSelectProfile?.(profile);
            setProfilePickerVisible(false);
          }}
          onManage={() => {
            setProfilePickerVisible(false);
            onManageProfiles();
          }}
        />
      </SafeAreaView>
    </View>
  );
}

function HeroBanner({ onStart }: { onStart: () => void }): React.JSX.Element {
  const ctaScale = useRef(new Animated.Value(1)).current;
  const pressIn = () => {
    Animated.spring(ctaScale, { toValue: 0.95, useNativeDriver: true, speed: 36, bounciness: 6 }).start();
  };
  const pressOut = () => {
    Animated.spring(ctaScale, { toValue: 1, useNativeDriver: true, speed: 24, bounciness: 10 }).start();
  };

  return (
    <View style={styles.heroCard}>
      <Image
        source={require('../../../../assets/home/home-story-hero.png')}
        resizeMode="cover"
        style={styles.heroImage}
        accessibilityLabel="Từ nét vẽ đến câu chuyện. Chụp tranh của bé để tạo video riêng."
      />
      <LinearGradient
        colors={['rgba(40,20,81,0)', 'rgba(40,20,81,0.12)', 'rgba(40,20,81,0.82)']}
        locations={[0, 0.48, 1]}
        style={styles.heroOverlay}
      >
        <View style={styles.heroBottomRow}>
          <Text numberOfLines={2} style={styles.heroGreeting}>{'Hôm nay bé\nmuốn vẽ gì?'}</Text>
          <Animated.View style={{ transform: [{ scale: ctaScale }] }}>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel="Chụp tranh"
              onPress={onStart}
              onPressIn={pressIn}
              onPressOut={pressOut}
              style={({ pressed }) => [styles.heroCta, pressed && styles.heroCtaPressed]}
            >
              <Ionicons name="camera-outline" size={18} color={palette.ink} accessible={false} />
              <Text style={styles.heroCtaText}>Chụp tranh</Text>
            </Pressable>
          </Animated.View>
        </View>
      </LinearGradient>
    </View>
  );
}

function SectionHeader({
  icon,
  title,
  onMore,
  moreLabel,
}: {
  icon: IconName;
  title: string;
  onMore: () => void;
  moreLabel: string;
}): React.JSX.Element {
  return (
    <View style={styles.sectionHeader}>
      <View style={styles.sectionTitleGroup}>
        <View style={styles.sectionIconBadge} accessible={false}>
          <Ionicons name={icon} size={17} color={palette.violet} accessible={false} />
        </View>
        <Text accessibilityRole="header" style={styles.sectionTitle}>{title}</Text>
      </View>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={moreLabel}
        hitSlop={10}
        onPress={onMore}
        style={({ pressed }) => [styles.moreButton, pressed && styles.pressed]}
      >
        <Text style={styles.moreText}>Xem tất cả</Text>
        <Ionicons name="chevron-forward" size={16} color={palette.violet} accessible={false} />
      </Pressable>
    </View>
  );
}

function VideoCard({ picture, title, spoken, onPress }: {
  picture: ImageSourcePropType;
  title: string;
  spoken: string;
  onPress: () => void;
}): React.JSX.Element {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={spoken}
      onPress={onPress}
      style={({ pressed }) => [styles.videoCard, pressed && styles.pressed]}
    >
      <View style={styles.videoMedia}>
        <Image source={picture} resizeMode="cover" style={styles.videoImage} accessible={false} />
        <View style={styles.videoPlayPill} accessible={false}>
          <Ionicons name="play" size={12} color={palette.white} accessible={false} />
          <Text style={styles.videoPlayPillText}>Xem</Text>
        </View>
      </View>
      <View style={styles.videoFooter}>
        <Text numberOfLines={1} style={styles.videoTitle}>{title}</Text>
        <Ionicons name="ellipsis-vertical" size={15} color={palette.muted} accessible={false} />
      </View>
    </Pressable>
  );
}

function HowItWorks(): React.JSX.Element {
  const steps: { num: string; label: string; tint: string }[] = [
    { num: '1', label: 'Bé vẽ', tint: palette.warningSoft },
    { num: '2', label: 'Chụp tranh', tint: palette.lavender },
    { num: '3', label: 'Xem phim', tint: palette.leafSoft },
  ];
  return (
    <View accessible accessibilityLabel="3 bước tạo phim từ tranh của bé: Bé vẽ, chụp tranh, rồi xem phim" style={styles.howCard}>
      <Text style={styles.howHeading}>3 bước tạo phim từ tranh của bé</Text>
      <View style={styles.howRow}>
        {steps.map((step, index) => (
          <React.Fragment key={step.label}>
            {index > 0 ? <Ionicons name="chevron-forward" size={18} color={palette.idle} style={styles.howArrow} accessible={false} /> : null}
            <View style={styles.howStep}>
              <View style={[styles.howIconBox, { backgroundColor: step.tint }]}>
                <Image source={STEP_ICONS[index]} resizeMode="contain" style={styles.howIconImage} accessible={false} />
                <View style={styles.howStepBadge}>
                  <Text style={styles.howStepBadgeText}>{step.num}</Text>
                </View>
              </View>
              <Text numberOfLines={1} style={styles.howLabel}>{step.label}</Text>
            </View>
          </React.Fragment>
        ))}
      </View>
    </View>
  );
}

function ContinueCard({
  run,
  childName,
  otherChild,
  onPress,
}: {
  run: ParentStoryRunV1;
  childName: string;
  otherChild: boolean;
  onPress: () => void;
}): React.JSX.Element {
  const state = runProgressState(run);
  const title = storyTitle(run);
  const progress = stageProgressPercent(state.step);
  const thumb = pictureForText(title, run.subject_label, run.context_snapshot.topic);

  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={`Tiếp tục ${title}${childName ? ` của ${childName}` : ''}. ${state.label}`}
      onPress={onPress}
      style={({ pressed }) => [styles.continueWrap, pressed && styles.pressed]}
    >
      <LinearGradient
        colors={['#FFFFFF', '#F7F0FF']}
        start={{ x: 0, y: 0 }}
        end={{ x: 1, y: 1 }}
        style={styles.continueCard}
      >
        <Image source={thumb} resizeMode="cover" style={styles.continueThumb} accessible={false} />
        <View style={styles.continueCopy}>
          <View style={styles.continueTitleRow}>
            <Text numberOfLines={1} style={styles.continueTitle}>{title}</Text>
            {otherChild ? <Text numberOfLines={1} style={styles.continueMeta}>· {childName}</Text> : null}
          </View>
          <View style={styles.progressTrack} accessible={false}>
            <View style={[styles.progressFill, { width: `${progress}%` }]} />
          </View>
          <Text numberOfLines={1} style={styles.runStateText}>{state.label}</Text>
        </View>
        <View style={styles.play}>
          <Ionicons name="play" size={18} color={palette.actionText} style={styles.playIconOffset} accessible={false} />
        </View>
      </LinearGradient>
    </Pressable>
  );
}

function ProfilePickerModal({
  visible,
  profiles,
  selectedProfileId,
  onClose,
  onSelect,
  onManage,
}: {
  visible: boolean;
  profiles: ParentProfileViewV1[];
  selectedProfileId: string | null;
  onClose: () => void;
  onSelect: (profile: ParentProfileViewV1) => void;
  onManage: () => void;
}): React.JSX.Element {
  return (
    <Modal visible={visible} animationType="slide" transparent statusBarTranslucent onRequestClose={onClose}>
      <View style={styles.modalRoot}>
        <Pressable accessibilityRole="button" accessibilityLabel="Đóng chọn hồ sơ" style={styles.modalScrim} onPress={onClose} />
        <SafeAreaView edges={['bottom']} style={styles.profileSheet}>
          <View style={styles.sheetHandle} />
          <View style={styles.sheetTitleRow}>
            <Text style={styles.sheetTitle}>Chọn hồ sơ bé</Text>
            <Pressable accessibilityRole="button" accessibilityLabel="Đóng" onPress={onClose} style={styles.round}>
              <Ionicons name="close" size={22} color={palette.ink} accessible={false} />
            </Pressable>
          </View>
          <ScrollView style={styles.profileOptions} contentContainerStyle={styles.profileOptionsContent} keyboardShouldPersistTaps="handled">
            {profiles.map((profile) => {
              const selected = profile.profile_id === selectedProfileId;
              return (
                <Pressable
                  key={profile.profile_id}
                  accessibilityRole="button"
                  accessibilityState={{ selected }}
                  accessibilityLabel={`Chọn hồ sơ ${profile.display_name}`}
                  onPress={() => onSelect(profile)}
                  style={({ pressed }) => [styles.profileOption, selected && styles.profileOptionSelected, pressed && styles.pressed]}
                >
                  <ChildAvatar
                    seed={profile.profile_id || profile.display_name}
                    size={44}
                    ringColor={selected ? palette.violet : palette.white}
                    ringWidth={2.5}
                  />
                  <View style={styles.profileOptionCopy}>
                    <Text numberOfLines={1} style={styles.profileOptionName}>{profile.display_name}</Text>
                    <Text numberOfLines={1} style={styles.profileOptionMeta}>{formatChildMeta(profile)}</Text>
                  </View>
                  <Ionicons name={selected ? 'checkmark-circle' : 'ellipse-outline'} size={22} color={selected ? palette.violet : palette.fieldBorder} accessible={false} />
                </Pressable>
              );
            })}
            {!profiles.length ? <Text style={styles.emptyProfiles}>Tạo hồ sơ của bé để bắt đầu.</Text> : null}
          </ScrollView>
          <Pressable accessibilityRole="button" onPress={onManage} style={({ pressed }) => [styles.manageProfilesButton, pressed && styles.pressed]}>
            <Ionicons name="people-outline" size={20} color={palette.violetDeep} accessible={false} />
            <Text style={styles.manageProfilesText}>Quản lý hồ sơ</Text>
          </Pressable>
        </SafeAreaView>
      </View>
    </Modal>
  );
}

function storyTitle(run: ParentStoryRunV1): string {
  const story = run.story;
  if (typeof story === 'object' && story !== null && 'title' in story && typeof story.title === 'string' && story.title.trim()) {
    return story.title.trim();
  }
  return run.context_snapshot.topic?.trim() || run.subject_label?.trim() || 'Buổi sáng tạo đang mở';
}

function runProgressState(run: ParentStoryRunV1): { label: string; step: FlowStage | null } {
  if (run.job_state === 'AWAITING_RECONCILIATION') return { label: 'Đang xác minh kết quả', step: null };
  if (run.job_state === 'RUNNING' && run.run_state === 'VIDEO_ADMISSION_PENDING') return { label: 'Đang tạo video', step: 3 };
  if (run.run_state === 'SCRIPT_REVIEW' && run.video?.state === 'SAFETY_BLOCKED'
    && run.video.job?.error_code === 'VIDEO_SAFETY_BLOCKED') {
    return { label: 'Video chưa qua kiểm tra', step: 2 };
  }
  if (run.run_state === 'SAFETY_BLOCKED') return { label: 'Video chưa qua kiểm tra', step: 2 };

  const states: Record<string, { label: string; step: FlowStage | null }> = {
    INPUT_PROCESSING: { label: 'Đang xử lý ảnh tranh', step: 0 },
    INPUT_REVIEW: { label: 'Chờ xem lại ảnh và ý tưởng', step: 0 },
    SUBJECT_REVIEW: { label: 'Chờ xác nhận chủ thể', step: 1 },
    PREPARATION_REVIEW: { label: 'Đang chuẩn bị nội dung', step: 2 },
    SCRIPT_GENERATING: { label: 'Đang tạo câu chuyện', step: 2 },
    SCRIPT_GENERATION_UNKNOWN: { label: 'Đang xác minh câu chuyện', step: 2 },
    SCRIPT_REVIEW: { label: 'Chờ xem lại câu chuyện', step: 2 },
    VIDEO_ADMISSION_PENDING: { label: 'Đang chờ tạo video', step: 3 },
    VIDEO_QUEUED: { label: 'Video đang chờ xử lý', step: 3 },
    VIDEO_GENERATING: { label: 'Đang tạo video', step: 3 },
    VIDEO_SAFETY_VALIDATING: { label: 'Đang kiểm tra video', step: 3 },
    VIDEO_READY: { label: 'Video đã sẵn sàng', step: 3 },
  };
  return states[run.run_state] ?? { label: 'Buổi sáng tạo đang mở', step: null };
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: palette.background },
  topWash: { position: 'absolute', top: 0, left: 0, right: 0, height: 220 },
  safeArea: { flex: 1 },
  scroll: { flex: 1 },
  content: { width: '100%', maxWidth: 520, alignSelf: 'center', paddingHorizontal: 18, paddingTop: 6, paddingBottom: 28, gap: 14 },
  brandRow: { minHeight: 44, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  logo: { width: 132, height: 42 },
  round: {
    width: 44,
    height: 44,
    borderRadius: radius.full,
    backgroundColor: palette.white,
    borderWidth: 1,
    borderColor: palette.cardBorder,
    alignItems: 'center',
    justifyContent: 'center',
    shadowColor: palette.violetDeep,
    shadowOffset: { width: 0, height: 3 },
    shadowOpacity: 0.08,
    shadowRadius: 8,
    elevation: 2,
  },
  unreadDot: {
    position: 'absolute',
    top: 9,
    right: 10,
    width: 10,
    height: 10,
    borderRadius: radius.full,
    backgroundColor: palette.dangerFill,
    borderWidth: 2,
    borderColor: palette.white,
  },
  profileBar: {
    width: '100%',
    minHeight: 64,
    paddingVertical: 8,
    paddingHorizontal: 12,
    borderRadius: radius.m,
    backgroundColor: palette.white,
    borderWidth: 1,
    borderColor: palette.cardBorder,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: 10,
    shadowColor: palette.violetDeep,
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.08,
    shadowRadius: 12,
    elevation: 3,
  },
  profileSelector: {
    flex: 1,
    minWidth: 0,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
  },
  profileCopy: { flex: 1, minWidth: 0, gap: 2 },
  profileTitleRow: { flexDirection: 'row', alignItems: 'center', gap: 4 },
  profileName: { flexShrink: 1, color: palette.ink, fontSize: 16, lineHeight: 21, fontWeight: '800' },
  profileMeta: { flexShrink: 1, color: palette.muted, fontSize: 13, lineHeight: 17, fontWeight: '600' },
  quotaChip: {
    minHeight: 40,
    paddingHorizontal: 14,
    paddingVertical: 8,
    borderRadius: radius.full,
    backgroundColor: palette.warningSoft,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    shadowColor: palette.sunDeep,
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.14,
    shadowRadius: 5,
    elevation: 2,
  },
  quotaChipText: { color: palette.ink, fontSize: 15, lineHeight: 20, fontWeight: '800' },
  heroCard: {
    width: '100%',
    height: 204,
    borderRadius: radius.m,
    overflow: 'hidden',
    backgroundColor: palette.lavender,
    shadowColor: palette.violetDeep,
    shadowOffset: { width: 0, height: 10 },
    shadowOpacity: 0.16,
    shadowRadius: 18,
    elevation: 6,
  },
  heroImage: { position: 'absolute', top: 0, left: 0, width: '100%', height: '100%' },
  heroOverlay: {
    flex: 1,
    justifyContent: 'flex-end',
    paddingHorizontal: 16,
    paddingVertical: 14,
  },
  heroBottomRow: {
    flexDirection: 'row',
    alignItems: 'flex-end',
    justifyContent: 'space-between',
    gap: 10,
  },
  heroGreeting: {
    flex: 1,
    minWidth: 0,
    color: palette.white,
    fontSize: 19,
    lineHeight: 24,
    fontWeight: '800',
    textShadowColor: 'rgba(20,8,45,0.5)',
    textShadowOffset: { width: 0, height: 1 },
    textShadowRadius: 6,
  },
  heroCta: {
    minHeight: 44,
    paddingHorizontal: 16,
    paddingVertical: 9,
    borderRadius: radius.full,
    backgroundColor: palette.sun,
    borderBottomWidth: 4,
    borderBottomColor: palette.sunDeep,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 7,
    shadowColor: '#281451',
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.25,
    shadowRadius: 8,
    elevation: 4,
  },
  heroCtaPressed: { backgroundColor: palette.sunGlow },
  heroCtaText: { color: palette.ink, fontSize: 15, lineHeight: 19, fontWeight: '800' },
  continueWrap: {
    borderRadius: radius.m,
    shadowColor: palette.violet,
    shadowOffset: { width: 0, height: 6 },
    shadowOpacity: 0.1,
    shadowRadius: 12,
    elevation: 3,
  },
  continueCard: {
    padding: 12,
    borderRadius: radius.m,
    borderWidth: 1.5,
    borderColor: '#DFC9FA',
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
  },
  continueThumb: { width: 58, height: 58, borderRadius: radius.s, backgroundColor: palette.lavender },
  continueCopy: { flex: 1, minWidth: 0, gap: 5 },
  continueTitleRow: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  continueTitle: { flexShrink: 1, color: palette.ink, fontSize: 15, lineHeight: 20, fontWeight: '800' },
  continueMeta: { color: palette.muted, fontSize: 13, lineHeight: 18, fontWeight: '600' },
  progressTrack: { width: '100%', height: 7, borderRadius: radius.full, backgroundColor: palette.line, overflow: 'hidden' },
  progressFill: { height: 7, borderRadius: radius.full, backgroundColor: palette.sun },
  runStateText: { color: palette.violet, fontSize: 13, lineHeight: 18, fontWeight: '800' },
  play: {
    width: 44,
    height: 44,
    borderRadius: radius.full,
    backgroundColor: palette.violet,
    alignItems: 'center',
    justifyContent: 'center',
  },
  playIconOffset: { marginLeft: 2 },
  howCard: {
    paddingVertical: 14,
    paddingHorizontal: 14,
    borderRadius: radius.m,
    backgroundColor: palette.white,
    borderWidth: 1,
    borderColor: palette.cardBorder,
    gap: 12,
    shadowColor: palette.violetDeep,
    shadowOffset: { width: 0, height: 5 },
    shadowOpacity: 0.07,
    shadowRadius: 12,
    elevation: 3,
  },
  howHeading: { color: palette.ink, fontSize: 15, lineHeight: 20, fontWeight: '800', textAlign: 'center' },
  howRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-around' },
  howArrow: { marginBottom: 20 },
  howStep: { alignItems: 'center', gap: 6, width: 88 },
  howIconImage: { width: 46, height: 46 },
  howIconBox: {
    width: 58,
    height: 58,
    borderRadius: radius.m,
    alignItems: 'center',
    justifyContent: 'center',
  },
  howStepBadge: {
    position: 'absolute',
    top: -5,
    right: -5,
    width: 22,
    height: 22,
    borderRadius: radius.full,
    backgroundColor: palette.violet,
    borderWidth: 2,
    borderColor: palette.white,
    alignItems: 'center',
    justifyContent: 'center',
  },
  howStepBadgeText: { color: palette.white, fontSize: 13, lineHeight: 15, fontWeight: '800' },
  howLabel: { color: palette.ink, fontSize: 13, lineHeight: 18, fontWeight: '800', textAlign: 'center' },
  section: { gap: 10 },
  sectionHeader: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  sectionTitleGroup: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  sectionIconBadge: {
    width: 30,
    height: 30,
    borderRadius: radius.s,
    backgroundColor: palette.lavender,
    alignItems: 'center',
    justifyContent: 'center',
  },
  sectionTitle: { color: palette.ink, fontSize: 18, lineHeight: 24, fontWeight: '800' },
  moreButton: { minHeight: 40, paddingLeft: 8, flexDirection: 'row', alignItems: 'center', gap: 2 },
  moreText: { color: palette.violet, fontSize: 14, lineHeight: 20, fontWeight: '800' },
  rail: { gap: 12, paddingRight: 20, paddingVertical: 4 },
  videoCard: {
    width: 208,
    padding: 8,
    paddingBottom: 10,
    borderRadius: radius.m,
    backgroundColor: palette.white,
    borderWidth: 1,
    borderColor: palette.cardBorder,
    gap: 8,
    shadowColor: palette.violetDeep,
    shadowOffset: { width: 0, height: 5 },
    shadowOpacity: 0.07,
    shadowRadius: 10,
    elevation: 2,
  },
  videoMedia: { width: '100%', height: 108, borderRadius: radius.s, overflow: 'hidden', backgroundColor: palette.lavender },
  videoImage: { width: '100%', height: '100%' },
  videoPlayPill: {
    position: 'absolute',
    right: 8,
    bottom: 8,
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: radius.full,
    backgroundColor: 'rgba(40,20,81,0.72)',
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
  },
  videoPlayPillText: { color: palette.white, fontSize: 13, lineHeight: 16, fontWeight: '800' },
  videoFooter: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: 2, gap: 4 },
  videoTitle: { flex: 1, minWidth: 0, color: palette.ink, fontSize: 14, lineHeight: 19, fontWeight: '800' },
  videoEmptyCard: {
    width: '100%',
    padding: 10,
    borderRadius: radius.m,
    backgroundColor: palette.white,
    borderWidth: 1,
    borderColor: palette.cardBorder,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    shadowColor: palette.violetDeep,
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.06,
    shadowRadius: 10,
    elevation: 2,
  },
  videoEmptyThumb: { width: 68, height: 68, borderRadius: radius.s, backgroundColor: palette.lavender },
  videoEmptyCopy: { flex: 1, minWidth: 0, gap: 3 },
  videoEmptyTitle: { color: palette.ink, fontSize: 14, lineHeight: 19, fontWeight: '800' },
  videoEmptyHint: { color: palette.muted, fontSize: 13, lineHeight: 18, fontWeight: '600' },
  videoEmptyArrow: { width: 34, height: 34, borderRadius: radius.full, backgroundColor: palette.lavender, alignItems: 'center', justifyContent: 'center' },
  exploreRow: { flexDirection: 'row', justifyContent: 'space-between', gap: 8 },
  exploreTile: {
    flex: 1,
    minWidth: 0,
    paddingVertical: 12,
    paddingHorizontal: 6,
    borderRadius: radius.m,
    borderWidth: 2,
    borderColor: palette.white,
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
    shadowColor: palette.violetDeep,
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.07,
    shadowRadius: 8,
    elevation: 2,
  },
  exploreTileIcon: { width: 52, height: 52 },
  exploreTileTitle: { width: '100%', color: palette.ink, fontSize: 13, lineHeight: 16, fontWeight: '800', textAlign: 'center' },
  lessonSquareTile: {
    width: 112,
    padding: 8,
    borderRadius: radius.m,
    borderWidth: 2,
    borderColor: palette.white,
    alignItems: 'center',
    gap: 6,
    shadowColor: palette.violetDeep,
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.07,
    shadowRadius: 8,
    elevation: 2,
  },
  lessonTileImageWrap: { width: 64, height: 64, borderRadius: radius.s, overflow: 'hidden', backgroundColor: palette.white },
  lessonTileImage: { width: '100%', height: '100%' },
  lessonTileTitle: { width: '100%', color: palette.ink, fontSize: 13, lineHeight: 16, fontWeight: '800', textAlign: 'center' },
  sharedDotPill: { paddingHorizontal: 8, paddingVertical: 2, borderRadius: radius.full, backgroundColor: palette.warningSoft },
  sharedDotText: { color: palette.warning, fontSize: 13, lineHeight: 16, fontWeight: '800' },
  createProfileLink: {
    minHeight: 48,
    paddingHorizontal: 14,
    borderRadius: radius.s,
    backgroundColor: palette.white,
    borderWidth: 1,
    borderColor: palette.cardBorder,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  createProfileText: { flex: 1, color: palette.violetDeep, fontSize: 13, lineHeight: 18, fontWeight: '700' },
  pressed: { opacity: 0.86 },
  modalRoot: { flex: 1, justifyContent: 'flex-end' },
  modalScrim: { ...StyleSheet.absoluteFillObject, backgroundColor: 'rgba(40,20,81,0.34)' },
  profileSheet: {
    paddingHorizontal: 20,
    paddingTop: 10,
    paddingBottom: 14,
    borderTopLeftRadius: 20,
    borderTopRightRadius: 20,
    backgroundColor: palette.background,
    gap: 16,
  },
  sheetHandle: { alignSelf: 'center', width: 38, height: 4, borderRadius: radius.full, backgroundColor: palette.idle },
  sheetTitleRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 12 },
  sheetTitle: { flex: 1, color: palette.ink, fontSize: 18, lineHeight: 24, fontWeight: '800' },
  profileOptions: { maxHeight: 300 },
  profileOptionsContent: { gap: 8 },
  profileOption: {
    minHeight: 64,
    paddingHorizontal: 12,
    paddingVertical: 8,
    borderRadius: radius.s,
    backgroundColor: palette.white,
    borderWidth: 2,
    borderColor: palette.cardBorder,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
  },
  profileOptionSelected: { borderColor: palette.violet, backgroundColor: palette.lavender },
  profileOptionCopy: { flex: 1, minWidth: 0, gap: 2 },
  profileOptionName: { color: palette.ink, fontSize: 15, lineHeight: 20, fontWeight: '800' },
  profileOptionMeta: { color: palette.muted, fontSize: 13, lineHeight: 18 },
  emptyProfiles: { paddingVertical: 16, color: palette.muted, fontSize: 15, lineHeight: 21, textAlign: 'center' },
  manageProfilesButton: {
    minHeight: 52,
    paddingHorizontal: 16,
    borderRadius: radius.full,
    backgroundColor: palette.lavender,
    borderBottomWidth: 3,
    borderBottomColor: palette.lavenderDeep,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
  },
  manageProfilesText: { color: palette.violetDeep, fontSize: 15, lineHeight: 20, fontWeight: '800' },
});
