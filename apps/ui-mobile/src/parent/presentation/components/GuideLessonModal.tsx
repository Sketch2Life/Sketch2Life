import { ResizeMode, Video, type AVPlaybackStatus } from 'expo-av';
import React, { useEffect, useState } from 'react';
import { Image, Linking, Modal, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { WebView } from 'react-native-webview';
import type { GuideLearningStepV1, GuidePhotoV1 } from '../../domain/svgGuide';
import { isEmbedHost, sourceName } from '../../domain/guideEmbed';
import { AnnotatedPhoto, PartChips } from './AnnotatedPhoto';
import { palette, radius } from './ui';

type Source = { uri: string; headers: Record<string, string> };


type Props = Readonly<{
  visible: boolean;
  step: GuideLearningStepV1;
  photo: GuidePhotoV1 | null | undefined;
  /** The close-up of the part; with the photo it makes a pair: the close-up large, the whole drawing small beside it. */
  closeup?: GuidePhotoV1 | null;
  /** True once the voice has finished reading this step. */
  spoken: boolean;
  /** The circled part being explained right now, if the voice is going through them one by one. */
  activeLabel?: string | null;
  /** Which step of how many, shown as dots. */
  position?: { index: number; count: number };
  photoSource?: (photoId: string) => Promise<Source>;
  videoSource?: (videoId: string) => Promise<Source>;
  onReplay: () => void;
  onClose: () => void;
}>;

/**
 * One step as a lesson that plays by itself (FEAT-113, ages 3-6): the part is circled on a 2D picture
 * while the voice reads; when the voice is done the clips of that part play. The child only taps to go on.
 */
export function GuideLessonModal({ visible, step, photo, closeup, spoken, activeLabel = null, position, photoSource, videoSource, onReplay, onClose }: Props): React.JSX.Element {
  const [photoUri, setPhotoUri] = useState<Source | null>(null);
  const [closeupUri, setCloseupUri] = useState<Source | null>(null);
  const [swapped, setSwapped] = useState(false);
  const [answerShown, setAnswerShown] = useState(false);
  const [videoUri, setVideoUri] = useState<Source | null>(null);
  const [clipIndex, setClipIndex] = useState(0);
  const [seeingPhoto, setSeeingPhoto] = useState(false);
  const videos = step.videos ?? [];
  const embeds = step.embeds ?? [];
  // Built-in clips first, then the videos a teacher linked.
  const total = videos.length + embeds.length;
  const showVideo = spoken && total > 0 && !seeingPhoto;
  const at = Math.min(clipIndex, Math.max(total - 1, 0));
  const clip = at < videos.length ? videos[at] : undefined;
  const embed = at >= videos.length ? embeds[at - videos.length] : undefined;

  // A new step starts again from the photo.
  useEffect(() => { setClipIndex(0); setSeeingPhoto(false); setSwapped(false); setAnswerShown(false); }, [step.step_index, visible]);

  useEffect(() => {
    setPhotoUri(null);
    if (!visible || !photoSource || !photo) return undefined;
    let live = true;
    photoSource(photo.photo_id).then((source) => { if (live) setPhotoUri(source); }).catch(() => undefined);
    return () => { live = false; };
  }, [visible, photo?.photo_id]);

  useEffect(() => {
    setCloseupUri(null);
    if (!visible || !photoSource || !closeup) return undefined;
    let live = true;
    photoSource(closeup.photo_id).then((source) => { if (live) setCloseupUri(source); }).catch(() => undefined);
    return () => { live = false; };
  }, [visible, closeup?.photo_id]);

  useEffect(() => {
    setVideoUri(null);
    if (!showVideo || !videoSource || !clip) return undefined;
    let live = true;
    videoSource(clip.video_id).then((source) => { if (live) setVideoUri(source); }).catch(() => undefined);
    return () => { live = false; };
  }, [showVideo, clip?.video_id]);

  const onStatus = (status: AVPlaybackStatus) => {
    if (status.isLoaded && status.didJustFinish && total > 1) setClipIndex((value) => (value + 1) % total);
  };

  return (
    <Modal visible={visible} animationType="fade" transparent onRequestClose={onClose}>
      <View style={styles.backdrop}>
        <View style={styles.sheet}>
          <ScrollView contentContainerStyle={styles.content}>
            <View style={styles.head}>
              <View style={{ flex: 1 }}>
                {position ? <Text style={styles.position}>{`Bước ${position.index + 1} / ${position.count}`}</Text> : null}
                <Text accessibilityRole="header" style={styles.term}>{step.term_vi}</Text>
              </View>
              <Pressable accessibilityRole="button" accessibilityLabel="Đóng" onPress={onClose} style={styles.x}>
                <Ionicons name="close" size={22} color={palette.violetDeep} accessible={false} />
              </Pressable>
            </View>
            <Text style={styles.explanation}>{step.knowledge.core_vi}</Text>
            {showVideo && embed ? (
              <View style={{ gap: 6 }}>
                <View style={[styles.frame, { aspectRatio: 16 / 9 }]}>
                  <WebView
                    source={{ uri: embed.embed_url }}
                    style={StyleSheet.absoluteFill}
                    originWhitelist={['https://www.youtube-nocookie.com', 'https://player.vimeo.com']}
                    onShouldStartLoadWithRequest={(request) => isEmbedHost(request.url)}
                    javascriptEnabled
                    allowsInlineMediaPlayback
                    mediaPlaybackRequiresUserAction={false}
                    setSupportMultipleWindows={false}
                    allowsFullscreenVideo={false}
                  />
                </View>
                <Text style={styles.label}>{embed.label_vi}</Text>
                {total > 1 ? (
                  <Pressable accessibilityRole="button" onPress={() => setClipIndex((value) => (value + 1) % total)} style={styles.ghost}>
                    <Text style={styles.ghostLabel}>Clip tiếp theo</Text>
                  </Pressable>
                ) : null}
              </View>
            ) : showVideo && clip ? (
              <View style={{ gap: 6 }}>
                <View style={[styles.frame, { aspectRatio: Math.min(Math.max(clip.aspect, 0.6), 1.8) }]}>
                  {videoUri ? (
                    <Video
                      source={videoUri}
                      style={StyleSheet.absoluteFill}
                      resizeMode={ResizeMode.CONTAIN}
                      shouldPlay
                      isLooping={total === 1}
                      isMuted
                      onPlaybackStatusUpdate={onStatus}
                    />
                  ) : null}
                </View>
                <Text style={styles.label}>{clip.label_vi}</Text>
                <Text style={styles.credit}>
                  {`Clip: ${clip.author} · ${clip.license} · `}
                  <Text accessibilityRole="link" style={styles.link} onPress={() => void Linking.openURL(clip.source_url)}>{sourceName(clip.source_url)}</Text>
                </Text>
              </View>
            ) : photo && photoUri && closeup && closeupUri ? (
              <View style={{ gap: 10 }}>
                {/* While the parts are told one by one the rings are the point: the whole drawing is large then. */}
                {swapped || activeLabel !== null ? (
                  <AnnotatedPhoto photo={photo} source={photoUri} term={step.term_vi} activeLabel={activeLabel} told={spoken} still />
                ) : (
                  <View style={[styles.frame, styles.light, { aspectRatio: Math.min(Math.max(closeup.aspect ?? 1, 0.7), 1.4) }]}>
                    <Image source={closeupUri} accessibilityLabel={`Ảnh nhìn gần: ${step.term_vi}`} resizeMode="contain" style={StyleSheet.absoluteFill} />
                  </View>
                )}
                <Pressable
                  accessibilityRole="button"
                  accessibilityLabel={swapped || activeLabel !== null ? 'Xem ảnh nhìn gần' : 'Xem hình gốc'}
                  disabled={activeLabel !== null}
                  onPress={() => setSwapped((value) => !value)}
                  style={styles.inset}
                >
                  {swapped || activeLabel !== null ? (
                    <View style={[styles.insetPic, { aspectRatio: Math.min(Math.max(closeup.aspect ?? 1, 0.7), 1.4) }]}>
                      <Image source={closeupUri} resizeMode="contain" style={StyleSheet.absoluteFill} />
                    </View>
                  ) : (
                    <AnnotatedPhoto photo={photo} source={photoUri} term={step.term_vi} activeLabel={activeLabel} told={spoken} still compact />
                  )}
                  <Text style={styles.insetTag}>{swapped || activeLabel !== null ? 'Nhìn gần' : 'Hình gốc'}</Text>
                </Pressable>
                {!(swapped || activeLabel !== null) ? <PartChips marks={photo.marks ?? []} activeLabel={activeLabel} /> : null}
              </View>
            ) : photo && photoUri ? (
              <View style={{ gap: 4 }}>
                <AnnotatedPhoto photo={photo} source={photoUri} term={step.term_vi} activeLabel={activeLabel} told={spoken} />
                {photo.author && photo.source_url ? (
                  <Text style={styles.credit}>
                    {`Ảnh: ${photo.author} · ${photo.license ?? ''} · `}
                    <Text accessibilityRole="link" style={styles.link} onPress={() => void Linking.openURL(photo.source_url ?? '')}>{sourceName(photo.source_url)}</Text>
                  </Text>
                ) : null}
              </View>
            ) : null}
            {spoken && !showVideo ? (
              <View style={styles.talk}>
                <Text style={styles.talkHead}>Con có biết không?</Text>
                <Text style={styles.talkBody}>{step.knowledge.more_vi}</Text>
                <Text style={styles.talkHead}>Thử thách</Text>
                <Text style={styles.talkBody}>{step.knowledge.challenge_vi}</Text>
                {step.knowledge.answer_vi ? (
                  answerShown
                    ? <Text style={[styles.talkBody, styles.answer]}>{step.knowledge.answer_vi}</Text>
                    : (
                      <Pressable accessibilityRole="button" onPress={() => setAnswerShown(true)} style={styles.ghost}>
                        <Text style={styles.ghostLabel}>Xem đáp án</Text>
                      </Pressable>
                    )
                ) : null}
              </View>
            ) : null}
            <View style={styles.row}>
              {total > 0 && spoken ? (
                <Pressable accessibilityRole="button" onPress={() => setSeeingPhoto((value) => !value)} style={styles.ghost}>
                  <Text style={styles.ghostLabel}>{showVideo ? 'Xem ảnh' : 'Xem clip'}</Text>
                </Pressable>
              ) : null}
              <Pressable accessibilityRole="button" onPress={() => { setSeeingPhoto(false); setClipIndex(0); onReplay(); }} style={styles.ghost}>
                <Ionicons name="refresh" size={18} color={palette.violetDeep} accessible={false} />
                <Text style={styles.ghostLabel}>Nghe lại</Text>
              </Pressable>
            </View>
          </ScrollView>
          <View style={styles.footer}>
            <Pressable accessibilityRole="button" onPress={onClose} style={styles.close}>
              <Text style={styles.closeLabel}>Tiếp tục vẽ</Text>
            </Pressable>
          </View>
        </View>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  backdrop: { flex: 1, backgroundColor: 'rgba(23,36,62,0.52)', justifyContent: 'flex-end' },
  sheet: { maxHeight: '88%', backgroundColor: '#fff', borderTopLeftRadius: 20, borderTopRightRadius: 20, overflow: 'hidden' },
  content: { gap: 14, padding: 18 },
  footer: { paddingHorizontal: 18, paddingTop: 12, paddingBottom: 24, borderTopWidth: 1, borderTopColor: '#E6EDF7' },
  head: { flexDirection: 'row', alignItems: 'flex-start', gap: 8 },
  term: { color: palette.ink, fontSize: 24, lineHeight: 30, fontWeight: '800' },
  position: { color: '#385B92', fontSize: 13, lineHeight: 20, fontWeight: '700' },
  explanation: { color: '#263B5C', fontSize: 16, lineHeight: 24, padding: 12, borderRadius: 12, backgroundColor: '#F0F5FF' },
  x: { width: 44, height: 44, borderRadius: radius.full, backgroundColor: palette.lavender, alignItems: 'center', justifyContent: 'center' },
  frame: { width: '100%', maxHeight: 380, borderRadius: radius.m, overflow: 'hidden', backgroundColor: '#000' },
  light: { backgroundColor: palette.lavender },
  // The small picture sits over the corner of the large one.
  inset: {
    position: 'absolute', right: 8, top: 8, width: '34%', overflow: 'hidden', borderRadius: radius.s, borderWidth: 3, borderColor: '#fff',
    backgroundColor: '#fff', elevation: 4,
  },
  insetPic: { width: '100%', backgroundColor: palette.lavender },
  insetTag: { position: 'absolute', left: 0, right: 0, bottom: 0, paddingVertical: 2, textAlign: 'center', fontSize: 13, fontWeight: '800', color: '#fff', backgroundColor: 'rgba(43,36,56,0.78)' },
  label: { color: palette.ink, fontSize: 20, fontWeight: '800' },
  credit: { color: palette.muted, fontSize: 13, lineHeight: 18 },
  link: { color: palette.violet, textDecorationLine: 'underline' },
  talk: { gap: 6, borderRadius: radius.m, backgroundColor: '#FFF6E6', padding: 14 },
  talkHead: { color: palette.violetDeep, fontSize: 16, fontWeight: '800' },
  talkBody: { color: palette.ink, fontSize: 18, lineHeight: 26 },
  answer: { color: palette.violetDeep, fontWeight: '700' },
  row: { flexDirection: 'row', gap: 10, flexWrap: 'wrap' },
  ghost: { minHeight: 44, paddingHorizontal: 18, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 6, borderRadius: radius.full, backgroundColor: palette.lavender },
  ghostLabel: { color: palette.violetDeep, fontSize: 15, fontWeight: '800' },
  close: { minHeight: 52, borderRadius: radius.full, backgroundColor: palette.violet, borderBottomWidth: 4, borderBottomColor: palette.violetDeep, alignItems: 'center', justifyContent: 'center' },
  closeLabel: { color: '#fff', fontSize: 18, fontWeight: '800' },
});
