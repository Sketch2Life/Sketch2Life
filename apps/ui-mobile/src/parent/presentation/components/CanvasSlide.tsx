import React, { useEffect, useRef, useState } from 'react';
import { Image, Linking, Modal, Platform, StyleSheet, Text, TouchableOpacity, useWindowDimensions, View } from 'react-native';
import Svg, { Ellipse, Line, Polygon, Rect } from 'react-native-svg';
import {
  arrowHead, canvasFontFamily, elementFrame, fitCanvas, landscapeSize, readableElements, safeVideoUrl, scaledInnerBox, starPoints,
} from '../../domain/canvasLayout';
import type { CanvasBlock, CanvasElement, CanvasImage, CanvasShape, CanvasText, CanvasVideo, CanvasWidget, CanvasWidgetBlock } from '../../domain/lessonBlocks';
import { SecondaryButton, palette, radius, textSize } from './ui';

type Source = { uri: string; headers: Record<string, string> };
type Tone = { accent: string; tint: string };
type Fit = { scale: number; offsetX: number; offsetY: number };
type Drawing = { photoSource: (photoId: string) => Promise<Source>; tone: Tone; renderWidget?: (block: CanvasWidgetBlock) => React.ReactNode };

/** Same number as the web editor's CANVAS_LINE_HEIGHT (apps/web canvasFonts.ts). */
export const CANVAS_LINE_HEIGHT = 1.25;

/** FEAT-121 options of a text; an option that is not set adds nothing to the style. */
function textExtras(el: CanvasText, scale: number) {
  const line = [el.underline ? 'underline' : null, el.strike ? 'line-through' : null].filter(Boolean).join(' ') as 'underline' | 'line-through' | 'underline line-through' | '';
  return {
    ...(line ? { textDecorationLine: line } : null),
    ...(el.letter_spacing ? { letterSpacing: el.letter_spacing * scale } : null),
    ...(el.effect === 'SHADOW' ? { textShadowColor: el.effect_color ?? '#000000', textShadowOffset: { width: 0, height: 4 * scale }, textShadowRadius: 8 * scale } : null),
    ...(el.effect === 'HIGHLIGHT' ? { backgroundColor: el.effect_color ?? '#FEF08A' } : null),
  };
}

function TextItem({ el, scale }: { el: CanvasText; scale: number }): React.JSX.Element {
  const fontSize = Math.max(1, el.font_size * scale);
  return (
    <Text
      allowFontScaling={false}
      style={{
        fontSize, lineHeight: fontSize * (el.line_height ?? CANVAS_LINE_HEIGHT), color: el.color, textAlign: el.align,
        fontWeight: el.bold ? '700' : '400', fontStyle: el.italic ? 'italic' : 'normal', fontFamily: canvasFontFamily(el.font, Platform.OS),
        ...textExtras(el, scale),
      }}
    >{el.uppercase ? el.text.toLocaleUpperCase('vi') : el.text}</Text>
  );
}

function ShapeItem({ el, width, height }: { el: CanvasShape; width: number; height: number }): React.JSX.Element {
  const { w, h } = { w: Math.max(1, el.w), h: Math.max(1, el.h) };
  const stroke = el.stroke === 'none' ? undefined : el.stroke;
  const strokeWidth = stroke ? Math.max(0, el.stroke_width) : 0;
  const paint = { fill: el.fill, stroke, strokeWidth };
  // Line and arrow have no area: they take the fill colour when the stroke is none, and a 2 unit line when the width is 0.
  const lineColor = stroke ?? (el.fill === 'none' ? undefined : el.fill);
  const lineWidth = el.stroke_width || 2;
  let body: React.ReactNode;
  switch (el.shape) {
    case 'RECT': { const corner = Math.min(Math.max(0, el.radius), Math.min(w, h) / 2); body = <Rect x={0} y={0} width={w} height={h} rx={corner} ry={corner} {...paint} />; break; }
    case 'ELLIPSE': body = <Ellipse cx={w / 2} cy={h / 2} rx={w / 2} ry={h / 2} {...paint} />; break;
    case 'TRIANGLE': body = <Polygon points={`${w / 2},0 ${w},${h} 0,${h}`} strokeLinejoin="round" {...paint} />; break;
    case 'STAR': body = <Polygon points={starPoints(w, h)} strokeLinejoin="round" {...paint} />; break;
    case 'LINE': body = <Line x1={0} y1={h / 2} x2={w} y2={h / 2} stroke={lineColor} strokeWidth={lineWidth} strokeLinecap="round" />; break;
    default: body = (
      <>
        <Line x1={0} y1={h / 2} x2={w} y2={h / 2} stroke={lineColor} strokeWidth={lineWidth} />
        <Polygon points={arrowHead(w, h, lineWidth)} fill={lineColor ?? 'none'} stroke={lineColor} strokeWidth={lineWidth} strokeLinejoin="round" />
      </>
    );
  }
  // The view box is in stage units, so the stroke width scales with the card; strokes may reach past the box edge.
  return <Svg width={width} height={height} viewBox={`0 0 ${w} ${h}`} style={styles.visible}>{body}</Svg>;
}

/** Teacher uploads cannot be served to a parent yet: a neutral tile stands in. */
function ImageTile({ tone, text }: { tone: Tone; text: string }): React.JSX.Element {
  return (
    <View style={[styles.tile, { backgroundColor: tone.tint, borderColor: tone.accent }]}>
      <Text allowFontScaling={false} numberOfLines={2} style={[styles.tileText, { color: tone.accent }]}>{text}</Text>
    </View>
  );
}

type Crop = NonNullable<CanvasImage['crop']>;

function GuidePhoto({ photoId, alt, photoSource, tone, crop }: { photoId: string; alt: string; photoSource: Drawing['photoSource']; tone: Tone; crop?: Crop }): React.JSX.Element {
  const [source, setSource] = useState<Source | null>(null);
  const [failed, setFailed] = useState(false);
  const load = useRef(photoSource);
  load.current = photoSource;
  useEffect(() => {
    let live = true;
    setSource(null); setFailed(false);
    load.current(photoId).then((value) => { if (live) setSource(value); }).catch(() => { if (live) setFailed(true); });
    return () => { live = false; };
  }, [photoId]);
  if (!source) return <ImageTile tone={tone} text={failed ? 'Chưa tải được ảnh' : 'Đang tải ảnh…'} />;
  if (!crop) return <Image source={source} style={styles.fill} resizeMode="contain" accessibilityLabel={alt} accessible={alt.length > 0} />;
  // The box shows the cropped part: the whole picture is drawn larger and shifted, and the box clips it.
  const whole = {
    position: 'absolute' as const, width: `${100 / crop.w}%` as const, height: `${100 / crop.h}%` as const,
    left: `${(-100 * crop.x) / crop.w}%` as const, top: `${(-100 * crop.y) / crop.h}%` as const,
  };
  return <View style={[styles.fill, styles.cropBox]}><Image source={source} style={whole} resizeMode="stretch" accessibilityLabel={alt} accessible={alt.length > 0} /></View>;
}

function ImageItem({ el, draw, scale }: { el: CanvasImage; draw: Drawing; scale: number }): React.JSX.Element {
  const body = typeof el.photo_id === 'string'
    ? <GuidePhoto photoId={el.photo_id} alt={el.alt_text ?? ''} photoSource={draw.photoSource} tone={draw.tone} crop={el.crop} />
    : <ImageTile tone={draw.tone} text="Ảnh của giáo viên" />;
  const border = el.stroke && el.stroke !== 'none' ? (el.stroke_width ?? 0) * scale : 0;
  if (!el.flip_x && !el.flip_y && !el.radius && !border) return body;
  // Only the picture is mirrored; the placeholder tile keeps its words readable.
  const flip = typeof el.photo_id === 'string' && (el.flip_x || el.flip_y) ? [{ scaleX: el.flip_x ? -1 : 1 }, { scaleY: el.flip_y ? -1 : 1 }] : undefined;
  return (
    <View testID={`canvas-picture-${el.id}`} style={[styles.fill, styles.cropBox, el.radius ? { borderRadius: el.radius * scale } : null, border ? { borderWidth: border, borderColor: el.stroke } : null]}>
      <View style={[styles.fill, flip ? { transform: flip } : null]}>{body}</View>
    </View>
  );
}

function VideoItem({ el, tone }: { el: CanvasVideo; tone: Tone }): React.JSX.Element {
  const url = safeVideoUrl(el.url);
  if (!url) return <ImageTile tone={tone} text="Chưa mở được video" />;
  return (
    <TouchableOpacity accessibilityRole="button" accessibilityLabel="Xem video" onPress={() => { void Linking.openURL(url); }} style={[styles.tile, { backgroundColor: tone.accent, borderColor: tone.accent }]}>
      <View style={styles.playIcon}><View style={styles.playTriangle} /></View>
      <Text allowFontScaling={false} style={styles.playLabel}>Xem video</Text>
    </TouchableOpacity>
  );
}

/** A learning widget is laid out at stage size and shrunk about its centre inside a clipped box. */
function WidgetItem({ el, scale, draw }: { el: CanvasWidget; scale: number; draw: Drawing }): React.JSX.Element | null {
  if (!draw.renderWidget) return null;
  const inner = scaledInnerBox(Math.max(1, el.w), Math.max(1, el.h), scale);
  return (
    <View style={styles.clip}>
      <View style={{ position: 'absolute', left: inner.left, top: inner.top, width: inner.width, height: inner.height, transform: [{ scale: inner.scale }] }}>
        {draw.renderWidget(el.block)}
      </View>
    </View>
  );
}

function Item({ el, fit, draw }: { el: CanvasElement; fit: Fit; draw: Drawing }): React.JSX.Element {
  const frame = elementFrame(el, fit);
  // React Native turns a view about its centre, as the web does for the box of an element.
  const style = [
    { position: 'absolute' as const, ...frame, overflow: 'hidden' as const, ...(el.opacity === undefined ? null : { opacity: el.opacity }) },
    el.rotation !== 0 && { transform: [{ rotate: `${el.rotation}deg` }] },
  ];
  let body: React.ReactNode;
  switch (el.type) {
    case 'TEXT': body = <TextItem el={el} scale={fit.scale} />; break;
    case 'SHAPE': body = <ShapeItem el={el} width={frame.width} height={frame.height} />; break;
    case 'IMAGE': body = <ImageItem el={el} draw={draw} scale={fit.scale} />; break;
    case 'VIDEO': body = <VideoItem el={el} tone={draw.tone} />; break;
    default: body = <WidgetItem el={el} scale={fit.scale} draw={draw} />;
  }
  // Shapes may stroke past their box and text grows to its lines (web line height is 1); the card still clips.
  const open = el.type === 'SHAPE' || el.type === 'TEXT';
  return <View testID={`canvas-el-${el.id}`} style={open ? [style, { overflow: 'visible' as const }] : style}>{body}</View>;
}

/** The 16:9 card. With no `width` it fills its parent and measures itself; the turned view gives the width. */
function CanvasCard({ block, width: given, draw }: { block: CanvasBlock; width?: number; draw: Drawing }): React.JSX.Element {
  const [measured, setMeasured] = useState(0);
  const width = given ?? measured;
  const height = (width * 9) / 16;
  const fit = fitCanvas({ w: width, h: height });
  return (
    <View
      testID="canvas-card"
      onLayout={given === undefined ? (event) => setMeasured(Math.floor(event.nativeEvent.layout.width)) : undefined}
      style={[styles.card, given === undefined ? { width: '100%', aspectRatio: 16 / 9 } : { width, height }, { backgroundColor: block.background }]}
    >
      {width > 0 ? readableElements(block).map((el) => <Item key={el.id} el={el} fit={fit} draw={draw} />) : null}
    </View>
  );
}

/** A free-form slide: the canvas drawn scaled to the screen width, or turned sideways to fill the screen. View only. */
export function CanvasSlide({ block, photoSource, tone, renderWidget }: {
  block: CanvasBlock;
  photoSource: Drawing['photoSource'];
  tone: Tone;
  /** How a learning widget is drawn; the block slide passes its own block components. */
  renderWidget?: Drawing['renderWidget'];
}): React.JSX.Element {
  const [turned, setTurned] = useState(false);
  const screen = useWindowDimensions();
  const draw: Drawing = { photoSource, tone, renderWidget };
  const box = landscapeSize(screen);
  return (
    <View style={styles.root}>
      <CanvasCard block={block} draw={draw} />
      <SecondaryButton label="Xoay ngang" onPress={() => setTurned(true)} />
      <Modal visible={turned} animationType="fade" onRequestClose={() => setTurned(false)} supportedOrientations={['portrait', 'landscape']}>
        <View style={styles.modalRoot}>
          {turned ? (
            <View
              testID="canvas-landscape-frame"
              style={[styles.frame, { left: box.frame.left, top: box.frame.top, width: box.frame.width, height: box.frame.height }, box.rotate ? { transform: [{ rotate: `${box.rotate}deg` }] } : null]}
            >
              <CanvasCard block={block} width={box.card.width} draw={draw} />
              <SecondaryButton label="Đóng" onPress={() => setTurned(false)} />
            </View>
          ) : null}
        </View>
      </Modal>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { gap: 10 },
  card: { alignSelf: 'center', overflow: 'hidden', borderRadius: radius.s, borderWidth: 1, borderColor: palette.line },
  visible: { overflow: 'visible' },
  clip: { flex: 1, overflow: 'hidden' },
  fill: { width: '100%', height: '100%' },
  cropBox: { overflow: 'hidden' },
  tile: { flex: 1, alignItems: 'center', justifyContent: 'center', borderWidth: 1, borderRadius: radius.s, padding: 6, gap: 4 },
  tileText: { fontSize: textSize.small, fontWeight: '700', textAlign: 'center' },
  playIcon: { width: 28, height: 28, borderRadius: radius.full, backgroundColor: 'rgba(255,255,255,0.25)', alignItems: 'center', justifyContent: 'center' },
  playTriangle: { marginLeft: 3, width: 0, height: 0, borderTopWidth: 6, borderBottomWidth: 6, borderLeftWidth: 10, borderTopColor: 'transparent', borderBottomColor: 'transparent', borderLeftColor: '#FFFFFF' },
  playLabel: { color: '#FFFFFF', fontSize: textSize.small, fontWeight: '800' },
  modalRoot: { flex: 1, backgroundColor: '#14101E' },
  frame: { position: 'absolute', alignItems: 'center', justifyContent: 'center', gap: 8 },
});
