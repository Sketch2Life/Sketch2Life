import { Audio } from 'expo-av';
import React, { useEffect, useRef, useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import type { GuideClipV1, GuideLearningStepV1, GuideLearningV1 } from '../../domain/svgGuide';
import { GuideLessonModal } from './GuideLessonModal';
import { palette, radius } from './ui';

type Props = Readonly<{
  learning: GuideLearningV1;
  stageIndex: number;
  stageCount: number;
  audioSource?: (clipId: string) => Promise<{ uri: string; headers: Record<string, string> }>;
  photoSource?: (photoId: string) => Promise<{ uri: string; headers: Record<string, string> }>;
  videoSource?: (videoId: string) => Promise<{ uri: string; headers: Record<string, string> }>;
}>;

/** Plays clips one after another; a new step or leaving the card cancels what is playing. */
function useClipPlayer(audioSource: Props['audioSource'], stopKey: number) {
  const sound = useRef<Audio.Sound | null>(null);
  const run = useRef(0);
  const [playing, setPlaying] = useState('');
  const [failed, setFailed] = useState(false);
  const stop = async () => {
    run.current += 1;
    const current = sound.current;
    sound.current = null;
    setPlaying('');
    if (current) await current.unloadAsync().catch(() => undefined);
  };
  const playAll = async (clips: ReadonlyArray<GuideClipV1>): Promise<boolean> => {
    if (!audioSource) return false;
    await stop();
    const mine = run.current;
    for (const clip of clips) {
      if (mine !== run.current) return false;
      try {
        const source = await audioSource(clip.clip_id);
        const { sound: created } = await Audio.Sound.createAsync(source, { shouldPlay: true });
        if (mine !== run.current) { await created.unloadAsync().catch(() => undefined); return false; }
        sound.current = created;
        setPlaying(clip.clip_id);
        setFailed(false);
        await new Promise<void>((done) => created.setOnPlaybackStatusUpdate((status) => {
          if (!status.isLoaded || status.didJustFinish) done();
        }));
        if (sound.current === created) { sound.current = null; await created.unloadAsync().catch(() => undefined); }
      } catch {
        setFailed(true);
        return false;
      }
    }
    if (mine !== run.current) return false;
    setPlaying('');
    return true;
  };
  useEffect(() => { setFailed(false); return () => { void stop(); }; }, [stopKey]);
  return { playing, failed, playAll, stop };
}

/** What the part just drawn is and does, with a little more on request (FEAT-113). */
export function GuideLearningCard({ learning, stageIndex, stageCount, audioSource, photoSource, videoSource }: Props): React.JSX.Element | null {
  // The lesson opens only because the child asked: tapping the button, or moving to another step.
  // Arriving on the screen shows the card alone.
  const [open, setOpen] = useState(false);
  const [spoken, setSpoken] = useState(false);
  const [activeLabel, setActiveLabel] = useState<string | null>(null);
  const [adult, setAdult] = useState(false);
  const arrived = useRef(true);
  useEffect(() => {
    setSpoken(false);
    setActiveLabel(null);
    if (arrived.current) { arrived.current = false; return; }
    setOpen(true);
  }, [stageIndex]);
  const shown = learning.steps[stageIndex]?.photo ?? learning.photo;
  const [muted, setMuted] = useState(false);
  const voice = useClipPlayer(audioSource, stageIndex);
  const step: GuideLearningStepV1 | undefined = learning.steps[stageIndex];
  const clipsFor = (item: GuideLearningStepV1) => (stageIndex === 0
    ? [learning.overview.intro, item.voice.core]
    : [item.voice.core]);
  // Each new step reads itself out; the child does not have to press anything.
  // The step is told in order: what it is, then each circled part on its own, then its clips appear.
  const narration = useRef(0);
  const tell = (item: GuideLearningStepV1) => {
    narration.current += 1;
    const mine = narration.current;
    const alive = () => mine === narration.current;
    void (async () => {
      setSpoken(false);
      setActiveLabel(null);
      if (!(await voice.playAll(clipsFor(item))) || !alive()) return;
      for (const stop of item.tour ?? []) {
        setActiveLabel(stop.label);
        if (!(await voice.playAll([stop.clip])) || !alive()) return;
      }
      setActiveLabel(null);
      setSpoken(true);
      // Then what the child is told next: something to know, a question, and (after a moment to think) its answer.
      for (const slot of ['more', 'challenge', 'answer'] as const) {
        const clip = item.voice[slot];
        if (!clip) continue;
        if (slot === 'answer') { await new Promise<void>((resolve) => setTimeout(resolve, 2500)); if (!alive()) return; }
        if (!(await voice.playAll([clip])) || !alive()) return;
      }
    })();
  };
  useEffect(() => {
    if (!step || !open) return undefined;
    if (!audioSource || muted) { const timer = setTimeout(() => setSpoken(true), 2500); return () => clearTimeout(timer); }
    tell(step);
    return () => { narration.current += 1; };
  }, [stageIndex, muted, open]);
  if (!step) return null;
  const last = stageIndex === stageCount - 1;
  const { overview, closing } = learning;

  const hasAdultNotes = stageIndex === 0 || last || learning.review_status === 'DRAFT';

  return (
    <View style={styles.wrap}>
      <View style={styles.tile}>
        <View style={styles.tileText}>
          <Text style={styles.count}>{`${stageIndex + 1}/${stageCount}`}</Text>
          <Text style={styles.term} numberOfLines={2}>{step.term_vi}</Text>
        </View>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={`Xem bài: ${step.term_vi}`}
          onPress={() => setOpen(true)}
          style={styles.play}
        >
          <Ionicons name="play" size={24} color={palette.actionText} style={styles.playGlyph} accessible={false} />
        </Pressable>
        {audioSource ? (
          <Pressable
            accessibilityRole="switch"
            accessibilityState={{ checked: !muted }}
            accessibilityLabel={muted ? 'Bật giọng đọc' : 'Tắt giọng đọc'}
            onPress={() => { if (!muted) void voice.stop(); setMuted((value) => !value); }}
            style={[styles.speaker, muted && styles.speakerOff]}
          >
            <Ionicons name={muted ? 'volume-mute' : 'volume-high'} size={22} color={muted ? palette.muted : palette.violetDeep} accessible={false} />
          </Pressable>
        ) : null}
      </View>
      {voice.failed ? <Text style={styles.draft}>Chưa phát được giọng đọc.</Text> : null}

      {hasAdultNotes ? (
        <View style={styles.adult}>
          <Pressable
            accessibilityRole="button"
            accessibilityState={{ expanded: adult }}
            onPress={() => setAdult((value) => !value)}
            style={styles.adultHead}
          >
            <Text style={styles.adultTitle}>{adult ? 'Thu gọn' : 'Dành cho người lớn'}</Text>
          </Pressable>
          {adult ? (
            <View style={{ gap: 6 }}>
              {stageIndex === 0 ? (
                <>
                  <Text style={styles.body}>{overview.what_vi}</Text>
                  <Text style={styles.body}>{overview.daily_life_vi}</Text>
                  <Text style={styles.safety}>{overview.safety_vi}</Text>
                  <Text style={styles.body}>{overview.try_at_home_vi}</Text>
                </>
              ) : null}
              {last ? (
                <>
                  <Text style={styles.body}>{closing.ask_find_vi}</Text>
                  <Text style={styles.body}>{closing.ask_recall_vi}</Text>
                  <Text style={styles.body}>{closing.riddle_vi}</Text>
                  <Text style={styles.recap}>{closing.recap_vi}</Text>
                </>
              ) : null}
              {learning.review_status === 'DRAFT' ? (
                <Text style={styles.draft}>Kiến thức bản nháp, người lớn nên đọc qua trước khi cho trẻ xem.</Text>
              ) : null}
            </View>
          ) : null}
        </View>
      ) : null}

      <GuideLessonModal
        visible={open}
        step={step}
        photo={shown}
        closeup={step.closeup}
        spoken={spoken}
        activeLabel={activeLabel}
        position={{ index: stageIndex, count: stageCount }}
        photoSource={photoSource}
        videoSource={videoSource}
        onReplay={() => tell(step)}
        onClose={() => { narration.current += 1; void voice.stop(); setSpoken(true); setActiveLabel(null); setOpen(false); }}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: 10, marginTop: 12 },
  tile: {
    flexDirection: 'row', alignItems: 'center', gap: 10, borderRadius: 20,
    backgroundColor: palette.lavender, paddingVertical: 10, paddingLeft: 16, paddingRight: 10,
  },
  tileText: { flex: 1, gap: 0 },
  count: { color: palette.muted, fontSize: 13, fontWeight: '700' },
  term: { color: palette.ink, fontSize: 24, lineHeight: 30, fontWeight: '800' },
  play: {
    width: 56, height: 56, borderRadius: radius.full, backgroundColor: palette.violet,
    borderBottomWidth: 3, borderBottomColor: palette.violetDeep,
    alignItems: 'center', justifyContent: 'center',
  },
  playGlyph: { marginLeft: 3 },
  speaker: {
    width: 48, height: 48, borderRadius: radius.full, backgroundColor: '#fff',
    alignItems: 'center', justifyContent: 'center',
  },
  speakerOff: { opacity: 0.55 },
  adult: { borderRadius: 12, paddingHorizontal: 4, gap: 8 },
  adultHead: { minHeight: 44, justifyContent: 'center', alignItems: 'center' },
  adultTitle: { color: palette.muted, fontSize: 14, fontWeight: '700', textDecorationLine: 'underline' },
  body: { color: palette.ink, fontSize: 15, lineHeight: 22 },
  safety: { color: palette.warning, fontSize: 15, lineHeight: 22, fontWeight: '700' },
  recap: { color: palette.success, fontSize: 15, lineHeight: 22, fontWeight: '700' },
  draft: { color: palette.muted, fontSize: 13, lineHeight: 18, textAlign: 'center' },
});
