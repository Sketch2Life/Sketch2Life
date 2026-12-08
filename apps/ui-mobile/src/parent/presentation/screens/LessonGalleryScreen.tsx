import React, { useState } from 'react';
import { ActivityIndicator, Image, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import type { LessonDetail, LessonInvitation, LessonSummary, ParentGroupInvitation } from '../../domain/types';
import { LessonFeedbackSection } from '../components/LessonFeedbackSection';
import { LessonSearchField } from '../components/LessonSearchField';
import type { LessonFeedbackState } from '../navigation/useLessonFeedback';
import { Card, Notice, ScreenFrame, SecondaryButton, SectionTitle, TextButton, palette } from '../components/ui';
import { ALL_LESSONS_TOPIC, buildLessonCatalogViewModel } from './catalogViewModel';
import { lessonPicture, pictureForText } from '../components/topicVisuals';

type Props = {
  lessons: LessonSummary[];
  selectedLesson: LessonDetail | null;
  selectedPresetVersionId: string | null;
  lessonInvitations: LessonInvitation[];
  groupInvitations: ParentGroupInvitation[];
  loading: boolean;
  loadingId: string;
  error: string;
  onOpenLesson: (lessonId: string) => void;
  onUseLesson: (lesson: LessonDetail) => void;
  /** FEAT-117: open the lesson as slides, with the strokes of each drawing step. */
  onOpenSlides?: (lesson: LessonDetail) => void;
  onAcceptLessonInvitation: (invitationId: string) => void;
  onDeclineLessonInvitation: (invitationId: string) => void;
  onAcceptGroupInvitation: (membershipId: string) => void;
  onBack: () => void;
  onRetry?: () => void;
  onClearError?: () => void;
  mode?: 'gallery' | 'picker';
  /** The conversation with the teacher about the open lesson; shown in the gallery, not in the picker. */
  feedback?: LessonFeedbackState;
  onOpenGroups?: () => void;
};

function lessonInvitationStateLabel(state: string): string {
  switch (state.toUpperCase()) {
    case 'PENDING':
    case 'INVITED': return 'Đang chờ phản hồi';
    case 'ACCEPTED':
    case 'ACTIVE': return 'Đã chấp nhận';
    case 'DECLINED': return 'Đã từ chối';
    case 'REVOKED': return 'Đã thu hồi';
    case 'EXPIRED': return 'Đã hết hạn';
    default: return 'Chưa xác định';
  }
}

function parentGroupInvitationStateLabel(state: ParentGroupInvitation['state']): string {
  switch (state) {
    case 'INVITED': return 'Đang chờ bạn chấp nhận';
    case 'ACTIVE': return 'Đã tham gia';
    case 'REVOKED': return 'Đã thu hồi';
    case 'EXPIRED': return 'Đã hết hạn';
  }
}

function accessLabel(source: LessonSummary['access_source']): string {
  return source === 'PUBLIC' ? 'Công khai' : 'Được chia sẻ';
}

function expiryLabel(value: string | null): string | null {
  if (!value) return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return null;
  return `Có hiệu lực đến ${date.toLocaleDateString('vi-VN')}`;
}

function drawingSteps(value: string): string[] {
  return value.trim().split(/(?=Bước\s+\d+\s*:)/iu).map((step) => step.trim()).filter(Boolean);
}

function StatusPill({ label, selected = false, warm = false }: { label: string; selected?: boolean; warm?: boolean }): React.JSX.Element {
  return (
    <View style={[styles.statusPill, warm && styles.statusPillWarm, selected && styles.statusPillSelected]}>
      <Text style={[styles.statusPillText, warm && styles.statusPillTextWarm, selected && styles.statusPillTextSelected]} numberOfLines={1}>{label}</Text>
    </View>
  );
}

function PrimaryLessonButton({
  label,
  onPress,
  disabled = false,
  busy = false,
}: {
  label: string;
  onPress: () => void;
  disabled?: boolean;
  busy?: boolean;
}): React.JSX.Element {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ disabled: disabled || busy, busy }}
      disabled={disabled || busy}
      onPress={onPress}
      style={({ pressed }) => [styles.primaryLessonButton, (disabled || busy) && styles.primaryLessonButtonDisabled, pressed && styles.lessonRowPressed]}
    >
      {busy ? <ActivityIndicator color={colors.purple} /> : null}
      <Text style={[styles.primaryLessonButtonText, (disabled || busy) && styles.primaryLessonButtonTextDisabled]}>{label}</Text>
    </Pressable>
  );
}

function LessonRow({
  lesson,
  isOpen,
  isPreset,
  busy,
  onPress,
}: {
  lesson: LessonSummary;
  isOpen: boolean;
  isPreset: boolean;
  busy: boolean;
  onPress: () => void;
}): React.JSX.Element {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={`${lesson.title}, ${lesson.topic || 'bài học'}, ${lesson.activity_count} hoạt động, ${accessLabel(lesson.access_source)}`}
      accessibilityHint={isOpen ? 'Chạm để thu gọn nội dung' : 'Chạm để xem nội dung bài học'}
      accessibilityState={{ selected: isOpen, expanded: isOpen, busy }}
      onPress={onPress}
      disabled={busy}
      style={({ pressed }) => [styles.lessonRow, isOpen && styles.lessonRowOpen, pressed && styles.lessonRowPressed]}
    >
      <View style={[styles.lessonIconTile, isOpen && styles.lessonIconTileOpen]}>
        {/* FEAT-115: the topic picture says what the lesson is about, so the topic line is gone. */}
        <Image source={lessonPicture(lesson.title) ?? pictureForText(lesson.topic, lesson.title)} resizeMode="cover" style={styles.lessonPicture} accessible={false} />
        {busy ? <View style={styles.lessonBusy}><ActivityIndicator size="small" color={colors.purple} /></View> : null}
      </View>
      <View style={styles.lessonRowCopy}>
        <Text style={styles.lessonTitle} numberOfLines={2}>{lesson.title}</Text>
        <View style={styles.lessonMetaRow}>
          <StatusPill label={accessLabel(lesson.access_source)} warm={lesson.access_source === 'SHARED'} />
          <Text style={styles.activityCount}>{lesson.activity_count} hoạt động</Text>
        </View>
      </View>
      <View style={styles.lessonRowEnd}>
        {isPreset ? <Ionicons name="checkmark-circle" size={20} color={colors.purple} accessible={false} /> : null}
        <Ionicons name={isOpen ? 'chevron-down' : 'chevron-forward'} size={19} color={colors.mutedPurple} accessible={false} />
      </View>
    </Pressable>
  );
}

function DetailSection({
  icon,
  title,
  children,
}: React.PropsWithChildren<{ icon: React.ComponentProps<typeof Ionicons>['name']; title: string }>): React.JSX.Element {
  return (
    <View style={styles.detailSection}>
      <View style={styles.detailSectionHeading}>
        <Ionicons name={icon} size={18} color={colors.purple} accessible={false} />
        <Text style={styles.detailSectionTitle}>{title}</Text>
      </View>
      {children}
    </View>
  );
}

export function LessonGalleryScreen(props: Props): React.JSX.Element {
  const isPicker = props.mode === 'picker';
  const [selectedTopic, setSelectedTopic] = useState(ALL_LESSONS_TOPIC);
  const [query, setQuery] = useState('');
  const [inbox, setInbox] = useState(false);
  const [inboxTab, setInboxTab] = useState<'lessons' | 'groups'>('lessons');
  const catalog = buildLessonCatalogViewModel(props.lessons, selectedTopic, query);
  const showTopicFilters = !isPicker && catalog.topics.length > 1;
  const selectedVersion = props.selectedLesson
    ? props.selectedPresetVersionId === props.selectedLesson.version_id
    : false;
  const waitingLessons = props.lessonInvitations.filter((item) => ['PENDING', 'INVITED'].includes(item.state.toUpperCase())).length;
  const waitingGroups = props.groupInvitations.filter((item) => item.state === 'INVITED').length;
  const waiting = waitingLessons + waitingGroups;
  const errorNotice = props.error ? <Notice text={props.error} tone="error" actionLabel="Thử lại" onAction={props.onRetry} /> : null;
  const showAll = (): void => { setQuery(''); setSelectedTopic(ALL_LESSONS_TOPIC); };

  const detail = props.selectedLesson ? (
    <Card style={styles.detailCard}>
      <View style={styles.detailHeader}>
        <View style={styles.detailHeaderCopy}>
          <Text style={styles.detailEyebrow}>Nội dung giáo án</Text>
          <Text style={styles.detailTitle}>{props.selectedLesson.title}</Text>
          <Text style={styles.detailMeta}>Phiên bản {props.selectedLesson.version_no} · {accessLabel(props.selectedLesson.access_source)}</Text>
        </View>
        {selectedVersion ? <StatusPill label="Đang dùng" selected /> : null}
      </View>

      {props.selectedLesson.drawing_subject.trim() ? (
        <View style={styles.subjectCallout}>
          <Ionicons name="color-palette-outline" size={20} color={colors.purple} accessible={false} />
          <View style={styles.subjectCopy}>
            <Text style={styles.subjectLabel}>Cùng bé vẽ</Text>
            <Text style={styles.subjectTitle}>{props.selectedLesson.drawing_subject}</Text>
          </View>
        </View>
      ) : null}

      {props.selectedLesson.objectives.length > 0 ? (
        <DetailSection icon="compass-outline" title="Bé sẽ khám phá">
          {props.selectedLesson.objectives.map((objective, index) => (
            <View key={`${objective}-${index}`} style={styles.bulletRow}>
              <View style={styles.bullet} />
              <Text style={styles.bodyText}>{objective}</Text>
            </View>
          ))}
        </DetailSection>
      ) : null}

      {props.selectedLesson.drawing_steps_text.trim() ? (
        <DetailSection icon="create-outline" title="Các bước vẽ">
          {drawingSteps(props.selectedLesson.drawing_steps_text).map((step, index) => {
            const match = /^Bước\s+(\d+)\s*:\s*/iu.exec(step);
            return (
              <View key={`${index}-${step}`} style={styles.stepRow}>
                <View style={styles.stepNumber}><Text style={styles.stepNumberText}>{match?.[1] ?? index + 1}</Text></View>
                <Text style={styles.stepText}>{match ? step.slice(match[0].length).trim() : step}</Text>
              </View>
            );
          })}
        </DetailSection>
      ) : null}

      {props.selectedLesson.subject_learning_notes.trim() ? (
        <DetailSection icon="chatbubble-ellipses-outline" title="Gợi ý trò chuyện">
          <Text style={styles.bodyText}>{props.selectedLesson.subject_learning_notes}</Text>
        </DetailSection>
      ) : null}

      {props.selectedLesson.script_following_allowed && props.selectedLesson.script_direction?.trim() ? (
        <DetailSection icon="musical-notes-outline" title="Gợi ý kể chuyện">
          <Text style={styles.bodyText}>{props.selectedLesson.script_direction}</Text>
        </DetailSection>
      ) : null}

      {props.selectedLesson.activities.length > 0 ? (
        <DetailSection icon="leaf-outline" title={`Hoạt động cùng bé · ${props.selectedLesson.activities.length}`}>
          {props.selectedLesson.activities.map((activity, index) => (
            <View key={`${activity.title}-${index}`} style={styles.activityItem}>
              <Text style={styles.activityTitle}>{activity.title}</Text>
              {activity.objective.trim() ? <Text style={styles.bodyText}>{activity.objective}</Text> : null}
              {activity.materials_text.trim() ? <Text style={styles.activityMeta}>Chuẩn bị: {activity.materials_text}</Text> : null}
              {activity.instructions_text.trim() ? <Text style={styles.bodyText}>{activity.instructions_text}</Text> : null}
              {activity.safety_notes.trim() ? <Text style={styles.safetyNote}>Lưu ý an toàn: {activity.safety_notes}</Text> : null}
            </View>
          ))}
        </DetailSection>
      ) : null}

      {props.onOpenSlides ? (
        <SecondaryButton icon="albums-outline" label="Xem dạng slide" onPress={() => props.onOpenSlides?.(props.selectedLesson!)} />
      ) : null}
      <PrimaryLessonButton
        label={isPicker ? (selectedVersion ? 'Bài học đã được chọn' : 'Chọn bài học này') : 'Dùng bài học này'}
        disabled={isPicker && selectedVersion}
        onPress={() => props.onUseLesson(props.selectedLesson!)}
      />
      {props.feedback && !isPicker ? <LessonFeedbackSection state={props.feedback} /> : null}
    </Card>
  ) : null;
  if (inbox && !isPicker) {
    const lessonOpen = (state: string): boolean => ['PENDING', 'INVITED'].includes(state.toUpperCase());
    // Waiting invitations come first; answered ones sit below under their own heading.
    const lessonItems = [...props.lessonInvitations].sort((a, b) => Number(lessonOpen(b.state)) - Number(lessonOpen(a.state)));
    const groupItems = [...props.groupInvitations].sort((a, b) => Number(b.state === 'INVITED') - Number(a.state === 'INVITED'));
    return (
      <ScreenFrame title="Lời mời" onBack={() => { props.onClearError?.(); setInbox(false); }} safeAreaEdges={['top', 'right', 'left']}>
        {errorNotice}

        <View style={styles.inboxTabs} accessibilityRole="tablist">
          {([['lessons', 'Giáo án', waitingLessons], ['groups', 'Nhóm phụ huynh', waitingGroups]] as const).map(([id, label, count]) => (
            <Pressable
              key={id}
              accessibilityRole="tab"
              accessibilityLabel={count > 0 ? `${label}, ${count} đang chờ trả lời` : label}
              accessibilityState={{ selected: inboxTab === id }}
              onPress={() => setInboxTab(id)}
              style={[styles.inboxTab, inboxTab === id && styles.inboxTabSelected]}
            >
              <Text style={[styles.inboxTabText, inboxTab === id && styles.inboxTabTextSelected]}>{label}</Text>
              {count > 0 ? <View style={styles.inboxCount}><Text style={styles.inboxCountText}>{count}</Text></View> : null}
            </Pressable>
          ))}
        </View>

        {inboxTab === 'lessons' ? (
          <>
            {!props.loading && !props.error && lessonItems.length === 0 ? (
              <Card style={styles.invitationCard}><Text style={styles.stateBody}>Chưa có lời mời bài học nào.</Text></Card>
            ) : null}
            {lessonItems.map((item, index) => {
              const canRespond = lessonOpen(item.state);
              const actionBusy = props.loadingId === item.access_grant_id;
              const expires = expiryLabel(item.expires_at);
              const firstAnswered = !canRespond && (index === 0 || lessonOpen(lessonItems[index - 1]!.state));
              return (
                <React.Fragment key={item.access_grant_id}>
                  {firstAnswered ? <SectionTitle>Đã trả lời</SectionTitle> : null}
                  <Card style={styles.invitationCard}>
                    <View style={styles.invitationItemTitleRow}>
                      {canRespond ? <View style={styles.newDot} accessible={false} /> : null}
                      <Text style={styles.invitationTitle}>Bài học được chia sẻ</Text>
                      <StatusPill label={lessonInvitationStateLabel(item.state)} selected={canRespond} />
                    </View>
                    {expires ? <Text style={styles.activityMeta}>{expires}</Text> : null}
                    {canRespond ? (
                      <View style={styles.invitationActions}>
                        <PrimaryLessonButton
                          label={actionBusy ? 'Đang xử lý…' : 'Chấp nhận'}
                          busy={actionBusy}
                          disabled={Boolean(props.loadingId)}
                          onPress={() => props.onAcceptLessonInvitation(item.access_grant_id)}
                        />
                        <TextButton
                          label="Từ chối"
                          disabled={Boolean(props.loadingId)}
                          onPress={() => props.onDeclineLessonInvitation(item.access_grant_id)}
                        />
                      </View>
                    ) : null}
                  </Card>
                </React.Fragment>
              );
            })}
          </>
        ) : (
          <>
            {!props.loading && !props.error && groupItems.length === 0 ? (
              <Card style={styles.invitationCard}><Text style={styles.stateBody}>Chưa có lời mời nhóm nào.</Text></Card>
            ) : null}
            {groupItems.map((item) => {
              const actionBusy = props.loadingId === item.membership_id;
              return (
                <Card key={item.membership_id} style={styles.invitationCard}>
                  <View style={styles.invitationItemTitleRow}>
                    {item.state === 'INVITED' ? <View style={styles.newDot} accessible={false} /> : null}
                    <Text style={styles.invitationTitle}>Nhóm phụ huynh</Text>
                    <StatusPill label={parentGroupInvitationStateLabel(item.state)} selected={item.state === 'INVITED'} />
                  </View>
                  {item.state === 'INVITED' ? (
                    <SecondaryButton
                      label={actionBusy ? 'Đang xử lý…' : 'Chấp nhận lời mời'}
                      disabled={Boolean(props.loadingId)}
                      onPress={() => props.onAcceptGroupInvitation(item.membership_id)}
                    />
                  ) : null}
                </Card>
              );
            })}
            {props.onOpenGroups ? <TextButton label="Xem các nhóm của bạn" onPress={props.onOpenGroups} /> : null}
          </>
        )}
      </ScreenFrame>
    );
  }

  return (
    <ScreenFrame
      title={isPicker ? 'Chọn bài học' : 'Kho giáo án'}
      onBack={isPicker ? props.onBack : undefined}
      scrollKey={props.selectedLesson?.version_id ?? props.loadingId}
      safeAreaEdges={isPicker ? ['top', 'right', 'bottom', 'left'] : ['top', 'right', 'left']}
    >
      {errorNotice}

      <View style={styles.searchRow}>
        <LessonSearchField value={query} onChange={setQuery} />
        {isPicker ? null : (
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={waiting > 0 ? `Lời mời và nhóm phụ huynh, ${waiting} đang chờ phản hồi` : 'Lời mời và nhóm phụ huynh'}
            onPress={() => { props.onClearError?.(); setInbox(true); }}
            style={({ pressed }) => [styles.inboxButton, pressed && styles.lessonRowPressed]}
          >
            <Ionicons name="mail-outline" size={20} color={colors.purple} accessible={false} />
            <Text style={styles.inboxLabel}>Lời mời</Text>
            {waiting > 0 ? <View style={styles.inboxCount}><Text style={styles.inboxCountText}>{waiting}</Text></View> : null}
          </Pressable>
        )}
      </View>

      {props.lessons.length > 0 || props.loading || !props.error ? <View style={styles.catalogCard}>
        {showTopicFilters ? (
          <ScrollView
            horizontal
            showsHorizontalScrollIndicator={false}
            contentContainerStyle={styles.topicFilters}
            bounces={false}
            overScrollMode="never"
          >
            {catalog.topics.map((topic) => {
              const selected = catalog.selectedTopic === topic;
              return (
                <Pressable
                  key={topic}
                  accessibilityRole="button"
                  accessibilityLabel={`Chủ đề ${topic}`}
                  accessibilityState={{ selected }}
                  onPress={() => setSelectedTopic(topic)}
                  style={({ pressed }) => [styles.topicChip, selected && styles.topicChipSelected, pressed && styles.topicChipPressed]}
                >
                  <Text style={[styles.topicChipText, selected && styles.topicChipTextSelected]}>{topic}</Text>
                </Pressable>
              );
            })}
          </ScrollView>
        ) : null}

        {catalog.visibleLessons.length > 0 ? (
          <View style={styles.resultHeading}>
            <Text style={styles.resultTitle}>Bài học cho bé</Text>
            <Text accessibilityLiveRegion="polite" style={styles.resultCount}>{catalog.visibleLessons.length} giáo án</Text>
          </View>
        ) : null}

        {props.loading && props.lessons.length === 0 ? (
          <View style={styles.loadingState}>
            <ActivityIndicator color={colors.purple} />
            <Text style={styles.stateBody}>Đang tải bài học…</Text>
          </View>
        ) : null}

        {catalog.emptyState === 'no-lessons' && !props.loading && !props.error ? (
          <View style={styles.emptyState}>
            <View style={styles.emptyIconTile}>
              <Ionicons name="book-outline" size={29} color={colors.purple} accessible={false} />
            </View>
            <Text style={styles.emptyTitle}>Chưa có bài học</Text>
            <Text style={styles.emptyBody}>Giáo án công khai và giáo án trường chia sẻ cho bạn sẽ hiện ở đây.</Text>
          </View>
        ) : null}

        {catalog.emptyState === 'no-match' ? (
          <View style={styles.emptyState}>
            <View style={styles.emptyIconTile}>
              <Ionicons name="search" size={29} color={colors.purple} accessible={false} />
            </View>
            <Text style={styles.emptyTitle}>Không tìm thấy giáo án</Text>
            <TextButton label="Xóa tìm kiếm" onPress={showAll} />
          </View>
        ) : null}

        {catalog.visibleLessons.map((lesson) => {
          const isOpen = props.selectedLesson?.lesson_id === lesson.lesson_id && props.selectedLesson.version_id === lesson.version_id;
          return (
            <React.Fragment key={`${lesson.lesson_id}:${lesson.version_id}`}>
              <LessonRow
                lesson={lesson}
                isOpen={isOpen}
                isPreset={props.selectedPresetVersionId === lesson.version_id}
                busy={props.loadingId === lesson.lesson_id}
                onPress={() => props.onOpenLesson(lesson.lesson_id)}
              />
              {/* The lesson opens under the row that was tapped, not under the whole list. */}
              {isOpen ? detail : null}
            </React.Fragment>
          );
        })}
      </View> : null}

      {props.loadingId && props.selectedLesson === null && props.lessons.length > 0 ? (
        <View style={styles.inlineLoading}>
          <ActivityIndicator size="small" color={colors.purple} />
          <Text style={styles.stateBody}>Đang mở chi tiết bài học…</Text>
        </View>
      ) : null}

    </ScreenFrame>
  );
}

const colors = {
  purple: '#7435D5',
  deepPurple: '#281451',
  lavender: '#F1E7FF',
  softLavender: '#F8F3FF',
  border: '#E4D6F5',
  mutedPurple: '#796C8D',
  warmSurface: '#FFFAF6',
};

const styles = StyleSheet.create({
  searchRow: { flexDirection: 'row', alignItems: 'center', gap: 10, marginTop: 4 },
  inboxButton: {
    minWidth: 52,
    minHeight: 52,
    paddingHorizontal: 14,
    borderRadius: 20,
    backgroundColor: '#FFFFFF',
    borderWidth: 1.5,
    borderColor: colors.border,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
    shadowColor: '#281451',
    shadowOpacity: 0.06,
    shadowRadius: 8,
    shadowOffset: { width: 0, height: 3 },
    elevation: 2,
  },
  inboxCount: { minWidth: 22, height: 22, paddingHorizontal: 6, borderRadius: 999, backgroundColor: palette.dangerFill, alignItems: 'center', justifyContent: 'center' },
  inboxTabs: { flexDirection: 'row', gap: 6, padding: 4, borderRadius: 999, backgroundColor: colors.lavender },
  inboxTab: { flex: 1, minHeight: 48, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 6, borderRadius: 999 },
  inboxTabSelected: { backgroundColor: '#FFFFFF' },
  inboxTabText: { color: colors.mutedPurple, fontSize: 15, lineHeight: 20, fontWeight: '800' },
  inboxTabTextSelected: { color: colors.deepPurple },
  newDot: { width: 10, height: 10, borderRadius: 999, backgroundColor: palette.dangerFill },
  inboxCountText: { color: '#FFFFFF', fontSize: 13, lineHeight: 18, fontWeight: '800' },
  inboxLabel: { color: colors.purple, fontSize: 15, lineHeight: 20, fontWeight: '800' },
  resultHeading: { alignItems: 'baseline', flexDirection: 'row', justifyContent: 'space-between', marginTop: 9 },
  resultTitle: { color: colors.deepPurple, fontSize: 18, fontWeight: '800', lineHeight: 25 },
  resultCount: { color: colors.mutedPurple, fontSize: 13, lineHeight: 18 },
  catalogCard: { gap: 13, minWidth: 0 },
  topicFilters: { alignItems: 'center', gap: 8, paddingRight: 4, paddingVertical: 2 },
  topicChip: {
    alignItems: 'center',
    backgroundColor: colors.warmSurface,
    borderColor: colors.border,
    borderRadius: 999,
    borderWidth: 1,
    justifyContent: 'center',
    minHeight: 48,
    paddingHorizontal: 16,
  },
  topicChipSelected: { backgroundColor: colors.purple, borderColor: colors.purple },
  topicChipPressed: { opacity: 0.78 },
  topicChipText: { color: colors.deepPurple, fontSize: 13, fontWeight: '700' },
  topicChipTextSelected: { color: '#FFFFFF' },
  lessonRow: {
    alignItems: 'center',
    backgroundColor: '#FFFFFF',
    borderColor: '#EEE5F6',
    borderRadius: 20,
    borderWidth: 1,
    flexDirection: 'row',
    gap: 11,
    minHeight: 90,
    paddingHorizontal: 13,
    paddingVertical: 13,
    shadowColor: '#281451',
    shadowOpacity: 0.055,
    shadowRadius: 10,
    shadowOffset: { width: 0, height: 3 },
    elevation: 2,
  },
  lessonRowOpen: { backgroundColor: '#F9F5FF', borderColor: '#B692EA' },
  lessonRowPressed: { opacity: 0.82 },
  lessonIconTile: {
    alignItems: 'center',
    backgroundColor: '#F1E7FF',
    borderRadius: 12,
    height: 72,
    justifyContent: 'center',
    overflow: 'hidden',
    width: 72,
  },
  lessonPicture: { height: '100%', width: '100%' },
  lessonBusy: { ...StyleSheet.absoluteFillObject, alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(255,255,255,0.7)' },
  lessonIconTileOpen: { backgroundColor: '#E5D4FF' },
  lessonRowCopy: { flex: 1, gap: 4, minWidth: 0 },
  lessonTitle: { color: colors.deepPurple, fontSize: 15, fontWeight: '800', lineHeight: 21 },
  lessonTopic: { color: palette.muted, fontSize: 13, lineHeight: 18 },
  lessonMetaRow: { alignItems: 'center', flexDirection: 'row', flexWrap: 'wrap', gap: 7, marginTop: 3 },
  statusPill: {
    alignSelf: 'flex-start',
    backgroundColor: '#F1E7FF',
    borderRadius: 999,
    justifyContent: 'center',
    minHeight: 23,
    paddingHorizontal: 9,
    paddingVertical: 3,
  },
  statusPillWarm: { backgroundColor: palette.warningSoft },
  statusPillSelected: { backgroundColor: '#E8D9FF' },
  statusPillText: { color: colors.deepPurple, fontSize: 13, fontWeight: '700', lineHeight: 18 },
  statusPillTextWarm: { color: palette.warning, fontWeight: '800' },
  statusPillTextSelected: { color: colors.purple },
  activityCount: { color: colors.mutedPurple, fontSize: 13, lineHeight: 18 },
  lessonRowEnd: { alignItems: 'center', gap: 7, justifyContent: 'center' },
  loadingState: { alignItems: 'center', flexDirection: 'row', gap: 11, paddingVertical: 14 },
  inlineLoading: { alignItems: 'center', flexDirection: 'row', gap: 10, paddingHorizontal: 5, paddingVertical: 3 },
  stateBody: { color: palette.muted, fontSize: 13, lineHeight: 19, flexShrink: 1 },
  emptyState: { alignItems: 'center', gap: 8, paddingHorizontal: 18, paddingVertical: 23 },
  emptyIconTile: {
    alignItems: 'center',
    backgroundColor: colors.lavender,
    borderRadius: 20,
    height: 62,
    justifyContent: 'center',
    marginBottom: 3,
    width: 62,
  },
  emptyTitle: { color: colors.deepPurple, fontSize: 17, fontWeight: '800', lineHeight: 23, textAlign: 'center' },
  emptyBody: { color: colors.mutedPurple, fontSize: 15, lineHeight: 21, textAlign: 'center', maxWidth: 300 },
  detailCard: {
    backgroundColor: '#FFFFFF',
    borderColor: colors.border,
    borderRadius: 20,
    borderWidth: 1,
    gap: 20,
    padding: 18,
    minWidth: 0,
    shadowColor: '#281451',
    shadowOpacity: 0.06,
    shadowRadius: 14,
    shadowOffset: { width: 0, height: 5 },
    elevation: 2,
  },
  detailHeader: { gap: 10 },
  detailHeaderCopy: { gap: 6 },
  detailEyebrow: { color: colors.purple, fontSize: 13, fontWeight: '800' },
  detailTitle: { color: colors.deepPurple, fontSize: 20, fontWeight: '800', lineHeight: 27 },
  detailMeta: { color: colors.mutedPurple, fontSize: 13, lineHeight: 18 },
  subjectCallout: { alignItems: 'center', backgroundColor: colors.softLavender, borderRadius: 12, flexDirection: 'row', gap: 12, padding: 15 },
  subjectCopy: { flex: 1, gap: 2, minWidth: 0 },
  subjectLabel: { color: colors.mutedPurple, fontSize: 13, lineHeight: 18 },
  subjectTitle: { color: colors.deepPurple, fontSize: 15, fontWeight: '800', lineHeight: 21 },
  detailSection: { gap: 12, minWidth: 0, borderTopColor: '#F0E9F6', borderTopWidth: 1, paddingTop: 18 },
  detailSectionHeading: { alignItems: 'center', flexDirection: 'row', gap: 9 },
  detailSectionTitle: { color: colors.deepPurple, fontSize: 15, fontWeight: '800', lineHeight: 21, flexShrink: 1 },
  bulletRow: { alignItems: 'flex-start', flexDirection: 'row', gap: 9, paddingLeft: 2 },
  bullet: { backgroundColor: colors.purple, borderRadius: 999, height: 7, marginTop: 6, width: 7 },
  bodyText: { color: palette.ink, flexShrink: 1, fontSize: 14, lineHeight: 21, minWidth: 0 },
  stepRow: { alignItems: 'flex-start', flexDirection: 'row', gap: 11, paddingVertical: 3 },
  stepNumber: { alignItems: 'center', backgroundColor: colors.lavender, borderRadius: 12, height: 27, justifyContent: 'center', width: 27 },
  stepNumberText: { color: colors.purple, fontSize: 13, fontWeight: '800' },
  stepText: { color: palette.ink, flex: 1, fontSize: 14, lineHeight: 21 },
  activityItem: { backgroundColor: colors.warmSurface, borderRadius: 12, gap: 7, padding: 12 },
  activityTitle: { color: colors.deepPurple, fontSize: 14, fontWeight: '800', lineHeight: 19 },
  activityMeta: { color: colors.mutedPurple, fontSize: 13, lineHeight: 18 },
  safetyNote: { backgroundColor: '#FFF5D9', borderRadius: 12, color: '#604800', fontSize: 13, lineHeight: 18, padding: 9 },
  invitationCard: {
    backgroundColor: '#FFFEFC',
    borderColor: colors.border,
    borderRadius: 20,
    borderWidth: 1.1,
    gap: 13,
    padding: 15,
    minWidth: 0,
  },
  invitationItem: { gap: 9 },
  invitationDivider: { borderTopColor: '#EEE5F6', borderTopWidth: 1, paddingTop: 12 },
  invitationItemTitleRow: { alignItems: 'center', flexDirection: 'row', flexWrap: 'wrap', gap: 8, justifyContent: 'space-between' },
  invitationTitle: { color: colors.deepPurple, flex: 1, fontSize: 14, fontWeight: '800', lineHeight: 19, minWidth: 0 },
  invitationActions: { gap: 4 },
  primaryLessonButton: {
    alignItems: 'center',
    backgroundColor: colors.purple,
    borderBottomColor: palette.violetDeep,
    borderBottomWidth: 4,
    borderRadius: 999,
    flexDirection: 'row',
    gap: 8,
    justifyContent: 'center',
    minHeight: 52,
    paddingHorizontal: 18,
    shadowColor: colors.purple,
    shadowOffset: { width: 0, height: 5 },
    shadowOpacity: 0.22,
    shadowRadius: 10,
    elevation: 4,
  },
  primaryLessonButtonDisabled: { backgroundColor: '#EAE1F2', borderBottomWidth: 0, shadowOpacity: 0, elevation: 0 },
  primaryLessonButtonText: { color: '#FFFFFF', fontSize: 15, fontWeight: '800', lineHeight: 20, textAlign: 'center' },
  primaryLessonButtonTextDisabled: { color: colors.mutedPurple },
});
