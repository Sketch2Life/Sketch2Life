import React, { useEffect, useRef, useState } from 'react';
import { Animated, Easing, Image, Pressable, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import Svg, { Circle, Ellipse, Text as SvgText } from 'react-native-svg';
import type { GuidePhotoBoxV1, GuidePhotoMarkV1, GuidePhotoV1 } from '../../domain/svgGuide';
import { WHOLE, cameraView, labelsOf, ringColor, visibleMarks } from '../../domain/ringStyle';
import { palette, radius } from './ui';


type Props = Readonly<{
  photo: GuidePhotoV1;
  source: { uri: string; headers: Record<string, string> };
  term: string;
  /** The circled part the voice is explaining right now; the others are hidden and the picture moves to it. */
  activeLabel?: string | null;
  /** Every part has been told: the rings go out. */
  told?: boolean;
  onReplay?: () => void;
  /** The picture does not move: the part is told by its ring alone (the close-up beside it already shows the part large). */
  still?: boolean;
  /** Small version for the corner: no part chips, no replay button. */
  compact?: boolean;
}>;

/** The parts of a picture as numbered chips; the one being told stays bright. */
export function PartChips({ marks, activeLabel = null }: Readonly<{ marks: ReadonlyArray<GuidePhotoMarkV1>; activeLabel?: string | null }>): React.JSX.Element | null {
  const labels = labelsOf(marks);
  if (labels.length < 2) return null;
  return (
    <View style={styles.chips}>
      {labels.map((label, index) => (
        <View key={label} style={[styles.chip, activeLabel && activeLabel !== label ? styles.chipDim : null]}>
          <View style={[styles.badge, { backgroundColor: ringColor(marks.find((mark) => mark.label === label) ?? marks[0], marks) }]}>
            <Text style={styles.badgeText}>{index + 1}</Text>
          </View>
          <Text style={styles.chipLabel}>{label}</Text>
        </View>
      ))}
    </View>
  );
}

/**
 * A real photo that moves instead of explaining in words (FEAT-113, ages 3-6): it opens on the whole
 * animal, glides in on the part being taught, and the ring around that part pulses. While the voice goes
 * through the circled parts one by one, only the part being spoken about stays circled.
 */
export function AnnotatedPhoto({ photo, source, term, activeLabel = null, told = false, onReplay, still = false, compact = false }: Props): React.JSX.Element {
  const [width, setWidth] = useState(0);
  const [strokeScale, setStrokeScale] = useState(1);
  const scale = useRef(new Animated.Value(1)).current;
  const moveX = useRef(new Animated.Value(0)).current;
  const moveY = useRef(new Animated.Value(0)).current;
  const ringIn = useRef(new Animated.Value(0)).current;
  const pulse = useRef(new Animated.Value(0)).current;
  const started = useRef(false);

  const marks = photo.marks ?? [];
  const aspect = photo.aspect ?? 4 / 3;
  const labels = labelsOf(marks);
  const shown = visibleMarks(marks, activeLabel, told);
  const frameH = Math.min(width / aspect, width * 0.85);
  const imageW = Math.min(width, frameH * aspect);
  const imageH = imageW / aspect;
  const left = (width - imageW) / 2;
  const top = (frameH - imageH) / 2;

  // The view for this moment: the spoken part, else the photo's own focus, else the whole photo.
  const view: GuidePhotoBoxV1 = still ? WHOLE : cameraView(marks, photo.focus, activeLabel);
  const viewKey = `${photo.photo_id}|${activeLabel ?? ''}`;

  useEffect(() => {
    if (width <= 0 || frameH <= 0) return undefined;
    const target = Math.min(Math.max(Math.min(width / (view.w * imageW), frameH / (view.h * imageH)), 1), 4);
    const cx = (view.x + view.w / 2) * imageW;
    const cy = (view.y + view.h / 2) * imageH;
    const toX = width / 2 - (left + imageW / 2) - target * (cx - imageW / 2);
    const toY = frameH / 2 - (top + imageH / 2) - target * (cy - imageH / 2);
    const first = !started.current && !still;
    started.current = true;
    if (first) { scale.setValue(1); moveX.setValue(0); moveY.setValue(0); }
    setStrokeScale(target);
    ringIn.setValue(0);
    pulse.setValue(0);
    const move = Animated.parallel([
      Animated.timing(scale, { toValue: target, duration: 1000, delay: first ? 700 : 150, easing: Easing.inOut(Easing.cubic), useNativeDriver: true }),
      Animated.timing(moveX, { toValue: toX, duration: 1000, delay: first ? 700 : 150, easing: Easing.inOut(Easing.cubic), useNativeDriver: true }),
      Animated.timing(moveY, { toValue: toY, duration: 1000, delay: first ? 700 : 150, easing: Easing.inOut(Easing.cubic), useNativeDriver: true }),
    ]);
    const run = Animated.sequence([
      Animated.parallel([move, Animated.timing(ringIn, { toValue: 0.0001, duration: 1, useNativeDriver: true })]),
      Animated.timing(ringIn, { toValue: 1, duration: 300, useNativeDriver: true }),
      Animated.loop(Animated.sequence([
        Animated.timing(pulse, { toValue: 1, duration: 650, easing: Easing.inOut(Easing.quad), useNativeDriver: true }),
        Animated.timing(pulse, { toValue: 0, duration: 650, easing: Easing.inOut(Easing.quad), useNativeDriver: true }),
      ]), { iterations: 12 }),
    ]);
    run.start();
    return () => run.stop();
  }, [width, viewKey]);

  const ringBeat = pulse.interpolate({ inputRange: [0, 1], outputRange: [1, 0.35] });
  const ringOpacity = Animated.multiply(ringIn, ringBeat);
  const lineWidth = 3.5 / strokeScale;

  return (
    <View style={{ gap: compact ? 0 : 10 }}>
      <View
        onLayout={(event) => setWidth(event.nativeEvent.layout.width)}
        style={[styles.frame, { height: width > 0 ? frameH : undefined, aspectRatio: width > 0 ? undefined : aspect }]}
      >
        {width > 0 ? (
          <Animated.View
            style={{
              position: 'absolute', left, top, width: imageW, height: imageH,
              transform: [{ translateX: moveX }, { translateY: moveY }, { scale }],
            }}
          >
            <Image
              source={source}
              accessibilityLabel={`Hình: ${photo.title || term}`}
              resizeMode="cover"
              style={{ width: imageW, height: imageH }}
            />
            <Animated.View style={[StyleSheet.absoluteFill, { opacity: ringOpacity }]} pointerEvents="none">
              <Svg width={imageW} height={imageH}>
                {shown.map((mark, index) => {
                  const cx = (mark.x + mark.w / 2) * imageW;
                  const cy = (mark.y + mark.h / 2) * imageH;
                  const rx = (mark.w / 2) * imageW;
                  const ry = (mark.h / 2) * imageH;
                  const number = labels.indexOf(mark.label) + 1;
                  const color = ringColor(mark, marks);
                  return (
                    <React.Fragment key={`${mark.label}-${index}`}>
                      <Ellipse cx={cx} cy={cy} rx={rx} ry={ry} fill="none" stroke="#fff" strokeWidth={lineWidth * 1.8} />
                      <Ellipse cx={cx} cy={cy} rx={rx} ry={ry} fill="none" stroke={color} strokeWidth={lineWidth} />
                      {labels.length > 1 && !activeLabel && !compact ? (
                        <>
                          <Circle cx={cx - rx * 0.7} cy={cy - ry * 0.7} r={12} fill={color} stroke="#fff" strokeWidth={2} />
                          <SvgText x={cx - rx * 0.7} y={cy - ry * 0.7 + 5} fontSize={14} fontWeight="800" fill="#fff" textAnchor="middle">{number}</SvgText>
                        </>
                      ) : null}
                    </React.Fragment>
                  );
                })}
              </Svg>
            </Animated.View>
          </Animated.View>
        ) : null}
        {onReplay && !compact ? (
          <Pressable accessibilityRole="button" accessibilityLabel={`Xem lại ${term}`} onPress={onReplay} style={styles.replay}>
            <Ionicons name="refresh" size={22} color={palette.violetDeep} accessible={false} />
          </Pressable>
        ) : null}
      </View>
      {compact ? null : <PartChips marks={marks} activeLabel={activeLabel} />}
    </View>
  );
}

const styles = StyleSheet.create({
  frame: { width: '100%', overflow: 'hidden', borderRadius: radius.m, backgroundColor: palette.lavender },
  replay: {
    position: 'absolute', right: 8, bottom: 8, width: 44, height: 44, borderRadius: radius.full,
    backgroundColor: 'rgba(255,255,255,0.92)', alignItems: 'center', justifyContent: 'center',
  },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  chip: {
    flexDirection: 'row', alignItems: 'center', gap: 8, paddingVertical: 6, paddingLeft: 6, paddingRight: 14,
    borderRadius: 999, backgroundColor: '#FFF6E6',
  },
  chipDim: { opacity: 0.35 },
  badge: { width: 28, height: 28, borderRadius: 999, alignItems: 'center', justifyContent: 'center' },
  badgeText: { color: '#fff', fontSize: 14, fontWeight: '800' },
  chipLabel: { color: palette.ink, fontSize: 18, fontWeight: '800' },
});
