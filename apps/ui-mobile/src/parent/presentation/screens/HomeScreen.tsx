import React, { useMemo, useState } from 'react';
import { Image, Modal, Pressable, ScrollView, StyleSheet, Text, View, type ImageSourcePropType } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { SafeAreaView } from 'react-native-safe-area-context';
import { quotaCardCopy, type QuotaCardState } from '../../application/parentQuotaCard';
import { runCardCopy, type RunContent } from '../../application/parentRunContent';
import type { LessonSummary, ParentProfileViewV1, ParentStoryRunSummary, ParentStoryRunV1, ParentVideoQuota } from '../../domain/types';
import { lessonPicture, pictureForText } from '../components/topicVisuals';
import { Notice, ScreenScrollView, StepPath, palette, radius, type FlowStage } from '../components/ui';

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
  /** FEAT-115: what the home screen shows below the capture buttons. Each part hides itself when it has nothing. */
  quota?: ParentVideoQuota | null;
  quotaState?: QuotaCardState;
  onOpenQuota?: () => void;
  runs?: ParentStoryRunSummary[];
  runContents?: Record<string, RunContent | null>;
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
  quota = null,
  quotaState = 'unavailable',
  onOpenQuota = ignore,
  runs = [],
  runContents = {},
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
  const quotaLeft = quotaCardCopy(quota, quotaState).left;
  const videos = runs.filter((run) => run.run_state === 'COMPLETED' && !run.deleting).slice(0, RECENT_VIDEO_LIMIT);

  return (
    <SafeAreaView edges={['top', 'right', 'left']} style={styles.root}>
      <ScreenScrollView
        style={styles.scroll}
        contentContainerStyle={styles.content}
        showsVerticalScrollIndicator={false}
        keyboardShouldPersistTaps="handled"
      >
        <View style={styles.brandRow}>
          <Image
            source={require('../../../../assets/splash/logo.png')}
            resizeMode="contain"
            style={styles.logo}
            accessibilityLabel="Sketch2Life"
          />
          <View style={styles.headerActions}>
            {quotaLeft !== null ? (
              <Pressable
                accessibilityRole="button"
                accessibilityLabel={`Còn ${quotaLeft} lượt tạo video. Xem chi tiết`}
                onPress={onOpenQuota}
                style={({ pressed }) => [styles.quotaChip, pressed && styles.pressed]}
              >
                <Ionicons name="videocam" size={16} color={palette.violet} accessible={false} />
                <Text style={styles.quotaChipText}>{quotaLeft}</Text>
              </Pressable>
            ) : null}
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
        </View>

        <Pressable
          accessibilityRole="button"
          accessibilityLabel={selectedLabel ? `Hồ sơ bé ${selectedLabel}. Chọn hồ sơ khác` : 'Chọn hồ sơ của bé'}
          accessibilityHint="Mở danh sách hồ sơ trẻ trong gia đình"
          onPress={() => setProfilePickerVisible(true)}
          style={({ pressed }) => [styles.profileSelector, pressed && styles.pressed]}
        >
          <ProfileAvatar name={selectedLabel} size={30} />
          <Text numberOfLines={1} style={styles.profileName}>{selectedLabel || 'Chọn hồ sơ của bé'}{selectedProfile && selectedProfile.age_months >= 12 ? ` · ${Math.floor(selectedProfile.age_months / 12)} tuổi` : ''}</Text>
          <Ionicons name="chevron-down" size={16} color={palette.violet} accessible={false} />
        </Pressable>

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

        {/* The capture button is the round one in the middle of the tab bar. */}
        <Image
          source={require('../../../../assets/home/home-story-hero.png')}
          resizeMode="cover"
          style={styles.hero}
          accessibilityLabel="Từ nét vẽ đến câu chuyện. Chụp tranh của bé để tạo video riêng."
        />

        {visibleRun ? (
          <ContinueCard
            run={visibleRun}
            childName={activeRunProfile?.display_name ?? ''}
            otherChild={activeRunProfile !== null && activeRunProfile.profile_id !== selectedProfile?.profile_id}
            onPress={onResumeRun}
          />
        ) : null}

        {videos.length > 0 ? (
          <View style={styles.section}>
            <SectionHeader title="Video gần đây" onMore={onOpenHistory} moreLabel="Xem tất cả video" />
            <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.rail}>
              {videos.map((run) => {
                const content = runContents[run.run_id];
                const copy = runCardCopy(run, content);
                return (
                  <PictureCard
                    key={run.run_id}
                    picture={pictureForText(content?.story?.title, content?.subject, content?.activity?.title)}
                    title={copy.title}
                    badge="play"
                    spoken={`Xem lại video ${copy.title}`}
                    onPress={() => onWatchRun(run.run_id)}
                  />
                );
              })}
            </ScrollView>
          </View>
        ) : (
          <HowItWorks />
        )}

        {lessonStatus === 'loading' ? <Notice text="Đang tải giáo án…" /> : null}
        {lessonStatus === 'error' ? (
          <Notice tone="error" text="Chưa tải được giáo án." actionLabel="Thử lại" onAction={onRetryLessons} />
        ) : null}
        {lessons.length > 0 ? (
          <View style={styles.section}>
            <SectionHeader title="Giáo án cho bé" onMore={onOpenLessons} moreLabel="Mở kho giáo án" />
            <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.rail}>
              {lessons.map((lesson) => (
                <PictureCard
                  key={lesson.lesson_id}
                  picture={lessonPicture(lesson.title) ?? pictureForText(lesson.topic, lesson.title)}
                  drawing={lessonPicture(lesson.title) !== undefined}
                  title={lesson.title}
                  caption={lesson.activity_count > 0 ? `${lesson.activity_count} hoạt động` : undefined}
                  spoken={`Giáo án ${lesson.title}`}
                  onPress={() => onOpenLesson(lesson.lesson_id)}
                />
              ))}
            </ScrollView>
          </View>
        ) : null}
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
  );
}

function SectionHeader({ title, onMore, moreLabel }: { title: string; onMore: () => void; moreLabel: string }): React.JSX.Element {
  return (
    <View style={styles.sectionHeader}>
      <Text accessibilityRole="header" style={styles.sectionTitle}>{title}</Text>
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

/** A picture with a short name under it; the picture says what it is about. */
function PictureCard({ picture, drawing = false, title, caption, badge, spoken, onPress }: {
  picture: ImageSourcePropType;
  drawing?: boolean;
  title: string;
  caption?: string;
  badge?: 'play';
  spoken: string;
  onPress: () => void;
}): React.JSX.Element {
  return (
    <Pressable accessibilityRole="button" accessibilityLabel={spoken} onPress={onPress} style={({ pressed }) => [styles.pictureCard, pressed && styles.pressed]}>
      <View>
        <Image source={picture} resizeMode={drawing ? 'contain' : 'cover'} style={[styles.pictureImage, drawing && styles.pictureDrawing]} accessible={false} />
        {badge === 'play' ? (
          <View style={styles.playBadge} accessible={false}>
            <Ionicons name="play" size={16} color={palette.actionText} accessible={false} />
          </View>
        ) : null}
      </View>
      <Text numberOfLines={2} style={styles.pictureTitle}>{title}</Text>
      {caption ? <Text numberOfLines={1} style={styles.pictureCaption}>{caption}</Text> : null}
    </Pressable>
  );
}

/** For a family with no video yet: the three steps as pictures instead of a paragraph. */
function HowItWorks(): React.JSX.Element {
  const steps: { icon: IconName; label: string; tint: string }[] = [
    { icon: 'brush', label: 'Bé vẽ', tint: palette.warningSoft },
    { icon: 'camera', label: 'Chụp tranh', tint: '#F1E7FF' },
    { icon: 'film', label: 'Xem video', tint: '#DDF3E8' },
  ];
  return (
    <View accessible accessibilityLabel="Bé vẽ, chụp tranh, rồi xem video về bức tranh" style={styles.howCard}>
      {steps.map((step, index) => (
        <React.Fragment key={step.label}>
          {index > 0 ? <Ionicons name="chevron-forward" size={18} color={palette.idle} accessible={false} /> : null}
          <View style={styles.howStep}>
            <View style={[styles.howIcon, { backgroundColor: step.tint }]}>
              <Ionicons name={step.icon} size={26} color={palette.violetDeep} accessible={false} />
            </View>
            <Text numberOfLines={1} style={styles.howLabel}>{step.label}</Text>
          </View>
        </React.Fragment>
      ))}
    </View>
  );
}

/** The one thing to continue, and the only card on this screen that casts a shadow. */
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

  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={`Tiếp tục ${title}${childName ? ` của ${childName}` : ''}. ${state.label}`}
      onPress={onPress}
      style={({ pressed }) => [styles.continueCard, pressed && styles.pressed]}
    >
      <Image source={require('../../../../assets/home/home-story-hero.png')} resizeMode="cover" style={styles.continueThumb} accessible={false} />
      <View style={styles.continueCopy}>
        <Text numberOfLines={1} style={styles.continueTitle}>{title}</Text>
        {otherChild ? <Text numberOfLines={1} style={styles.continueMeta}>Của {childName}</Text> : null}
        {state.step !== null ? <StepPath stage={state.step} labels={false} /> : null}
        <Text numberOfLines={2} style={styles.runStateText}>{state.label}</Text>
      </View>
      <View style={styles.play}>
        <Ionicons name="play" size={18} color={palette.actionText} accessible={false} />
      </View>
    </Pressable>
  );
}

function ProfileAvatar({ name, size }: { name: string; size: number }): React.JSX.Element {
  const initials = useMemo(() => name.trim().slice(0, 1).toLocaleUpperCase('vi-VN'), [name]);
  return (
    <View style={[styles.avatar, { width: size, height: size }]}>
      {initials ? (
        <Text style={[styles.avatarText, size > 32 && styles.avatarTextLarge]}>{initials}</Text>
      ) : (
        <Ionicons name="happy-outline" size={size * 0.6} color={palette.actionText} accessible={false} />
      )}
    </View>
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
          <ScrollView style={styles.profileOptions} keyboardShouldPersistTaps="handled">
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
                  <ProfileAvatar name={profile.display_name} size={42} />
                  <Text numberOfLines={1} style={styles.profileOptionName}>{profile.display_name}</Text>
                  <Ionicons name={selected ? 'checkmark-circle' : 'ellipse-outline'} size={22} color={selected ? palette.violet : palette.fieldBorder} accessible={false} />
                </Pressable>
              );
            })}
            {!profiles.length ? <Text style={styles.emptyProfiles}>Tạo hồ sơ của bé để bắt đầu.</Text> : null}
          </ScrollView>
          <Pressable accessibilityRole="button" onPress={onManage} style={({ pressed }) => [styles.manageProfilesButton, pressed && styles.pressed]}>
            <Ionicons name="people-outline" size={20} color={palette.violet} accessible={false} />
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
  scroll: { flex: 1 },
  content: { width: '100%', maxWidth: 520, alignSelf: 'center', paddingHorizontal: 20, paddingTop: 8, paddingBottom: 24, gap: 16 },
  brandRow: { minHeight: 48, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  logo: { width: 124, height: 42 },
  round: { width: 44, height: 44, borderRadius: radius.full, backgroundColor: palette.white, alignItems: 'center', justifyContent: 'center' },
  profileSelector: { alignSelf: 'flex-start', maxWidth: '100%', minHeight: 44, paddingLeft: 7, paddingRight: 14, borderRadius: radius.full, backgroundColor: palette.lavender, flexDirection: 'row', alignItems: 'center', gap: 8 },
  profileName: { flexShrink: 1, color: palette.ink, fontSize: 15, lineHeight: 20, fontWeight: '700' },
  avatar: { borderRadius: radius.full, backgroundColor: palette.violet, alignItems: 'center', justifyContent: 'center' },
  avatarText: { color: palette.actionText, fontSize: 15, fontWeight: '800' },
  avatarTextLarge: { fontSize: 18 },
  headerActions: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  quotaChip: { minHeight: 44, paddingHorizontal: 14, borderRadius: radius.full, backgroundColor: palette.lavender, flexDirection: 'row', alignItems: 'center', gap: 6 },
  quotaChipText: { color: palette.violetDeep, fontSize: 15, lineHeight: 20, fontWeight: '800' },
  unreadDot: { position: 'absolute', top: 9, right: 10, width: 10, height: 10, borderRadius: radius.full, backgroundColor: palette.dangerFill, borderWidth: 2, borderColor: palette.white },
  hero: { width: '100%', height: 168, borderRadius: radius.m },
  section: { gap: 10 },
  sectionHeader: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  sectionTitle: { color: palette.ink, fontSize: 18, lineHeight: 24, fontWeight: '800' },
  moreButton: { minHeight: 44, paddingLeft: 8, flexDirection: 'row', alignItems: 'center', gap: 2 },
  moreText: { color: palette.violet, fontSize: 15, lineHeight: 20, fontWeight: '800' },
  rail: { gap: 12, paddingRight: 20 },
  pictureCard: { width: 156, gap: 6 },
  pictureImage: { width: 156, height: 108, borderRadius: radius.s, backgroundColor: palette.lavender },
  playBadge: { position: 'absolute', right: 8, bottom: 8, width: 32, height: 32, borderRadius: radius.full, backgroundColor: palette.violet, alignItems: 'center', justifyContent: 'center' },
  pictureDrawing: { backgroundColor: '#FEFAF2' },
  pictureTitle: { color: palette.ink, fontSize: 15, lineHeight: 20, fontWeight: '800' },
  pictureCaption: { color: palette.muted, fontSize: 13, lineHeight: 18 },
  howCard: { paddingVertical: 16, paddingHorizontal: 12, borderRadius: radius.m, backgroundColor: palette.white, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-around' },
  howStep: { alignItems: 'center', gap: 6, flexShrink: 1 },
  howIcon: { width: 56, height: 56, borderRadius: radius.full, alignItems: 'center', justifyContent: 'center' },
  howLabel: { color: palette.ink, fontSize: 13, lineHeight: 18, fontWeight: '700' },
  continueCard: { padding: 12, borderRadius: radius.m, backgroundColor: palette.white, flexDirection: 'row', alignItems: 'center', gap: 12, shadowColor: palette.violetDeep, shadowOffset: { width: 0, height: 6 }, shadowOpacity: 0.1, shadowRadius: 14, elevation: 3 },
  continueThumb: { width: 68, height: 68, borderRadius: radius.s },
  continueCopy: { flex: 1, minWidth: 0, gap: 4 },
  continueTitle: { color: palette.ink, fontSize: 15, lineHeight: 20, fontWeight: '800' },
  continueMeta: { color: palette.muted, fontSize: 13, lineHeight: 18 },
  runStateText: { color: palette.violet, fontSize: 13, lineHeight: 18, fontWeight: '800' },
  play: { width: 44, height: 44, borderRadius: radius.full, backgroundColor: palette.violet, alignItems: 'center', justifyContent: 'center' },
  createProfileLink: { minHeight: 48, paddingHorizontal: 12, borderRadius: radius.s, backgroundColor: palette.white, flexDirection: 'row', alignItems: 'center', gap: 8 },
  createProfileText: { flex: 1, color: palette.violetDeep, fontSize: 13, lineHeight: 18, fontWeight: '700' },
  pressed: { opacity: 0.82 },
  modalRoot: { flex: 1, justifyContent: 'flex-end' },
  modalScrim: { ...StyleSheet.absoluteFillObject, backgroundColor: 'rgba(40,20,81,0.34)' },
  profileSheet: { paddingHorizontal: 20, paddingTop: 10, paddingBottom: 12, borderTopLeftRadius: 20, borderTopRightRadius: 20, backgroundColor: palette.background, gap: 16 },
  sheetHandle: { alignSelf: 'center', width: 38, height: 4, borderRadius: radius.full, backgroundColor: palette.idle },
  sheetTitleRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 12 },
  sheetTitle: { flex: 1, color: palette.ink, fontSize: 18, lineHeight: 24, fontWeight: '800' },
  profileOptions: { maxHeight: 300 },
  profileOption: { minHeight: 62, paddingHorizontal: 12, paddingVertical: 8, borderRadius: radius.s, backgroundColor: palette.white, borderWidth: 2, borderColor: 'transparent', flexDirection: 'row', alignItems: 'center', gap: 12 },
  profileOptionSelected: { borderColor: palette.violet, backgroundColor: palette.lavender },
  profileOptionName: { flex: 1, minWidth: 0, color: palette.ink, fontSize: 15, lineHeight: 20, fontWeight: '800' },
  emptyProfiles: { paddingVertical: 16, color: palette.muted, fontSize: 15, lineHeight: 21, textAlign: 'center' },
  manageProfilesButton: { minHeight: 52, paddingHorizontal: 16, borderRadius: radius.full, backgroundColor: palette.lavender, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 8 },
  manageProfilesText: { color: palette.violetDeep, fontSize: 15, lineHeight: 20, fontWeight: '800' },
});
