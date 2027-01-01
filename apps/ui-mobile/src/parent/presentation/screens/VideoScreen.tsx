import React, { useEffect, useRef, useState } from 'react';
import { StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import { ResizeMode, Video, VideoFullscreenUpdate, type VideoFullscreenUpdateEvent } from 'expo-av';
import * as ScreenOrientation from 'expo-screen-orientation';
import { Ionicons } from '@expo/vector-icons';
import type { ParentPlaybackSourceV1, ParentVideoQuota, ParentVideoReasonCodeV1, ParentVideoUnsuitableReasonCodeV1 } from '../../domain/types';
import { VIDEO_REASON_CODES, VIDEO_REASON_LABELS, VIDEO_REQUEST_REASON_CODES, VIDEO_REQUEST_REASON_LABELS, type VideoPanel } from '../../application/parentPhaseB';
import { formatEta, videoProgressFraction, videoStageRows } from '../../application/videoWait';
import {
  DEFAULT_CAPTION_OPTIONS,
  loadCaptionOptions,
  saveCaptionOptions,
  type CaptionOptions,
} from '../../infrastructure/device/videoWaitStorage';
import { WhileYouWaitSection } from '../components/WhileYouWaitSection';
import { Card, Notice, PrimaryButton, ScreenFrame, SecondaryButton, SectionTitle, TextButton, palette } from '../components/ui';

type Props = {
  panel: VideoPanel;
  /** What the app is doing now: '', 'video-request', 'video-playback', 'video-unsuitable' or 'video-complete'. */
  busy: string;
  error: string;
  /** The server refused the last request for want of a unit; the balance is null until it has loaded. */
  quotaExceeded: boolean;
  quotaSummary: ParentVideoQuota | null;
  onOpenQuota: () => void;
  playback: ParentPlaybackSourceV1 | null;
  /** The run id and the chosen activity, for the waiting-time checklist. */
  runId: string | null;
  activity: { title?: string | null; instructions_text?: string | null } | null;
  reason: ParentVideoReasonCodeV1 | ParentVideoUnsuitableReasonCodeV1 | null;
  markingUnsuitable: boolean;
  onReason: (reason: ParentVideoReasonCodeV1 | ParentVideoUnsuitableReasonCodeV1) => void;
  onRequest: () => void;
  onPlay: () => void;
  onPlaybackError: () => void;
  onStartUnsuitable: () => void;
  onCancelUnsuitable: () => void;
  onConfirmUnsuitable: () => void;
  onComplete: () => void;
  onBackToStory: () => void;
  onOpenHistory: () => void;
  onRefresh: () => void;
  onBack: () => void;
};

/**
 * Video step (SRS l.395, l.1670-1676): request, follow the server, play the ready video, mark it unsuitable
 * or finish the run. The player gets the stream address and headers only; no token is ever shown or logged.
 */
export function VideoScreen(props: Props): React.JSX.Element {
  const { panel } = props;
  const videoRef = useRef<Video>(null);
  // The phone turns sideways with the full-screen player and is released when the player closes or the screen goes.
  function onFullscreenUpdate({ fullscreenUpdate }: VideoFullscreenUpdateEvent): void {
    if (fullscreenUpdate === VideoFullscreenUpdate.PLAYER_WILL_PRESENT) {
      void ScreenOrientation.lockAsync(ScreenOrientation.OrientationLock.LANDSCAPE).catch(() => undefined);
    } else if (fullscreenUpdate === VideoFullscreenUpdate.PLAYER_WILL_DISMISS) {
      void ScreenOrientation.unlockAsync().catch(() => undefined);
    }
  }
  useEffect(() => () => { void ScreenOrientation.unlockAsync().catch(() => undefined); }, []);
  const working = props.busy !== '';
  const needsReason = (panel.canRequest && panel.requiresReason) || props.markingUnsuitable;
  const reasonMissing = needsReason && props.reason === null;
  const remainingByGrantKind = props.quotaSummary?.grants.reduce((remaining, grant) => {
    if (grant.kind === 'INCLUDED') remaining.included += grant.available;
    if (grant.kind === 'TOP_UP') remaining.topUp += grant.available;
    return remaining;
  }, { included: 0, topUp: 0 }) ?? null;
  const [options, setOptions] = useState<CaptionOptions>(DEFAULT_CAPTION_OPTIONS);
  useEffect(() => {
    let alive = true;
    void loadCaptionOptions().then((loaded) => {
      if (alive) setOptions(loaded);
    });
    return () => {
      alive = false;
    };
  }, []);
  function updateOptions(next: CaptionOptions): void {
    setOptions(next);
    void saveCaptionOptions(next);
  }
  // One main button: opening the video comes first, finishing the session after it has been opened.
  const completeIsMain = !panel.canPlay || Boolean(props.playback);
  const complete = { busy: props.busy === 'video-complete', disabled: working };
  const hasActions = panel.canRequest || props.markingUnsuitable || panel.canComplete || panel.canMarkUnsuitable
    || panel.needsScriptReview || panel.closed;
  const actions = hasActions ? (
    <>
      {panel.canRequest ? (
        <PrimaryButton
          label={panel.requiresReason ? 'Tạo lại video' : 'Tạo video'}
          busy={props.busy === 'video-request'}
          disabled={working || reasonMissing}
          onPress={props.onRequest}
        />
      ) : null}

      {props.markingUnsuitable ? (
        <>
          <PrimaryButton label="Đánh dấu video chưa phù hợp" busy={props.busy === 'video-unsuitable'} disabled={working || reasonMissing} onPress={props.onConfirmUnsuitable} />
          <SecondaryButton label="Không đánh dấu" disabled={working} onPress={props.onCancelUnsuitable} />
        </>
      ) : (
        <>
          {panel.canComplete ? (completeIsMain
            ? <PrimaryButton label="Hoàn tất buổi học" busy={complete.busy} disabled={complete.disabled} onPress={props.onComplete} />
            : <SecondaryButton label="Hoàn tất buổi học" disabled={complete.disabled} onPress={props.onComplete} />
          ) : null}
          {panel.canMarkUnsuitable ? (
            <TextButton label="Video chưa phù hợp" disabled={working} onPress={props.onStartUnsuitable} />
          ) : null}
        </>
      )}

      {panel.needsScriptReview ? (
        <SecondaryButton label="Xem lại kịch bản" disabled={working} onPress={props.onBackToStory} />
      ) : null}
      {panel.closed ? <SecondaryButton label="Xem lịch sử buổi học" onPress={props.onOpenHistory} /> : null}
    </>
  ) : undefined;
  return (
    <ScreenFrame stage={3}
      title="Video của bé"
      onBack={props.onBack}
      backDisabled={props.busy === 'video-request' || props.busy === 'video-unsuitable' || props.busy === 'video-complete'}
      footer={actions}
    >
      {props.error ? <Notice text={props.error} tone="error" /> : null}

      {panel.canPlay ? (
        <Card style={styles.playerCard}>
          <SectionTitle>Xem video</SectionTitle>
          {props.playback ? (
            <>
            <View>
              <Video
                ref={videoRef}
                onFullscreenUpdate={onFullscreenUpdate}
                accessibilityLabel="Video câu chuyện của bé"
                source={{ uri: props.playback.uri, headers: props.playback.headers }}
                style={styles.player}
                resizeMode={ResizeMode.CONTAIN}
                useNativeControls
                shouldPlay
                isMuted={!options.narrationVoice}
                onError={props.onPlaybackError}
              />
            </View>
            <PrimaryButton icon="expand-outline" label="Xem ngang toàn màn hình" onPress={() => void videoRef.current?.presentFullscreenPlayer()} />
            <View style={styles.optionRow}>
              <OptionToggle label="Giọng kể" on={options.narrationVoice} onPress={() => updateOptions({ ...options, narrationVoice: !options.narrationVoice })} />
            </View>
            </>
          ) : (
            <PrimaryButton label="Mở video" busy={props.busy === 'video-playback'} disabled={working} onPress={props.onPlay} />
          )}
          {props.playback ? <SecondaryButton label="Mở lại video" disabled={working} onPress={props.onPlay} /> : null}
          <Text style={styles.metaText}>Lời kể và một phần hình ảnh trong video do AI tạo.</Text>
          <Text style={styles.metaText}>Tranh và video được tự động xoá sau 30 ngày kể từ khi buổi học kết thúc.</Text>
        </Card>
      ) : null}

      <Card style={styles.statusCard}>
        <Notice text={panel.headline} tone={panel.tone} />
        {panel.detail ? <Text style={styles.bodyText}>{panel.detail}</Text> : null}
        {panel.requestsRemaining !== null && !panel.closed && !panel.detail?.includes('lượt tạo video') ? (
          <Text style={styles.metaText}>Còn {panel.requestsRemaining} lượt tạo video cho buổi học này.</Text>
        ) : null}
        {panel.scenes.length > 0 ? (
          <View style={styles.sceneList}>
            {panel.scenes.map((scene) => (
              <Text key={scene.index} style={styles.sceneRow}>Cảnh {scene.index}: {scene.label}</Text>
            ))}
          </View>
        ) : null}
        {panel.inFlight && panel.progress ? (
          <View style={styles.stageList} accessibilityLabel="Các bước tạo video">
            <View
              accessibilityRole="progressbar"
              accessibilityValue={{ min: 0, max: 100, now: Math.round(videoProgressFraction(panel.progress) * 100) }}
              style={styles.progressTrack}
            >
              <View style={[styles.progressFill, { width: `${Math.round(videoProgressFraction(panel.progress) * 100)}%` }]} />
            </View>
            {videoStageRows(panel.progress).map((row) => (
              <View key={row.id} style={styles.stageLine}>
                <Ionicons
                  name={row.status === 'done' ? 'checkmark-circle' : row.status === 'active' ? 'ellipse' : 'ellipse-outline'}
                  size={16}
                  color={row.status === 'pending' ? palette.idle : palette.violet}
                  accessible={false}
                />
                <Text style={[styles.stageRow, row.status === 'active' ? styles.stageActive : null]}>{row.label}</Text>
              </View>
            ))}
            <Text style={styles.metaText}>Còn {formatEta(panel.progress.eta_seconds)} (ước tính).</Text>
          </View>
        ) : null}
        {panel.inFlight ? <SecondaryButton label="Kiểm tra lại" disabled={working} onPress={props.onRefresh} /> : null}
        {props.quotaExceeded && remainingByGrantKind ? (
          <Text style={styles.metaText}>Lượt tháng còn {remainingByGrantKind.included} · lượt mua thêm còn {remainingByGrantKind.topUp}.</Text>
        ) : null}
        {props.quotaExceeded ? <SecondaryButton label="Mua thêm lượt" disabled={working} onPress={props.onOpenQuota} /> : null}
      </Card>

      {panel.inFlight && props.runId ? <WhileYouWaitSection runId={props.runId} activity={props.activity} /> : null}

      {panel.postVideoActivities && panel.postVideoActivities.length > 0 ? (
        <Card style={styles.playerCard}>
          <SectionTitle>Hoạt động sau khi xem</SectionTitle>
          {panel.postVideoActivities.map((activity, index) => (
            <View key={activity.activity_ref ? `${activity.activity_ref.lesson_id}-${activity.activity_ref.version_id}-${activity.activity_ref.activity_index}` : `ai-draft-${index}`} style={styles.activityRow}>
              <Text style={styles.activityTitle}>{activity.is_main ? 'Hoạt động chính' : 'Hoạt động gợi ý'} · {activity.title}</Text>
              <Text style={styles.bodyText}>{activity.objective}</Text>
            </View>
          ))}
        </Card>
      ) : null}

      {needsReason ? (
        <Card style={styles.reasonCard}>
          <SectionTitle>{props.markingUnsuitable ? 'Video chưa phù hợp vì sao?' : 'Vì sao tạo lại video?'}</SectionTitle>
          {(props.markingUnsuitable ? VIDEO_REASON_CODES : VIDEO_REQUEST_REASON_CODES).map((code) => (
            <TouchableOpacity
              key={code}
              accessibilityRole="radio"
              accessibilityState={{ selected: props.reason === code }}
              onPress={() => props.onReason(code)}
              style={[styles.reasonRow, props.reason === code ? styles.reasonRowSelected : null]}
            >
              <Text style={styles.reasonLabel}>{props.markingUnsuitable ? VIDEO_REASON_LABELS[code as ParentVideoUnsuitableReasonCodeV1] : VIDEO_REQUEST_REASON_LABELS[code as ParentVideoReasonCodeV1]}</Text>
            </TouchableOpacity>
          ))}
        </Card>
      ) : null}

    </ScreenFrame>
  );
}

function OptionToggle(props: { label: string; on: boolean; onPress: () => void }): React.JSX.Element {
  return (
    <TouchableOpacity
      accessibilityRole="switch"
      accessibilityState={{ checked: props.on }}
      onPress={props.onPress}
      style={[styles.option, props.on ? styles.optionOn : null]}
    >
      <Text style={[styles.optionLabel, props.on ? styles.optionLabelOn : null]}>{props.label}</Text>
    </TouchableOpacity>
  );
}

const styles = StyleSheet.create({
  stageList: { gap: 5 },
  progressTrack: { height: 10, borderRadius: 999, backgroundColor: palette.lavender, overflow: 'hidden', marginBottom: 4 },
  progressFill: { height: '100%', borderRadius: 999, backgroundColor: palette.violet },
  stageLine: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  stageRow: { flex: 1, color: palette.muted, fontSize: 13, lineHeight: 20 },
  stageActive: { color: palette.ink, fontWeight: '800' },
  optionRow: { flexDirection: 'row', gap: 8, flexWrap: 'wrap' },
  option: { minHeight: 48, justifyContent: 'center', paddingHorizontal: 14, borderRadius: 20, borderWidth: 1.2, borderColor: palette.line, backgroundColor: palette.white },
  optionOn: { backgroundColor: palette.lavender, borderColor: palette.violet },
  optionLabel: { color: palette.muted, fontSize: 13, fontWeight: '700' },
  optionLabelOn: { color: palette.ink },
  statusCard: { gap: 11, minWidth: 0 },
  playerCard: { gap: 11, minWidth: 0 },
  reasonCard: { gap: 9, minWidth: 0 },
  bodyText: { color: palette.muted, fontSize: 13, lineHeight: 19, flexShrink: 1, minWidth: 0 },
  metaText: { color: palette.muted, fontSize: 13, lineHeight: 18, flexShrink: 1, minWidth: 0 },
  sceneList: { gap: 4 },
  sceneRow: { color: palette.ink, fontSize: 13, lineHeight: 18 },
  activityRow: { gap: 4, paddingTop: 10, borderTopWidth: 1, borderTopColor: '#EEE5F8' },
  activityTitle: { color: palette.ink, fontSize: 13, lineHeight: 18, fontWeight: '800' },
  player: { width: '100%', aspectRatio: 16 / 9, backgroundColor: '#000000', borderRadius: 12 },
  reasonRow: { minHeight: 48, justifyContent: 'center', borderRadius: 12, borderWidth: 1.2, borderColor: palette.line, paddingHorizontal: 12, backgroundColor: palette.white },
  reasonRowSelected: { borderColor: palette.violet, backgroundColor: palette.lavender },
  reasonLabel: { color: palette.ink, fontSize: 13, lineHeight: 18, fontWeight: '700' },
});
