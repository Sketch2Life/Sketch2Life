import React, { useEffect, useRef, useState } from 'react';
import { Animated, Image, StyleSheet, Text, View, TouchableOpacity } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import Svg, { Circle, Path, Rect } from 'react-native-svg';
import type { ParentCapabilityState } from '../../application/ports/ParentCapabilityPorts';
import type { ParentStoryRunSummary } from '../../domain/types';
import { runCardCopy, type RunContent } from '../../application/parentRunContent';
import { pictureForText } from '../components/topicVisuals';
import { ButtonRow, Card, ConfirmButton, Notice, PrimaryButton, ScreenFrame, SecondaryButton, palette } from '../components/ui';

type Props = {
  capability: ParentCapabilityState;
  runs: ParentStoryRunSummary[];
  loading: boolean;
  error: string;
  hasMore: boolean;
  /** What each session was about, by run id: missing while it is read, null when it could not be read. */
  contents: Record<string, RunContent | null>;
  onRetryContents: () => void;
  onLoad: () => void;
  onLoadMore: () => void;
  onCancel: (runId: string) => void;
  onDelete: (runId: string) => void;
  onWatch: (runId: string) => void;
  /** FEAT-115 rev 3: the list is a tab root with no back button; an empty list leads to the capture button. */
  onCapture: () => void;
};

export function StoryHistoryScreen(props: Props): React.JSX.Element {
  const [openId, setOpenId] = useState<string | null>(null);
  if (props.capability.state === 'unavailable') {
    return (
      <ScreenFrame
        title="Video của bé"
        safeAreaEdges={['top', 'right', 'left']}
        contentCentered
      >
        <UnavailableHistoryState />
      </ScreenFrame>
    );
  }

  // A session that has left the list (deleted) closes its own details.
  const openRun = props.runs.find((run) => run.run_id === openId);
  if (openRun) {
    return (
      <ScreenFrame key="details" title="Chi tiết buổi học" onBack={() => setOpenId(null)} safeAreaEdges={['top', 'right', 'left']}>
        {props.error ? <Notice text={props.error} tone="error" /> : null}
        <RunDetail
          run={openRun}
          content={props.contents[openRun.run_id]}
          onRetry={props.onRetryContents}
          onCancel={props.onCancel}
          onDelete={props.onDelete}
          onWatch={props.onWatch}
        />
      </ScreenFrame>
    );
  }

  return (
    <ScreenFrame key="list" title="Video của bé" safeAreaEdges={['top', 'right', 'left']}>
      {props.error ? <Notice text={props.error} tone="error" /> : null}
      {props.error ? <PrimaryButton label="Thử tải lại" busy={props.loading} onPress={props.onLoad} /> : null}
      {props.loading && !props.runs.length ? <Notice text="Đang tải…" /> : null}
      {!props.runs.length && !props.loading && !props.error ? (
        <Card style={styles.emptyCard}>
          <HistoryIllustration compact />
          <Text style={styles.emptyTitle}>Chưa có video nào</Text>
          <Text style={styles.emptyBody}>Chụp tranh của bé ở Trang chủ để tạo video đầu tiên.</Text>
          <PrimaryButton icon="camera-outline" label="Chụp tranh" onPress={props.onCapture} />
        </Card>
      ) : null}
      {props.runs.map((run) => {
        const copy = runCardCopy(run, props.contents[run.run_id]);
        const watchable = run.run_state === 'COMPLETED' && !run.deleting;
        return (
          <Card key={run.run_id} style={styles.runCard}>
            <RunHeading run={run} title={copy.title} about={copy.about} date={copy.date} content={props.contents[run.run_id]} />
            <ButtonRow>
              <SecondaryButton label="Chi tiết" spoken={`Chi tiết ${copy.title}`} onPress={() => setOpenId(run.run_id)} />
              {watchable ? <PrimaryButton label="Xem lại video" onPress={() => props.onWatch(run.run_id)} /> : null}
            </ButtonRow>
          </Card>
        );
      })}
      {props.hasMore ? <SecondaryButton label={props.loading ? 'Đang tải…' : 'Xem thêm'} disabled={props.loading} onPress={props.onLoadMore} /> : null}
    </ScreenFrame>
  );
}

function RunHeading({ run, title, about, date, content }: {
  run: ParentStoryRunSummary;
  title: string;
  about: string | null;
  date: string | null;
  content?: RunContent | null;
}): React.JSX.Element {
  return (
    <>
      <View style={styles.runHeading}>
        {/* FEAT-115: a picture of what the session was about; the state icon sits on its corner. */}
        <View style={styles.runPictureWrap}>
          <Image source={pictureForText(content?.story?.title, content?.subject, content?.activity?.title)} resizeMode="cover" style={styles.runPicture} accessible={false} />
          <View style={styles.runIcon}><Ionicons name={runIcon(run.run_state)} size={14} color={historyColors.purple} accessible={false} /></View>
        </View>
        <View style={styles.runTitleCopy}>
          <Text style={styles.runTitle}>{title}</Text>
          {about ? <Text style={styles.runDescription}>{about}</Text> : null}
          {date ? <Text style={styles.runMeta}>{date}</Text> : null}
        </View>
      </View>
      <View style={styles.runMetaRow}>
        <View style={styles.runStatePill}>
          <View style={[styles.runStateDot, run.run_state === 'COMPLETED' && styles.runStateDotComplete, run.run_state === 'FAILED' && styles.runStateDotFailed]} />
          <Text style={styles.runStateText}>{run.deleting ? 'Đang xóa' : runStateLabel(run.run_state)}</Text>
        </View>
      </View>
    </>
  );
}

function DetailLine({ label, text }: { label: string; text: string }): React.JSX.Element | null {
  if (!text.trim()) return null;
  return (
    <View style={styles.detailLine}>
      <Text style={styles.detailLabel}>{label}</Text>
      <Text style={styles.detailText}>{text}</Text>
    </View>
  );
}

function ActivityInstructions({ text }: { text: string }): React.JSX.Element | null {
  if (!text.trim()) return null;
  const steps = text.trim().split(/(?=\b\d+\s*[.)]\s+)/u).map((part) => part.trim()).filter(Boolean);
  if (steps.length < 2) return <DetailLine label="Cách làm" text={text} />;
  return (
    <View style={styles.detailLine}>
      <Text style={styles.detailLabel}>Cách làm</Text>
      {steps.map((step, index) => {
        const number = /^(\d+)\s*[.)]\s*/u.exec(step);
        return (
          <View key={`${index}-${step}`} style={styles.instructionRow}>
            <View style={styles.instructionNumber}><Text style={styles.instructionNumberText}>{number?.[1] ?? index + 1}</Text></View>
            <Text style={styles.instructionText}>{number ? step.slice(number[0].length) : step}</Text>
          </View>
        );
      })}
    </View>
  );
}

/** FEAT-115 rev 4: a long part of a session shows its name only until the parent opens it. */
function FoldSection({ icon, title, subtitle, children }: React.PropsWithChildren<{
  icon: React.ComponentProps<typeof Ionicons>['name'];
  title: string;
  subtitle: string;
}>): React.JSX.Element {
  const [open, setOpen] = useState(false);
  return (
    <Card style={styles.detailContentCard}>
      <TouchableOpacity
        accessibilityRole="button"
        accessibilityLabel={`${title}: ${subtitle}`}
        accessibilityState={{ expanded: open }}
        onPress={() => setOpen((value) => !value)}
        style={styles.foldHeader}
      >
        <View style={styles.activityIcon}><Ionicons name={icon} size={21} color={historyColors.purple} accessible={false} /></View>
        <View style={styles.foldCopy}>
          <Text style={styles.activityTitle}>{title}</Text>
          <Text numberOfLines={open ? undefined : 1} style={styles.foldSubtitle}>{subtitle}</Text>
        </View>
        <Ionicons name={open ? 'chevron-up' : 'chevron-down'} size={22} color={historyColors.purple} accessible={false} />
      </TouchableOpacity>
      {open ? children : null}
    </Card>
  );
}

function RunDetail({ run, content, onRetry, onCancel, onDelete, onWatch }: {
  run: ParentStoryRunSummary;
  content: RunContent | null | undefined;
  onRetry: () => void;
  onCancel: (runId: string) => void;
  onDelete: (runId: string) => void;
  onWatch: (runId: string) => void;
}): React.JSX.Element {
  // FEAT-081 C3b: the server decides what is allowed (summary flags, SRS line 1518, D-214).
  const canCancel = run.can_cancel && !run.deleting;
  const canDelete = run.can_delete && !run.deleting;
  const copy = runCardCopy(run, content);
  const activity = content?.activity;
  const story = content?.story;

  return (
    <>
      <Card style={styles.detailHero}>
        <View style={styles.detailHeroTop}>
          <View style={styles.detailHeroIcon}><Ionicons name={runIcon(run.run_state)} size={24} color={historyColors.purple} accessible={false} /></View>
          <View style={styles.detailHeroCopy}>
            <Text style={styles.detailEyebrow}>Buổi học của bé</Text>
            <Text style={styles.detailHeroTitle}>{copy.title}</Text>
          </View>
        </View>
        {copy.about ? <Text style={styles.detailHeroAbout}>{copy.about}</Text> : null}
        <View style={styles.detailHeroFooter}>
          <View style={styles.runStatePill}>
            <View style={[styles.runStateDot, run.run_state === 'COMPLETED' && styles.runStateDotComplete, run.run_state === 'FAILED' && styles.runStateDotFailed]} />
            <Text style={styles.runStateText}>{run.deleting ? 'Đang xóa' : runStateLabel(run.run_state)}</Text>
          </View>
          {copy.date ? <Text style={styles.runMeta}>{copy.date}</Text> : null}
        </View>
        {run.run_state === 'COMPLETED' && !run.deleting ? <PrimaryButton label="Xem lại video" onPress={() => onWatch(run.run_id)} /> : null}
      </Card>

      {content === undefined && !run.deleting ? <Notice text="Đang tải nội dung…" /> : null}
      {content === null ? <Notice text="Chưa tải được nội dung buổi này." tone="warning" actionLabel="Thử lại" onAction={onRetry} /> : null}

      {activity ? (
        <FoldSection icon="color-palette-outline" title="Hoạt động cùng bé" subtitle={activity.title}>
          <DetailLine label="Mục tiêu" text={activity.objective} />
          <DetailLine label="Cần có" text={activity.materials_text} />
          <DetailLine label="Chuẩn bị" text={activity.preparation_text} />
          <ActivityInstructions text={activity.instructions_text} />
          <DetailLine label="Quan sát bé" text={activity.observation_notes} />
        </FoldSection>
      ) : null}
      {activity?.safety_notes.trim() ? <View style={styles.safetyBox}><Ionicons name="shield-checkmark-outline" size={19} color={palette.warning} accessible={false} /><Text style={styles.safetyNote}>Lưu ý an toàn: {activity.safety_notes}</Text></View> : null}

      {story ? (
        <FoldSection icon="book-outline" title="Câu chuyện" subtitle={story.title}>
          <DetailLine label="Mở đầu" text={story.story.opening} />
          <DetailLine label="Diễn biến" text={story.story.middle} />
          <DetailLine label="Kết thúc" text={story.story.ending} />
        </FoldSection>
      ) : null}

      {canCancel || canDelete ? <ButtonRow>
        {canCancel ? <ConfirmButton
          label="Hủy buổi đang mở"
          title="Hủy buổi học?"
          message="Buổi học sẽ dừng và nội dung của buổi sẽ bị xóa, không khôi phục được."
          confirmLabel="Hủy buổi"
          destructive
          onConfirm={() => onCancel(run.run_id)}
        /> : null}
        {canDelete ? <ConfirmButton
          label="Yêu cầu xóa buổi"
          title="Yêu cầu xóa dữ liệu buổi này?"
          message="Nội dung của buổi sẽ bị xóa và không khôi phục được. Trạng thái sẽ cập nhật tại đây."
          confirmLabel="Yêu cầu xóa"
          destructive
          onConfirm={() => onDelete(run.run_id)}
        /> : null}
      </ButtonRow> : null}
    </>
  );
}

function UnavailableHistoryState(): React.JSX.Element {
  const entrance = useRef(new Animated.Value(0)).current;

  useEffect(() => {
    const animation = Animated.spring(entrance, {
      toValue: 1,
      stiffness: 125,
      damping: 19,
      mass: 0.9,
      useNativeDriver: true,
    });
    animation.start();
    return () => animation.stop();
  }, [entrance]);

  return (
    <Animated.View
      style={[
        styles.unavailableShell,
        {
          opacity: entrance,
          transform: [
            { translateY: entrance.interpolate({ inputRange: [0, 1], outputRange: [12, 0] }) },
            { scale: entrance.interpolate({ inputRange: [0, 1], outputRange: [0.985, 1] }) },
          ],
        },
      ]}
    >
      <View style={styles.unavailableCard}>
        <HistoryIllustration />
        <Text style={styles.unavailableTitle}>Lịch sử chưa khả dụng</Text>
        <Text style={styles.unavailableDescription}>
          Dịch vụ chưa có hợp đồng được xác nhận.
        </Text>
      </View>
    </Animated.View>
  );
}

function HistoryIllustration({ compact = false }: { compact?: boolean }): React.JSX.Element {
  return (
    <Svg width={compact ? 124 : 174} height={compact ? 98 : 138} viewBox="0 0 174 138" accessible={false}>
      <Circle cx="85" cy="69" r="61" fill={historyColors.lavender} />
      <Circle cx="40" cy="34" r="5" fill={historyColors.gold} />
      <Path d="M40 24v-5m0 30v-5m-11-10h-5m37 0h-5" stroke={historyColors.gold} strokeWidth="2.5" strokeLinecap="round" />
      <Rect x="43" y="24" width="69" height="83" rx="16" fill="#FFFFFF" stroke={historyColors.border} strokeWidth="2" />
      <Rect x="54" y="39" width="25" height="7" rx="3.5" fill="#E8D9FF" />
      <Rect x="54" y="54" width="46" height="5" rx="2.5" fill="#E7DFF0" />
      <Circle cx="58" cy="72" r="4" fill={historyColors.purple} />
      <Path d="M69 72h30M58 86h4m7 0h31" stroke="#C7B3E2" strokeWidth="4" strokeLinecap="round" />
      <Circle cx="121" cy="91" r="27" fill="#FFF0C2" stroke="#FFFFFF" strokeWidth="5" />
      <Circle cx="121" cy="91" r="18" fill="#FFFFFF" stroke={historyColors.purple} strokeWidth="2.5" />
      <Path d="M121 80v12l8 5" fill="none" stroke={historyColors.purple} strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
      <Circle cx="121" cy="91" r="2.5" fill={historyColors.purple} />
      <Path d="M143 42l2.5 5.5 5.5 2.5-5.5 2.5-2.5 5.5-2.5-5.5-5.5-2.5 5.5-2.5 2.5-5.5z" fill={historyColors.gold} />
      <Circle cx="31" cy="103" r="3" fill="#F4B6A7" />
    </Svg>
  );
}

const historyColors = {
  purple: '#7435D5',
  deepPurple: '#281451',
  lavender: '#F1E7FF',
  border: '#E4D6F5',
  gold: '#F6B830',
};

const styles = StyleSheet.create({
  unavailableShell: {
    backgroundColor: '#E9DFF5',
    borderRadius: 20,
    padding: 1.5,
    shadowColor: historyColors.deepPurple,
    shadowOffset: { width: 0, height: 12 },
    shadowOpacity: 0.08,
    shadowRadius: 22,
    elevation: 4,
    minWidth: 0,
  },
  unavailableCard: {
    alignItems: 'center',
    backgroundColor: '#FFFEFC',
    borderColor: '#F0E9F6',
    borderRadius: 20,
    borderWidth: 1,
    gap: 13,
    paddingHorizontal: 21,
    paddingVertical: 23,
    minWidth: 0,
  },
  unavailableTitle: { color: historyColors.deepPurple, fontSize: 21, fontWeight: '800', lineHeight: 28, textAlign: 'center' },
  unavailableDescription: { color: '#6C6175', fontSize: 14, lineHeight: 21, maxWidth: 340, textAlign: 'center' },
  emptyCard: { alignItems: 'center', backgroundColor: '#FFFEFC', gap: 11, minWidth: 0, paddingVertical: 22 },
  emptyTitle: { color: historyColors.deepPurple, fontSize: 18, fontWeight: '800', lineHeight: 24, textAlign: 'center' },
  emptyBody: { color: palette.muted, fontSize: 15, lineHeight: 21, textAlign: 'center', maxWidth: 300 },
  runCard: { backgroundColor: palette.white, gap: 12, minWidth: 0, borderRadius: 20 },
  runHeading: { flexDirection: 'row', alignItems: 'center', gap: 10, minWidth: 0 },
  runPictureWrap: { width: 64, height: 64 },
  runPicture: { width: 64, height: 64, borderRadius: 12, backgroundColor: '#F1E7FF' },
  runIcon: { position: 'absolute', right: -4, bottom: -4, width: 24, height: 24, borderRadius: 999, alignItems: 'center', justifyContent: 'center', backgroundColor: '#F1E7FF', borderWidth: 2, borderColor: '#FFFFFF' },
  runTitleCopy: { flex: 1, minWidth: 0, gap: 3 },
  runTitle: { color: historyColors.deepPurple, fontSize: 17, lineHeight: 23, fontWeight: '800', flexShrink: 1, minWidth: 0 },
  runMetaRow: { alignItems: 'center', flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  runStatePill: { alignItems: 'center', backgroundColor: historyColors.lavender, borderRadius: 999, flexDirection: 'row', gap: 6, minHeight: 28, paddingHorizontal: 10 },
  runStateDot: { backgroundColor: historyColors.purple, borderRadius: 999, height: 7, width: 7 },
  runStateDotComplete: { backgroundColor: '#397A55' },
  runStateDotFailed: { backgroundColor: '#B54E50' },
  runStateText: { color: historyColors.deepPurple, fontSize: 13, fontWeight: '700', lineHeight: 18 },
  runMeta: { color: palette.muted, fontSize: 13, lineHeight: 18, flexShrink: 1, minWidth: 0 },
  runDescription: { color: historyColors.deepPurple, fontSize: 13, lineHeight: 19, flexShrink: 1, minWidth: 0 },
  detailHero: { backgroundColor: '#FFFFFF', borderRadius: 20, gap: 15, minWidth: 0, padding: 20, shadowColor: historyColors.deepPurple, shadowOffset: { width: 0, height: 5 }, shadowOpacity: 0.06, shadowRadius: 14, elevation: 2 },
  detailHeroTop: { alignItems: 'flex-start', flexDirection: 'row', gap: 12 },
  detailHeroIcon: { alignItems: 'center', backgroundColor: historyColors.lavender, borderRadius: 12, height: 50, justifyContent: 'center', width: 50 },
  detailHeroCopy: { flex: 1, gap: 5, minWidth: 0 },
  detailEyebrow: { color: historyColors.purple, fontSize: 13, fontWeight: '800', lineHeight: 18 },
  detailHeroTitle: { color: historyColors.deepPurple, fontSize: 20, fontWeight: '800', lineHeight: 26, flexShrink: 1 },
  detailHeroAbout: { color: palette.ink, fontSize: 14, lineHeight: 20 },
  detailHeroFooter: { alignItems: 'center', flexDirection: 'row', flexWrap: 'wrap', gap: 10, justifyContent: 'space-between' },
  detailContentCard: { backgroundColor: '#FFFFFF', borderRadius: 20, gap: 0, minWidth: 0, paddingHorizontal: 20, paddingVertical: 5, shadowColor: historyColors.deepPurple, shadowOffset: { width: 0, height: 5 }, shadowOpacity: 0.05, shadowRadius: 13, elevation: 2 },
  activityHeading: { alignItems: 'center', flexDirection: 'row', gap: 11, paddingVertical: 16 },
  activityIcon: { alignItems: 'center', backgroundColor: historyColors.lavender, borderRadius: 12, height: 42, justifyContent: 'center', width: 42 },
  activityTitle: { color: historyColors.deepPurple, flex: 1, fontSize: 17, fontWeight: '800', lineHeight: 23 },
  foldHeader: { minHeight: 48, flexDirection: 'row', alignItems: 'center', gap: 12 },
  foldCopy: { flex: 1, minWidth: 0, gap: 2 },
  foldSubtitle: { color: palette.muted, fontSize: 13, lineHeight: 18 },
  detailLine: { borderTopColor: '#F0E9F6', borderTopWidth: 1, gap: 6, minWidth: 0, paddingVertical: 15 },
  detailLabel: { color: historyColors.purple, fontSize: 13, lineHeight: 18, fontWeight: '800' },
  detailText: { color: palette.ink, fontSize: 15, lineHeight: 23, flexShrink: 1, minWidth: 0 },
  instructionRow: { alignItems: 'flex-start', flexDirection: 'row', gap: 11, paddingVertical: 5 },
  instructionNumber: { alignItems: 'center', backgroundColor: historyColors.lavender, borderRadius: 12, height: 27, justifyContent: 'center', width: 27 },
  instructionNumberText: { color: historyColors.purple, fontSize: 13, fontWeight: '800' },
  instructionText: { color: palette.ink, flex: 1, fontSize: 15, lineHeight: 23 },
  safetyBox: { alignItems: 'flex-start', backgroundColor: palette.warningSoft, borderRadius: 12, flexDirection: 'row', gap: 9, marginBottom: 15, padding: 12 },
  safetyNote: { color: palette.warning, flex: 1, fontSize: 13, lineHeight: 19 },
});

function runIcon(value: string): React.ComponentProps<typeof Ionicons>['name'] {
  if (value === 'COMPLETED') return 'checkmark-circle-outline';
  if (value === 'FAILED') return 'alert-circle-outline';
  return 'hourglass-outline';
}

function runStateLabel(value: string): string {
  const labels: Record<string, string> = {
    INPUT_PROCESSING: 'Đang xử lý ảnh',
    INPUT_REVIEW: 'Chờ xem lại ảnh và ý tưởng',
    SUBJECT_REVIEW: 'Chờ xác nhận chủ thể',
    PREPARATION_REVIEW: 'Đang chuẩn bị nội dung',
    SCRIPT_GENERATING: 'Đang tạo kịch bản',
    SCRIPT_GENERATION_UNKNOWN: 'Đang xác minh kết quả',
    SCRIPT_REVIEW: 'Chờ người lớn xem kịch bản',
    VIDEO_ADMISSION_PENDING: 'Đang chờ xử lý',
    VIDEO_QUEUED: 'Video đang chờ xử lý',
    VIDEO_GENERATING: 'Đang tạo video',
    VIDEO_SAFETY_VALIDATING: 'Đang kiểm tra video',
    VIDEO_READY: 'Video đã sẵn sàng',
    SAFETY_BLOCKED: 'Video chưa qua kiểm tra',
    DELETE_PENDING: 'Đang chờ dọn dữ liệu',
    FAILED: 'Không hoàn tất',
    COMPLETED: 'Đã hoàn tất',
    ABANDONED: 'Đã đóng',
    DELETED: 'Đã xóa',
  };
  return labels[value] ?? 'Trạng thái chưa xác định';
}
