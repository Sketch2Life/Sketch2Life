import React, { useEffect, useRef, useState } from 'react';
import { Pressable, StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import { Audio } from 'expo-av';
import { Ionicons } from '@expo/vector-icons';
import type { LessonDetail } from '../../domain/types';
import type { SharedGuideItemV1 } from '../../domain/svgGuide';
import type { SelectedAudio } from '../navigation/workflowTypes';
import { ButtonRow, Card, Field, Notice, PrimaryButton, SecondaryButton, ScreenFrame, SwitchIndicator, palette } from '../components/ui';

type Props = {
  pathLesson?: boolean;
  topic: string;
  idea: string;
  audio: SelectedAudio | null;
  guideEnabled: boolean;
  guideBase64: string;
  guideBusy: boolean;
  guideError: string;
  lesson: LessonDetail | null;
  canContinue: boolean;
  error: string;
  onIdea: (value: string) => void;
  onAudio: (audio: SelectedAudio | null) => void;
  onGuideToggle: (value: boolean) => void;
  onGenerateGuide: () => void;
  sharedGuides?: SharedGuideItemV1[];
  onOpenSharedGuide?: (item: SharedGuideItemV1) => void;
  onOpenLessons: () => void;
  onContinue: () => void;
  onBack: () => void;
};

export function IdeaScreen(props: Props): React.JSX.Element {
  const [recording, setRecording] = useState<Audio.Recording | null>(null);
  const [recordingBusy, setRecordingBusy] = useState(false);
  const [recordingSeconds, setRecordingSeconds] = useState(0);
  const [recordingError, setRecordingError] = useState('');
  const mounted = useRef(true);
  const recordingRef = useRef<Audio.Recording | null>(null);
  const finishing = useRef(false);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      const active = recordingRef.current;
      recordingRef.current = null;
      if (active && !finishing.current) {
        void active.stopAndUnloadAsync().catch(() => undefined).finally(() => Audio.setAudioModeAsync({ allowsRecordingIOS: false, playsInSilentModeIOS: true }).catch(() => undefined));
      }
    };
  }, []);

  useEffect(() => {
    if (!recording) return undefined;
    const timer = setInterval(() => {
      void recording.getStatusAsync().then((status) => {
        if (!mounted.current || recordingRef.current !== recording) return;
        const seconds = Math.min(Math.floor(status.durationMillis / 1000), 120);
        setRecordingSeconds(seconds);
        if (status.durationMillis >= 120_000) void finishRecording(recording);
      }).catch(() => { if (mounted.current && recordingRef.current === recording) setRecordingError('Không đọc được trạng thái ghi âm.'); });
    }, 1000);
    return () => clearInterval(timer);
  }, [recording]);

  async function startRecording(): Promise<void> {
    setRecordingError('');
    setRecordingBusy(true);
    try {
      const permission = await Audio.requestPermissionsAsync();
      if (!mounted.current) return;
      if (!permission.granted) {
        setRecordingError('Micro chưa được cấp quyền. Bạn vẫn có thể nhập ý tưởng bằng chữ.');
        return;
      }
      await Audio.setAudioModeAsync({ allowsRecordingIOS: true, playsInSilentModeIOS: true });
      const result = await Audio.Recording.createAsync(Audio.RecordingOptionsPresets.HIGH_QUALITY);
      if (!mounted.current) {
        await result.recording.stopAndUnloadAsync();
        await Audio.setAudioModeAsync({ allowsRecordingIOS: false, playsInSilentModeIOS: true });
        return;
      }
      recordingRef.current = result.recording;
      setRecording(result.recording);
      setRecordingSeconds(0);
    } catch (cause) {
      void cause;
      if (mounted.current) setRecordingError('Chưa thể bắt đầu ghi âm. Bạn vẫn có thể nhập ý tưởng bằng chữ.');
    } finally {
      if (mounted.current) setRecordingBusy(false);
    }
  }

  async function finishRecording(target = recording): Promise<void> {
    if (!target || finishing.current) return;
    finishing.current = true;
    setRecordingBusy(true);
    try {
      await target.stopAndUnloadAsync();
      recordingRef.current = null;
      const uri = target.getURI();
      if (!uri) throw new Error('Không lưu được bản ghi âm.');
      if (!mounted.current) return;
      const isWave = uri.toLowerCase().endsWith('.wav');
      props.onAudio({ uri, fileName: isWave ? 'parent-idea.wav' : 'parent-idea.m4a', mediaType: isWave ? 'audio/wav' : 'audio/mp4' });
      setRecording(null);
      setRecordingSeconds(0);
    } catch (cause) {
      void cause;
      recordingRef.current = null;
      if (mounted.current) {
        setRecordingError('Chưa thể lưu bản ghi âm. Hãy thử lại hoặc nhập ý tưởng bằng văn bản.');
        setRecording(null);
      }
    } finally {
      finishing.current = false;
      if (mounted.current) setRecordingBusy(false);
      await Audio.setAudioModeAsync({ allowsRecordingIOS: false, playsInSilentModeIOS: true }).catch(() => undefined);
    }
  }

  const openPathGuide = props.pathLesson && props.guideEnabled && !props.guideError;
  return (
    <ScreenFrame stage={0}
      title="Ý tưởng buổi vẽ"
      onBack={props.onBack}
      footer={<PrimaryButton
        label={openPathGuide ? 'Mở gợi ý nét vẽ' : props.lesson && !props.pathLesson ? 'Xem slide giáo án' : props.guideError ? 'Tiếp tục không cần gợi ý' : 'Tiếp tục đến bức tranh'}
        disabled={!props.canContinue || props.guideBusy}
        onPress={openPathGuide ? props.onGenerateGuide : props.onContinue}
      />}
    >
      {props.topic ? <View style={styles.topicPill}>
        <Text style={styles.topicPillLabel}>Chủ đề</Text>
        <Text style={styles.topicPillValue} numberOfLines={1}>{props.topic}</Text>
      </View> : null}
      {props.error ? <Notice text={props.error} tone="error" /> : null}

      <Card style={styles.ideaCard}>
        <View style={styles.cardHeading}><View style={styles.cardIcon}><Ionicons name="bulb-outline" size={20} color={palette.violet} accessible={false} /></View><View style={styles.headingCopy}><Text style={styles.cardTitle}>Ý tưởng của bé</Text><Text style={styles.mutedText}>Viết hoặc ghi âm điều bé muốn khám phá.</Text></View></View>
        <Field
          label="Điều bé muốn vẽ hoặc khám phá"
          value={props.idea}
          onChangeText={props.onIdea} maxLength={500} showCount
          placeholder="Ví dụ: một chú thỏ tìm đường về nhà"
          multiline
        />
        {recording ? <>
          <Notice text={`Đang ghi âm · ${Math.floor(recordingSeconds / 60)}:${String(recordingSeconds % 60).padStart(2, '0')} / 2:00`} tone="warning" />
          <SecondaryButton icon="stop-circle-outline" label="Dừng ghi âm" disabled={recordingBusy} onPress={() => void finishRecording()} />
        </> : props.audio ? <>
          <Notice text="Đã lưu bản ghi cho buổi này." tone="success" />
          <ButtonRow>
            <SecondaryButton label="Ghi âm lại" disabled={recordingBusy} onPress={() => void startRecording()} />
            <SecondaryButton label="Bỏ bản ghi" disabled={recordingBusy} onPress={() => props.onAudio(null)} />
          </ButtonRow>
        </> : <>
          <SecondaryButton icon="mic-outline" label={recordingBusy ? 'Đang chuẩn bị micro…' : 'Bắt đầu ghi âm'} disabled={recordingBusy} onPress={() => void startRecording()} />
          <Text style={[styles.mutedText, styles.centered]}>Tối đa 2 phút</Text>
        </>}
        {recordingError ? <Notice text={recordingError} tone="error" /> : null}
      </Card>

      <Card style={styles.options}>
        {!props.pathLesson ? <TouchableOpacity
          accessibilityRole="button"
          accessibilityLabel={props.lesson ? `Đổi bài học tham khảo. Đang chọn ${props.lesson.title}` : 'Chọn bài học tham khảo từ thư viện'}
          activeOpacity={0.84}
          onPress={props.onOpenLessons}
          style={styles.optionRow}
        >
          <Ionicons name="book-outline" size={22} color={palette.violet} accessible={false} />
          <View style={styles.headingCopy}>
            <Text style={styles.optionTitle}>Bài học tham khảo</Text>
            <Text style={styles.mutedText} numberOfLines={2}>
              {props.lesson ? props.lesson.title : 'Tùy chọn'}
            </Text>
          </View>
          <Ionicons name="chevron-forward" size={18} color={palette.muted} accessible={false} />
        </TouchableOpacity> : null}
        {props.lesson && !props.pathLesson ? <View style={[styles.optionRow, styles.divided]}>
          <Ionicons name="color-wand-outline" size={22} color={palette.violet} accessible={false} />
          <View style={styles.headingCopy}>
            <Text style={styles.optionTitle}>Nét vẽ mẫu</Text>
            <Text style={styles.mutedText}>Có trong slide giáo án ở bước tiếp theo</Text>
          </View>
        </View> : <Pressable
          accessibilityRole="switch"
          accessibilityLabel="Gợi ý nét vẽ"
          accessibilityHint="Bật hoặc tắt gợi ý nét vẽ cho buổi này"
          accessibilityState={{ checked: props.guideEnabled }}
          onPress={() => props.onGuideToggle(!props.guideEnabled)}
          style={({ pressed }) => [styles.optionRow, styles.divided, pressed && styles.optionPressed]}
        >
          <Ionicons name="color-wand-outline" size={22} color={palette.violet} accessible={false} />
          <View style={styles.headingCopy}>
            <Text style={styles.optionTitle}>Gợi ý nét vẽ</Text>
            <Text style={styles.mutedText}>Tùy chọn</Text>
          </View>
          <SwitchIndicator checked={props.guideEnabled} />
        </Pressable>}
        {props.guideEnabled && !openPathGuide && (!props.lesson || props.pathLesson) ? <SecondaryButton label={props.guideBusy ? 'Đang mở gợi ý…' : 'Mở gợi ý nét vẽ'} disabled={props.guideBusy || !props.topic.trim()} onPress={props.onGenerateGuide} /> : null}
        {props.guideEnabled && !props.lesson && (props.sharedGuides?.length ?? 0) > 0 ? <View style={styles.shared}>
          <Text style={styles.optionTitle}>Hướng dẫn thầy cô chia sẻ</Text>
          {props.sharedGuides?.map((item) => <TouchableOpacity
            key={`${item.kind}-${item.id}`}
            accessibilityRole="button"
            accessibilityLabel={`Mở hướng dẫn vẽ ${item.name_vi}, ${item.step_count} bước`}
            activeOpacity={0.84}
            disabled={props.guideBusy}
            onPress={() => props.onOpenSharedGuide?.(item)}
            style={[styles.optionRow, styles.divided]}
          >
            <Ionicons name={item.kind === 'subject' ? 'sparkles-outline' : 'people-outline'} size={22} color={palette.violet} accessible={false} />
            <View style={styles.headingCopy}>
              <Text style={styles.optionTitle} numberOfLines={1}>{item.name_vi}</Text>
              <Text style={styles.mutedText}>{item.step_count} bước vẽ</Text>
            </View>
            <Ionicons name="chevron-forward" size={18} color={palette.muted} accessible={false} />
          </TouchableOpacity>)}
        </View> : null}
        {props.guideError ? <Notice text={props.guideError} tone="warning" /> : null}
      </Card>
    </ScreenFrame>
  );
}

const styles = StyleSheet.create({
  topicPill: { alignItems: 'center', alignSelf: 'flex-start', backgroundColor: palette.lavender, borderRadius: 999, flexDirection: 'row', gap: 6, maxWidth: '100%', minHeight: 34, paddingHorizontal: 12 },
  topicPillLabel: { color: palette.muted, fontSize: 13, fontWeight: '700' },
  topicPillValue: { color: palette.ink, flexShrink: 1, fontSize: 13, fontWeight: '800' },
  headingCopy: { flex: 1, gap: 2, minWidth: 0 },
  mutedText: { color: palette.muted, flexShrink: 1, fontSize: 13, lineHeight: 18, minWidth: 0 },
  centered: { textAlign: 'center' },
  ideaCard: { gap: 16, padding: 20 },
  cardHeading: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  cardIcon: { width: 42, height: 42, borderRadius: 12, alignItems: 'center', justifyContent: 'center', backgroundColor: palette.lavender },
  cardTitle: { color: palette.ink, fontSize: 16, lineHeight: 22, fontWeight: '800' },
  options: { paddingVertical: 8, gap: 8 },
  shared: { gap: 8, paddingTop: 8 },
  optionRow: { alignItems: 'center', flexDirection: 'row', gap: 14, minHeight: 60 },
  optionPressed: { opacity: 0.84 },
  divided: { borderTopWidth: 1, borderTopColor: palette.line, paddingTop: 8 },
  optionTitle: { color: palette.ink, fontSize: 15, lineHeight: 20, fontWeight: '700' },
});
