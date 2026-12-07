import React, { useMemo, useState } from 'react';
import { Image, Modal, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { SafeAreaView } from 'react-native-safe-area-context';
import type { LessonSummary, ParentProfileViewV1, ParentStoryRunV1 } from '../../domain/types';
import { Notice, ScreenScrollView, StepPath, palette, radius, type FlowStage } from '../components/ui';

type Props = {
  profiles: ParentProfileViewV1[];
  selectedProfile: ParentProfileViewV1 | null;
  activeRun: ParentStoryRunV1 | null;
  lessons?: LessonSummary[];
  recentStories?: ParentStoryRunV1[];
  error: string;
  onStart: (profile?: ParentProfileViewV1) => void;
  onPickFromLibrary?: (profile?: ParentProfileViewV1) => void;
  onManageProfiles: () => void;
  onCreateProfile?: () => void;
  onSelectProfile?: (profile: ParentProfileViewV1) => void;
  onOpenNotifications?: () => void;
  onOpenLessons: () => void;
  onOpenStories?: () => void;
  onResumeRun: () => void;
};

const terminalRunStates = new Set(['COMPLETED', 'FAILED', 'ABANDONED', 'DELETE_PENDING', 'DELETED']);

export function HomeScreen({
  profiles,
  selectedProfile,
  activeRun,
  lessons = [],
  recentStories = [],
  error,
  onManageProfiles,
  onCreateProfile = onManageProfiles,
  onSelectProfile,
  onOpenNotifications = () => undefined,
  onOpenLessons,
  onOpenStories,
  onResumeRun,
}: Props): React.JSX.Element {
  const [profilePickerVisible, setProfilePickerVisible] = useState(false);
  const visibleRun = activeRun && !terminalRunStates.has(activeRun.run_state) ? activeRun : null;
  const activeRunProfile = visibleRun
    ? profiles.find((profile) => profile.profile_id === visibleRun.parent_profile_id) ?? null
    : null;
  const selectedLabel = selectedProfile?.display_name?.trim() || '';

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
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Mở thông báo"
            hitSlop={8}
            onPress={onOpenNotifications}
            style={({ pressed }) => [styles.round, pressed && styles.pressed]}
          >
            <Ionicons name="notifications-outline" size={22} color={palette.ink} accessible={false} />
          </Pressable>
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

        <View style={styles.intro}>
          <Text style={styles.introTitle}>Mỗi bức tranh, một câu chuyện</Text>
          <Text style={styles.introDescription}>Cùng bé biến nét vẽ thành video của riêng mình.</Text>
        </View>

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

        {lessons.length ? <View style={styles.lessonsSection}>
          <View style={styles.sectionHeading}>
            <Text style={styles.sectionTitle}>Bài học sáng tạo</Text>
            <Pressable accessibilityRole="button" accessibilityLabel="Xem thêm bài học" onPress={onOpenLessons} style={styles.moreButton}><Text style={styles.moreText}>Xem thêm</Text></Pressable>
          </View>
          {lessons.map((lesson) => <ExploreTile key={lesson.version_id} icon="book-outline" title={lesson.title} subtitle={lesson.topic || 'Bài học'} onPress={onOpenLessons} />)}
        </View> : null}
        {recentStories.length && onOpenStories ? <View style={styles.lessonsSection}>
          <View style={styles.sectionHeading}>
            <Text style={styles.sectionTitle}>Câu chuyện của bé</Text>
            <Pressable accessibilityRole="button" accessibilityLabel="Xem thêm câu chuyện" onPress={onOpenStories} style={styles.moreButton}><Text style={styles.moreText}>Xem thêm</Text></Pressable>
          </View>
          {recentStories.map((run) => <ExploreTile key={run.run_id} icon="play-circle-outline" title={run.story?.title?.trim() || 'Câu chuyện của bé'} subtitle={storyDate(run.created_at)} onPress={onOpenStories} />)}
        </View> : null}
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
      <View style={styles.continueThumb}><Ionicons name="book-outline" size={26} color={palette.violet} accessible={false} /></View>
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

function ExploreTile({
  icon,
  title,
  subtitle,
  onPress,
}: {
  icon: React.ComponentProps<typeof Ionicons>['name'];
  title: string;
  subtitle: string;
  onPress: () => void;
}): React.JSX.Element {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={`${title}. ${subtitle}`}
      onPress={onPress}
      style={({ pressed }) => [styles.tile, pressed && styles.pressed]}
    >
      <View style={styles.tileIcon}><Ionicons name={icon} size={23} color={palette.violet} accessible={false} /></View>
      <View style={styles.tileCopy}>
        <Text style={styles.tileTitle}>{title}</Text>
        <Text style={styles.tileSubtitle}>{subtitle}</Text>
      </View>
      <Ionicons name="chevron-forward" size={20} color={palette.violet} accessible={false} />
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

function storyDate(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? 'Đã hoàn tất' : date.toLocaleDateString('vi-VN');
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
  content: { width: '100%', maxWidth: 520, alignSelf: 'center', paddingHorizontal: 20, paddingTop: 8, paddingBottom: 32, gap: 18 },
  brandRow: { minHeight: 48, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  logo: { width: 124, height: 42 },
  round: { width: 48, height: 48, borderRadius: radius.full, backgroundColor: palette.white, alignItems: 'center', justifyContent: 'center' },
  profileSelector: { alignSelf: 'flex-start', maxWidth: '100%', minHeight: 48, paddingLeft: 7, paddingRight: 14, borderRadius: radius.full, backgroundColor: palette.lavender, flexDirection: 'row', alignItems: 'center', gap: 8 },
  profileName: { flexShrink: 1, color: palette.ink, fontSize: 15, lineHeight: 20, fontWeight: '700' },
  createProfileLink: { minHeight: 48, paddingHorizontal: 12, borderRadius: radius.s, backgroundColor: palette.white, flexDirection: 'row', alignItems: 'center', gap: 8 },
  createProfileText: { flex: 1, color: palette.violetDeep, fontSize: 13, lineHeight: 18, fontWeight: '700' },
  avatar: { borderRadius: radius.full, backgroundColor: palette.violet, alignItems: 'center', justifyContent: 'center' },
  avatarText: { color: palette.actionText, fontSize: 15, fontWeight: '800' },
  avatarTextLarge: { fontSize: 18 },
  intro: { gap: 4, paddingTop: 2 },
  introTitle: { color: palette.ink, fontSize: 23, lineHeight: 29, fontWeight: '800', letterSpacing: -0.5 },
  introDescription: { color: palette.muted, fontSize: 14, lineHeight: 20 },
  hero: { width: '100%', height: 216, borderRadius: radius.m },
  lessonsSection: { gap: 10 },
  sectionHeading: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 12 },
  sectionTitle: { color: palette.ink, fontSize: 18, lineHeight: 24, fontWeight: '800', flexShrink: 1 },
  moreButton: { minHeight: 48, justifyContent: 'center', paddingHorizontal: 4 },
  moreText: { color: palette.violetDeep, fontSize: 13, fontWeight: '800' },
  continueCard: { padding: 12, borderRadius: radius.m, backgroundColor: palette.white, flexDirection: 'row', alignItems: 'center', gap: 12, shadowColor: palette.violetDeep, shadowOffset: { width: 0, height: 6 }, shadowOpacity: 0.1, shadowRadius: 14, elevation: 3 },
  continueThumb: { width: 68, height: 68, borderRadius: radius.s, backgroundColor: palette.lavender, alignItems: 'center', justifyContent: 'center' },
  continueCopy: { flex: 1, minWidth: 0, gap: 4 },
  continueTitle: { color: palette.ink, fontSize: 15, lineHeight: 20, fontWeight: '800' },
  continueMeta: { color: palette.muted, fontSize: 13, lineHeight: 18 },
  runStateText: { color: palette.violet, fontSize: 13, lineHeight: 18, fontWeight: '800' },
  play: { width: 44, height: 44, borderRadius: radius.full, backgroundColor: palette.violet, alignItems: 'center', justifyContent: 'center' },
  tile: { minHeight: 76, paddingHorizontal: 14, borderRadius: radius.m, backgroundColor: palette.white, flexDirection: 'row', alignItems: 'center', gap: 12, shadowColor: palette.violetDeep, shadowOffset: { width: 0, height: 5 }, shadowOpacity: 0.07, shadowRadius: 14, elevation: 2 },
  tileIcon: { width: 44, height: 44, borderRadius: radius.s, backgroundColor: palette.lavender, alignItems: 'center', justifyContent: 'center' },
  tileCopy: { flex: 1, minWidth: 0, gap: 2 },
  tileTitle: { color: palette.ink, fontSize: 15, lineHeight: 20, fontWeight: '800' },
  tileSubtitle: { color: palette.muted, fontSize: 13, lineHeight: 18 },
  pressed: { opacity: 0.82 },
  modalRoot: { flex: 1, justifyContent: 'flex-end' },
  modalScrim: { ...StyleSheet.absoluteFillObject, backgroundColor: 'rgba(40,20,81,0.34)' },
  profileSheet: { paddingHorizontal: 20, paddingTop: 10, paddingBottom: 12, borderTopLeftRadius: 20, borderTopRightRadius: 20, backgroundColor: palette.background, gap: 16 },
  sheetHandle: { alignSelf: 'center', width: 38, height: 4, borderRadius: radius.full, backgroundColor: palette.idle },
  sheetTitleRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 12 },
  sheetTitle: { flex: 1, color: palette.ink, fontSize: 18, lineHeight: 24, fontWeight: '800' },
  profileOptions: { gap: 8, maxHeight: 300 },
  profileOption: { minHeight: 62, marginBottom: 8, paddingHorizontal: 12, paddingVertical: 8, borderRadius: radius.s, backgroundColor: palette.white, borderWidth: 2, borderColor: 'transparent', flexDirection: 'row', alignItems: 'center', gap: 12 },
  profileOptionSelected: { borderColor: palette.violet, backgroundColor: palette.lavender },
  profileOptionName: { flex: 1, minWidth: 0, color: palette.ink, fontSize: 15, lineHeight: 20, fontWeight: '800' },
  emptyProfiles: { paddingVertical: 16, color: palette.muted, fontSize: 15, lineHeight: 21, textAlign: 'center' },
  manageProfilesButton: { minHeight: 52, paddingHorizontal: 16, borderRadius: radius.full, backgroundColor: palette.lavender, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 8 },
  manageProfilesText: { color: palette.violetDeep, fontSize: 15, lineHeight: 20, fontWeight: '800' },
});
