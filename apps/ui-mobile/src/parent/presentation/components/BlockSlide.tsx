import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Animated, Easing, Image, Modal, Pressable, StyleSheet, Text, View } from 'react-native';
import { ResizeMode, Video } from 'expo-av';
import Svg, { Polyline } from 'react-native-svg';

const AnimatedPolyline = Animated.createAnimatedComponent(Polyline);
/** The drawing step plays again this long after its strokes finish, once. */
const REPLAY_MS = 15000;
const STROKE_MS = 1400;
const STROKE_GAP_MS = 450;
import { isCanvasBlock, type LessonBlockSlide, type LessonSlideBlock, type LessonSlideLayout } from '../../domain/lessonBlocks';
import { CanvasSlide } from './CanvasSlide';
import { AnnotatedPhoto, PartChips } from './AnnotatedPhoto';
import { SecondaryButton, palette, radius, textSize } from './ui';

type Source = { uri: string; headers: Record<string, string> };
type Sources = { photoSource: (photoId: string) => Promise<Source>; videoSource: (videoId: string) => Promise<Source> };
type Tone = { accent: string; tint: string };

/** One hue per layout, the same ones the web slides use; `tint` is the accent at about 12% over white. */
const TONES: Record<LessonSlideLayout, Tone> = {
  TEXT: { accent: '#7435D5', tint: '#F4ECFD' },
  TITLE: { accent: '#7435D5', tint: '#F4ECFD' },
  OBSERVE: { accent: '#16766B', tint: '#E6F4F2' },
  PHOTO_TEXT: { accent: '#B95F12', tint: '#FDF0E4' },
  DRAW_STEPS: { accent: '#2A62BF', tint: '#E9F0FB' },
  CLIP: { accent: '#B53A35', tint: '#FBEAE9' },
  QUESTIONS: { accent: '#A8387A', tint: '#FAE8F2' },
  VOCAB: { accent: '#2F7A3C', tint: '#E8F4EA' },
  SAFETY: { accent: '#8F6200', tint: '#FFF3D6' },
  FREE: { accent: '#7435D5', tint: '#F4ECFD' },
};

function PhotoBlock({ block, photoSource }: { block: Extract<LessonSlideBlock, { type: 'PHOTO' }>; photoSource: Sources['photoSource'] }): React.JSX.Element {
  const [source, setSource] = useState<Source | null>(null);
  const [failed, setFailed] = useState(false);
  const load = useRef(photoSource);
  load.current = photoSource;
  useEffect(() => {
    let live = true;
    setSource(null); setFailed(false);
    load.current(block.photo_id).then((value) => { if (live) setSource(value); }).catch(() => { if (live) setFailed(true); });
    return () => { live = false; };
  }, [block.photo_id]);
  const marks = block.marks ?? [];
  return (
    <View style={styles.gapSmall}>
      {source
        ? <View style={styles.photoFrame}><AnnotatedPhoto photo={{ photo_id: block.photo_id, aspect: block.aspect ?? 1, marks, origin: 'illustration' }} source={source} term={block.caption ?? ''} still compact /></View>
        : <Text style={styles.muted}>{failed ? 'Chưa tải được ảnh.' : 'Đang tải ảnh…'}</Text>}
      <PartChips marks={marks} />
      {block.caption ? <Text style={styles.caption}>{block.caption}</Text> : null}
    </View>
  );
}

function ClipBlock({ block, videoSource, tone }: { block: Extract<LessonSlideBlock, { type: 'CLIP' }>; videoSource: Sources['videoSource']; tone: Tone }): React.JSX.Element {
  const [source, setSource] = useState<Source | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => { setSource(null); setFailed(false); }, [block.video_id]);
  const load = () => { setFailed(false); videoSource(block.video_id).then(setSource).catch(() => setFailed(true)); };
  return (
    <View style={styles.gapSmall}>
      {source ? (
        <View style={styles.video}>
          <Video source={source} style={StyleSheet.absoluteFill} resizeMode={ResizeMode.CONTAIN} useNativeControls shouldPlay isMuted />
        </View>
      ) : (
        <Pressable accessibilityRole="button" accessibilityLabel={`Xem clip${block.label ? `: ${block.label}` : ''}`} onPress={load} style={[styles.playButton, { backgroundColor: tone.accent }]}>
          <View style={styles.playIcon}><View style={styles.playTriangle} /></View>
          <Text style={styles.playLabel}>Xem clip{block.label ? `: ${block.label}` : ''}</Text>
        </Pressable>
      )}
      {failed ? <Text style={styles.muted}>Chưa tải được clip.</Text> : null}
    </View>
  );
}

function strokeLength(stroke: ReadonlyArray<readonly [number, number]>): number {
  let total = 0;
  for (let i = 1; i < stroke.length; i += 1) total += Math.hypot(stroke[i]![0] - stroke[i - 1]![0], stroke[i]![1] - stroke[i - 1]![1]);
  return Math.max(total, 0.01);
}

function ReferencePhoto({ photoId, photoSource }: { photoId: string; photoSource: Sources['photoSource'] }): React.JSX.Element | null {
  const [source, setSource] = useState<Source | null>(null);
  const load = useRef(photoSource);
  load.current = photoSource;
  useEffect(() => {
    let live = true;
    setSource(null);
    load.current(photoId).then((value) => { if (live) setSource(value); }).catch(() => undefined);
    return () => { live = false; };
  }, [photoId]);
  if (!source) return null;
  return <Image source={source} style={styles.refPhoto} resizeMode="cover" accessibilityLabel="Ảnh thật để bé nhìn khi vẽ" />;
}

type DrawStep = Extract<LessonSlideBlock, { type: 'DRAW_STEPS' }>['steps'][number];

/** The drawing canvas. Earlier steps are fixed; the current step's strokes draw themselves when `replay` changes. */
function DrawCanvas({ steps, at, accent, replay, size, onDone }: { steps: ReadonlyArray<DrawStep>; at: number; accent: string; replay: number; size: number; onDone?: () => void }): React.JSX.Element {
  const progress = useRef(new Animated.Value(0)).current;
  const current = steps[at]?.strokes ?? [];
  const lengths = useMemo(() => current.map(strokeLength), [current]);
  useEffect(() => {
    progress.setValue(0);
    const total = Math.max(1, current.length) * STROKE_GAP_MS + STROKE_MS;
    const run = Animated.timing(progress, { toValue: total, duration: total, easing: Easing.linear, useNativeDriver: false });
    run.start(({ finished }) => { if (finished) onDone?.(); });
    return () => run.stop();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [at, replay, current]);
  return (
    <View style={{ width: size, height: size }}>
      <Svg viewBox="0 0 100 100" width={size} height={size}>
        {steps.slice(0, at).flatMap((step, stepIndex) => step.strokes.map((stroke, strokeIndex) => (
          <Polyline key={`${stepIndex}-${strokeIndex}`} points={stroke.map((point) => `${point[0]},${point[1]}`).join(' ')} fill="none" strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.6} stroke="#3B3B3B" />
        )))}
        {current.map((stroke, strokeIndex) => {
          const start = strokeIndex * STROKE_GAP_MS;
          const length = lengths[strokeIndex]!;
          return (
            <AnimatedPolyline
              key={`now-${at}-${replay}-${strokeIndex}`}
              points={stroke.map((point) => `${point[0]},${point[1]}`).join(' ')}
              fill="none" strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.4} stroke={accent}
              strokeOpacity={progress.interpolate({ inputRange: [start, start + 40], outputRange: [0, 1], extrapolate: 'clamp' })}
              strokeDasharray={`${length} ${length}`}
              strokeDashoffset={progress.interpolate({ inputRange: [start, start + STROKE_MS], outputRange: [length, 0], extrapolate: 'clamp' })}
            />
          );
        })}
      </Svg>
    </View>
  );
}

function DrawBlock({ block, tone, referencePhotoId, photoSource }: { block: Extract<LessonSlideBlock, { type: 'DRAW_STEPS' }>; tone: Tone; referencePhotoId?: string; photoSource: Sources['photoSource'] }): React.JSX.Element {
  const [index, setIndex] = useState(0);
  const [replay, setReplay] = useState(0);
  const [zoom, setZoom] = useState(false);
  const [width, setWidth] = useState(0);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const autoPlayed = useRef(false);
  const last = Math.max(0, block.steps.length - 1);
  const at = Math.min(index, last);
  const stopTimer = () => { if (timer.current) { clearTimeout(timer.current); timer.current = null; } };
  useEffect(() => { setReplay(0); autoPlayed.current = false; stopTimer(); return stopTimer; }, [at]);
  const done = () => {
    if (autoPlayed.current || timer.current) return;
    timer.current = setTimeout(() => { timer.current = null; autoPlayed.current = true; setReplay((v) => v + 1); }, REPLAY_MS);
  };
  const replayNow = () => { stopTimer(); autoPlayed.current = true; setReplay((v) => v + 1); };
  const step = (to: number) => { setIndex(Math.max(0, Math.min(last, to))); };
  const size = Math.max(200, width);
  return (
    <View style={styles.gap} onLayout={(event) => setWidth(Math.floor(event.nativeEvent.layout.width))}>
      <View style={styles.stepHeader}>
        <Text style={[styles.stepCount, { color: tone.accent }]}>Bước {at + 1} / {block.steps.length}</Text>
        <View style={styles.stepDots}>
          {block.steps.map((_, i) => (
            <View key={i} style={[styles.stepDot, i < at && { backgroundColor: tone.accent, opacity: 0.5 }, i === at && { backgroundColor: tone.accent, transform: [{ scale: 1.4 }] }]} />
          ))}
        </View>
      </View>
      {block.steps[at]?.text ? <Text style={styles.stepText}>{block.steps[at].text}</Text> : null}
      <View style={[styles.canvas, { borderColor: tone.accent, width: size, height: size }]} accessible accessibilityLabel={`Nét vẽ bước ${at + 1}`}>
        <DrawCanvas steps={block.steps} at={at} accent={tone.accent} replay={replay} size={size - 4} onDone={done} />
      </View>
      <View style={styles.row}>
        <View style={styles.flex}><SecondaryButton label="Bước trước" disabled={at === 0} onPress={() => step(at - 1)} /></View>
        <View style={styles.flex}><SecondaryButton label="Bước tiếp" disabled={at === last} onPress={() => step(at + 1)} /></View>
      </View>
      <View style={styles.row}>
        <View style={styles.flex}><SecondaryButton label="Xem lại nét vẽ" onPress={replayNow} /></View>
        <View style={styles.flex}><SecondaryButton label="Phóng to hình" onPress={() => setZoom(true)} /></View>
      </View>
      {referencePhotoId ? (
        <View style={styles.gapSmall}>
          <Text style={[styles.stepCount, { color: tone.accent }]}>Ảnh thật để nhìn khi vẽ</Text>
          <ReferencePhoto photoId={referencePhotoId} photoSource={photoSource} />
        </View>
      ) : null}
      <Modal visible={zoom} animationType="fade" onRequestClose={() => setZoom(false)} supportedOrientations={['portrait', 'landscape']}>
        <View style={styles.zoomRoot}>
          <Text style={styles.zoomCount}>Bước {at + 1} / {block.steps.length}</Text>
          <View style={styles.zoomStage}>
            <DrawCanvas steps={block.steps} at={at} accent={tone.accent} replay={replay} size={Math.min(width + 40, 560)} />
          </View>
          <View style={styles.row}>
            <View style={styles.flex}><SecondaryButton label="Bước trước" disabled={at === 0} onPress={() => step(at - 1)} /></View>
            <View style={styles.flex}><SecondaryButton label="Bước tiếp" disabled={at === last} onPress={() => step(at + 1)} /></View>
          </View>
          <SecondaryButton label="Đóng" onPress={() => setZoom(false)} />
        </View>
      </Modal>
    </View>
  );
}

/** A question the child answers aloud; the parent taps to see the answer. */
function QuestionCard({ number, text, answer, tone }: { number: number; text: string; answer?: string; tone: Tone }): React.JSX.Element {
  const [open, setOpen] = useState(false);
  return (
    <View style={[styles.qCard, { backgroundColor: tone.tint }]}>
      <View style={styles.qRow}>
        <View style={[styles.qNumber, { backgroundColor: tone.accent }]}><Text style={styles.qNumberText}>{number}</Text></View>
        <Text style={styles.qText}>{text}</Text>
      </View>
      {answer ? (
        open
          ? <Text style={styles.qAnswer}><Text style={{ color: tone.accent, fontWeight: '800' }}>Đáp án: </Text>{answer}</Text>
          : <Pressable accessibilityRole="button" accessibilityLabel="Xem đáp án" onPress={() => setOpen(true)} style={[styles.qReveal, { borderColor: tone.accent }]}><Text style={[styles.qRevealText, { color: tone.accent }]}>Xem đáp án</Text></Pressable>
      ) : null}
    </View>
  );
}

function Block({ block, sources, tone, layout, referencePhotoId }: { block: LessonSlideBlock; sources: Sources; tone: Tone; layout: LessonSlideLayout; referencePhotoId?: string }): React.JSX.Element | null {
  switch (block.type) {
    case 'CANVAS': return (
      <CanvasSlide
        block={block}
        photoSource={sources.photoSource}
        tone={tone}
        renderWidget={(widget) => <Block block={widget} sources={sources} tone={tone} layout={layout} referencePhotoId={referencePhotoId} />}
      />
    );
    case 'TEXT': return <Text style={layout === 'TITLE' ? styles.lead : styles.bodyLarge}>{block.text}</Text>;
    case 'BULLETS': return (
      <View style={styles.gapSmall}>{block.items.map((item, i) => (
        <View key={`${i}-${item}`} style={styles.bulletRow}><View style={[styles.bullet, { backgroundColor: tone.accent }]} /><Text style={styles.body}>{item}</Text></View>
      ))}</View>
    );
    case 'PHOTO': return <PhotoBlock block={block} photoSource={sources.photoSource} />;
    case 'CLIP': return <ClipBlock block={block} videoSource={sources.videoSource} tone={tone} />;
    case 'DRAW_STEPS': return <DrawBlock block={block} tone={tone} referencePhotoId={referencePhotoId} photoSource={sources.photoSource} />;
    case 'QUESTIONS': return (
      <View style={styles.gapSmall}>{block.items.map((item, i) => <QuestionCard key={`${i}-${item.text}`} number={i + 1} text={item.text} answer={item.answer} tone={tone} />)}</View>
    );
    case 'VOCAB': return (
      <View style={styles.gapSmall}>{block.items.map((item, i) => (
        <View key={`${i}-${item.term}`} style={[styles.vCard, { backgroundColor: tone.tint, borderTopColor: tone.accent }]}>
          <Text style={styles.vTerm}>{item.term}</Text>
          <Text style={styles.body}>{item.plain}</Text>
        </View>
      ))}</View>
    );
    case 'SAFETY': return (
      <View style={[styles.safety, { backgroundColor: tone.tint, borderLeftColor: tone.accent }]}>
        {block.items.map((item, i) => (
          <View key={`${i}-${item}`} style={styles.bulletRow}><View style={[styles.diamond, { backgroundColor: tone.accent }]} /><Text style={styles.body}>{item}</Text></View>
        ))}
      </View>
    );
    default: return null;
  }
}

/** One lesson slide made of blocks. View only: nothing here edits the lesson. */
export function BlockSlide({ slide, photoSource, videoSource, referencePhotoId }: { slide: LessonBlockSlide; referencePhotoId?: string } & Sources): React.JSX.Element {
  const sources = { photoSource, videoSource };
  const tone = TONES[slide.layout] ?? TONES.TEXT;
  return (
    <View style={styles.gap}>
      <View style={styles.titleRow}>
        <View style={[styles.titleBar, { backgroundColor: tone.accent }]} />
        <Text accessibilityRole="header" style={styles.title}>{slide.title}</Text>
      </View>
      {slide.blocks.map((block, index) => <Block key={`${slide.title}-${index}`} block={block} sources={sources} tone={tone} layout={slide.layout} referencePhotoId={referencePhotoId} />)}
    </View>
  );
}

const styles = StyleSheet.create({
  gap: { gap: 16 },
  gapSmall: { gap: 10 },
  flex: { flex: 1 },
  row: { flexDirection: 'row', gap: 10 },
  titleRow: { flexDirection: 'row', alignItems: 'stretch', gap: 12 },
  titleBar: { width: 5, borderRadius: radius.full },
  title: { flex: 1, color: palette.ink, fontSize: 24, lineHeight: 31, fontWeight: '800' },
  body: { color: palette.ink, fontSize: textSize.body + 1, lineHeight: 24, flexShrink: 1 },
  bodyLarge: { color: palette.ink, fontSize: 17, lineHeight: 27 },
  lead: { color: palette.ink, fontSize: 18, lineHeight: 28, fontWeight: '600' },
  muted: { color: palette.muted, fontSize: textSize.body, lineHeight: 22 },
  caption: { color: palette.ink, fontSize: textSize.body + 1, fontWeight: '800', textAlign: 'center' },
  bulletRow: { flexDirection: 'row', gap: 12, alignItems: 'flex-start' },
  bullet: { width: 8, height: 8, borderRadius: radius.full, marginTop: 9 },
  diamond: { width: 8, height: 8, marginTop: 9, transform: [{ rotate: '45deg' }] },
  photoFrame: { borderRadius: radius.m, overflow: 'hidden', backgroundColor: '#F6F1E8' },
  qCard: { borderRadius: radius.s, padding: 14, gap: 10 },
  qRow: { flexDirection: 'row', gap: 12, alignItems: 'flex-start' },
  qNumber: { width: 28, height: 28, borderRadius: radius.full, alignItems: 'center', justifyContent: 'center' },
  qNumberText: { color: '#FFFFFF', fontSize: textSize.small, fontWeight: '800' },
  qText: { flex: 1, color: palette.ink, fontSize: textSize.body + 1, lineHeight: 23, fontWeight: '700' },
  qAnswer: { color: palette.ink, fontSize: textSize.body, lineHeight: 22, paddingLeft: 40 },
  qReveal: { alignSelf: 'flex-start', marginLeft: 40, minHeight: 36, justifyContent: 'center', paddingHorizontal: 14, borderRadius: radius.full, borderWidth: 1.5 },
  qRevealText: { fontSize: textSize.small, fontWeight: '800' },
  vCard: { borderRadius: radius.s, borderTopWidth: 4, paddingHorizontal: 14, paddingTop: 10, paddingBottom: 12, gap: 4 },
  vTerm: { color: palette.ink, fontSize: 18, lineHeight: 24, fontWeight: '800' },
  safety: { borderRadius: radius.s, borderLeftWidth: 5, padding: 14, gap: 10 },
  stepHeader: { gap: 8 },
  stepCount: { fontSize: textSize.small, fontWeight: '800' },
  stepDots: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  stepDot: { width: 8, height: 8, borderRadius: radius.full, backgroundColor: palette.line },
  stepText: { color: palette.ink, fontSize: 19, lineHeight: 28, fontWeight: '700' },
  canvas: { alignSelf: 'center', backgroundColor: '#FFFDF8', borderRadius: radius.m, borderWidth: 2, overflow: 'hidden' },
  refPhoto: { width: '100%', aspectRatio: 1, borderRadius: radius.m, backgroundColor: '#F6F1E8' },
  zoomRoot: { flex: 1, backgroundColor: '#FFFDF8', padding: 16, gap: 14, justifyContent: 'center' },
  zoomCount: { color: palette.ink, fontSize: 20, fontWeight: '800', textAlign: 'center' },
  zoomStage: { alignItems: 'center', justifyContent: 'center' },
  video: { width: '100%', aspectRatio: 16 / 9, backgroundColor: '#000', borderRadius: radius.s, overflow: 'hidden' },
  playButton: { flexDirection: 'row', alignItems: 'center', alignSelf: 'flex-start', gap: 10, minHeight: 48, paddingVertical: 8, paddingLeft: 10, paddingRight: 20, borderRadius: radius.full },
  playIcon: { width: 32, height: 32, borderRadius: radius.full, backgroundColor: 'rgba(255,255,255,0.25)', alignItems: 'center', justifyContent: 'center' },
  playTriangle: { marginLeft: 3, width: 0, height: 0, borderTopWidth: 7, borderBottomWidth: 7, borderLeftWidth: 11, borderTopColor: 'transparent', borderBottomColor: 'transparent', borderLeftColor: '#FFFFFF' },
  playLabel: { color: '#FFFFFF', fontSize: textSize.body, fontWeight: '800', flexShrink: 1 },
});
