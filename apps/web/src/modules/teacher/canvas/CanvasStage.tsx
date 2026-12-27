import type Konva from "konva";
import { Component, memo, useEffect, useLayoutEffect, useRef, type MutableRefObject, type ReactNode } from "react";
import { Arrow, Ellipse, Group, Image as KImage, Layer, Line, Rect, RegularPolygon, Stage, Star, Text, Shape } from "react-konva";
import { FONT_STACK, effectColor, fontSpecs, konvaTextProps } from "./canvasFonts";
import { useFontsReady } from "./useFontsReady";
import { STAGE_H, STAGE_W } from "./canvasTypes";
import type { CanvasBlock, CanvasElement, CanvasImage, CanvasShape, CanvasText, CanvasVideo, CanvasWidget } from "./canvasTypes";
import { useCanvasImage } from "./useCanvasImage";

export interface WidgetBox { x: number; y: number; w: number; h: number; scale: number }

export interface CanvasStageProps {
  canvas: CanvasBlock;
  occurrenceId: string;
  width: number;
  selectedId?: string;
  children?: ReactNode;
  /** Draws WIDGET and VIDEO elements as HTML above the stage (a video plays in an iframe). Without it both get a Konva tile. */
  renderWidget?: (el: CanvasWidget | CanvasVideo, box: WidgetBox) => ReactNode;
  /** Filled with each drawn element group by id, so the editor can move groups during a drag without a re-render. */
  nodeRefs?: MutableRefObject<Record<string, Konva.Group | null>>;
  /** Called with the Konva stage once it is mounted (used to take a snapshot). */
  onStage?: (stage: Konva.Stage | null) => void;
  /**
   * Task 25: the part of the scaled slide the canvases cover, in px of the slide box (default: all of it). At high zoom
   * only the visible part (plus a margin) is drawn; the stage is shifted so stage units stay the same everywhere.
   */
  area?: { left: number; top: number; width: number; height: number };
  /** Not drawn for now: the element being cropped is shown by the crop overlay. */
  hiddenId?: string;
}

type Overlay = CanvasWidget | CanvasVideo;
const isOverlay = (el: CanvasElement): el is Overlay => el.type === "WIDGET" || el.type === "VIDEO";

const num = (value: unknown, fallback: number) => (typeof value === "number" && Number.isFinite(value) ? value : fallback);

/** Keeps one bad widget from taking the whole stage down. */
class WidgetBoundary extends Component<{ children?: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  componentDidCatch() { /* shown as a grey tile */ }
  render() {
    if (!this.state.failed) return this.props.children;
    return <div role="note" style={{ width: "100%", height: "100%", background: "#E5E7EB", color: "#6B7280", display: "flex", alignItems: "center", justifyContent: "center", textAlign: "center", fontSize: 14 }}>Không hiển thị được công cụ này</div>;
  }
}

/** Calls renderWidget inside the boundary so a throw is caught there. */
function WidgetSlot({ render, el, box }: { render: NonNullable<CanvasStageProps["renderWidget"]>; el: Overlay; box: WidgetBox }) {
  return <>{render(el, box)}</>;
}

/** Keep NaN/undefined geometry away from konva. */
function safe(el: CanvasElement): CanvasElement {
  return { ...el, x: num(el.x, 0), y: num(el.y, 0), w: Math.max(1, num(el.w, 1)), h: Math.max(1, num(el.h, 1)), rotation: num(el.rotation, 0) };
}

const fillOf = (value: string) => (value === "none" ? undefined : value);

function ShapeNode({ el }: { el: CanvasShape }) {
  const stroke = fillOf(el.stroke);
  // Fill + stroke would otherwise be drawn twice through an offscreen buffer (Konva perfectDraw).
  const common = { fill: fillOf(el.fill), stroke, strokeWidth: stroke ? el.stroke_width : 0, perfectDrawEnabled: false };
  const { w, h } = el;
  switch (el.shape) {
    case "ELLIPSE": return <Ellipse x={w / 2} y={h / 2} radiusX={w / 2} radiusY={h / 2} {...common} />;
    case "TRIANGLE": return <Line points={[w / 2, 0, w, h, 0, h]} closed {...common} />;
    case "STAR": return <Star x={w / 2} y={h / 2} numPoints={5} innerRadius={Math.min(w, h) / 4} outerRadius={Math.min(w, h) / 2} {...common} />;
    case "LINE": return <Line points={[0, h / 2, w, h / 2]} stroke={stroke ?? fillOf(el.fill)} strokeWidth={el.stroke_width || 2} lineCap="round" perfectDrawEnabled={false} />;
    case "ARROW": return <Arrow points={[0, h / 2, w, h / 2]} stroke={stroke ?? fillOf(el.fill)} fill={stroke ?? fillOf(el.fill)} strokeWidth={el.stroke_width || 2} pointerLength={Math.max(10, el.stroke_width * 3)} pointerWidth={Math.max(10, el.stroke_width * 3)} perfectDrawEnabled={false} />;
    default: return <Rect width={w} height={h} cornerRadius={el.radius} {...common} />;
  }
}

function TextNode({ el }: { el: CanvasText }) {
  const props = konvaTextProps(el);
  const ref = useRef<Konva.Text | null>(null);
  useLayoutEffect(() => { if (ref.current?.getAttr) updateTextWrap(ref.current); }, [props.text, el.w, el.h, props.fontFamily, props.fontSize, props.fontStyle, props.lineHeight, props.letterSpacing]);
  const decoration = [el.underline ? "underline" : "", el.strike ? "line-through" : ""].filter(Boolean).join(" ");
  const shadow = el.effect === "SHADOW" ? { shadowColor: effectColor(el), shadowBlur: 8, shadowOffsetY: 4 } : null;
  return <>
    {/* Behind each line as it really wraps: read from the text node at draw time. */}
    {el.effect === "HIGHLIGHT" && <Shape listening={false} sceneFunc={(context: Konva.Context) => {
      const height = props.fontSize * props.lineHeight;
      context.setAttr("fillStyle", effectColor(el));
      ref.current?.textArr.forEach((line, i) => {
        const x = el.align === "center" ? (el.w - line.width) / 2 : el.align === "right" ? el.w - line.width : 0;
        if (line.width) context.fillRect(x, i * height, line.width, height);
      });
    }} />}
    <Text ref={ref} {...props} width={el.w} height={el.h} align={el.align} fill={el.color} wrap="word" textDecoration={decoration} {...shadow} />
  </>;
}

function ImageNode({ el, occurrenceId }: { el: CanvasImage; occurrenceId: string }) {
  const image = useCanvasImage(el, occurrenceId);
  const half = Math.min(el.w, el.h) / 2;
  const radius = Math.min(el.radius ?? 0, half);
  if (!image) return <Rect width={el.w} height={el.h} fill="#E5E7EB" cornerRadius={radius} />;
  // As on the phone: the border lies inside the box and the picture fills what is left.
  const border = el.stroke && el.stroke !== "none" ? Math.min(el.stroke_width ?? 0, half) : 0;
  const w = el.w - 2 * border;
  const h = el.h - 2 * border;
  const size = image as { naturalWidth?: number; naturalHeight?: number; width: number; height: number };
  const sw = size.naturalWidth || size.width;
  const sh = size.naturalHeight || size.height;
  // The crop is a part of the source picture, so a flip mirrors the part that is kept.
  const crop = el.crop ? { x: el.crop.x * sw, y: el.crop.y * sh, width: el.crop.w * sw, height: el.crop.h * sh } : undefined;
  return <>
    <KImage image={image} x={border + (el.flip_x ? w : 0)} y={border + (el.flip_y ? h : 0)} scaleX={el.flip_x ? -1 : 1} scaleY={el.flip_y ? -1 : 1}
      width={w} height={h} crop={crop} cornerRadius={Math.max(0, radius - border)} />
    {border > 0 && <Rect x={border / 2} y={border / 2} width={el.w - border} height={el.h - border} stroke={el.stroke} strokeWidth={border} cornerRadius={Math.max(0, radius - border / 2)} listening={false} />}
  </>;
}

function videoProvider(url: string): string {
  return /vimeo\./i.test(url) ? "Vimeo" : "YouTube";
}

function VideoNode({ el }: { el: CanvasVideo }) {
  const size = Math.min(el.w, el.h) * 0.3;
  return (
    <>
      <Rect width={el.w} height={el.h} fill="#111827" cornerRadius={8} />
      <RegularPolygon x={el.w / 2} y={el.h / 2} sides={3} radius={size} rotation={90} fill="#FFFFFF" />
      <Text text={el.asset_ref ? "Video tải lên" : videoProvider(el.url ?? "")} x={0} y={el.h - 36} width={el.w} align="center" fontSize={20} fontFamily={FONT_STACK.SANS} fill="#D1D5DB" />
    </>
  );
}

/** The first lines a question or new-word widget shows; empty when the data is not what a renderer reads. */
function widgetLines(block: CanvasWidget["block"]): string[] {
  const items: unknown = block.type === "QUESTIONS" || block.type === "VOCAB" ? block.items : null;
  if (!Array.isArray(items)) return [];
  return items.slice(0, 4).map((item: { text?: unknown; term?: unknown; plain?: unknown } | null) => (
    block.type === "VOCAB" ? [item?.term, item?.plain].filter((part) => typeof part === "string" && part).join(": ") : typeof item?.text === "string" ? item.text : ""
  )).filter(Boolean);
}

/** A still picture of a widget for the thumbnails (the editor and the slideshow draw the live one). */
function WidgetPlaceholder({ el }: { el: CanvasWidget }) {
  const { block, w, h } = el;
  const side = Math.min(w, h);
  const [ox, oy] = [(w - side) / 2, (h - side) / 2];
  const strokes = block.type === "DRAW_STEPS" && Array.isArray(block.steps)
    ? block.steps.flatMap((step) => (Array.isArray(step?.strokes) ? step.strokes : [])).filter(Array.isArray) : [];
  const paper = <Rect width={w} height={h} fill="#FFFDF8" stroke="#C7D2E5" strokeWidth={2} cornerRadius={8} perfectDrawEnabled={false} />;
  if (strokes.length) {
    return (
      <>
        {paper}
        {strokes.map((stroke, index) => (
          <Line key={index} points={stroke.flatMap((point) => [ox + (point[0] * side) / 100, oy + (point[1] * side) / 100])}
            stroke="#3B3B3B" strokeWidth={Math.max(2, side / 60)} lineCap="round" lineJoin="round" listening={false} perfectDrawEnabled={false} />
        ))}
      </>
    );
  }
  const words = widgetLines(block);
  if (words.length) {
    return (
      <>
        {paper}
        {words.map((line, index) => <Text key={index} text={line} x={24} y={24 + index * 48} width={w - 48} height={36} ellipsis wrap="none" fontSize={28} fontFamily={FONT_STACK.SANS} fill="#1F2937" />)}
      </>
    );
  }
  if (block.type === "CLIP") {
    const r = side / 5;
    return (
      <>
        {paper}
        <Line closed points={[w / 2 - r / 2, h / 2 - r, w / 2 + r, h / 2, w / 2 - r / 2, h / 2 + r]} fill="#6B7280" listening={false} />
      </>
    );
  }
  return (
    <>
      <Rect width={el.w} height={el.h} fill="#F3F4F6" stroke="#9CA3AF" strokeWidth={2} dash={[10, 6]} cornerRadius={8} perfectDrawEnabled={false} />
      <Text text="Công cụ học" width={el.w} y={el.h / 2 - 12} align="center" fontSize={24} fontFamily={FONT_STACK.SANS} fill="#6B7280" />
    </>
  );
}

function Body({ el, occurrenceId }: { el: CanvasElement; occurrenceId: string }) {
  switch (el.type) {
    case "TEXT": return <TextNode el={el} />;
    case "SHAPE": return <ShapeNode el={el} />;
    case "IMAGE": return <ImageNode el={el} occurrenceId={occurrenceId} />;
    case "VIDEO": return <VideoNode el={el} />;
    default: return <WidgetPlaceholder el={el} />;
  }
}

interface WrappableText {
  getAttr(name: "height"): unknown;
  height(): number;
  height(value: number | "auto"): unknown;
  wrap(value: "word" | "char"): unknown;
}

/** Retain the old wrapping for saved boxes that fitted by character but would lose a line by word. */
export function updateTextWrap(node: WrappableText) {
  const boxHeight = node.getAttr("height");
  if (typeof boxHeight !== "number") return;
  node.height("auto");
  try {
    node.wrap("word");
    if (node.height() > boxHeight) {
      node.wrap("char");
      if (node.height() > boxHeight) node.wrap("word");
    }
  } finally {
    node.height(boxHeight);
  }
}

export interface RedrawableStage {
  find?: (selector: string) => ArrayLike<Partial<WrappableText> & { _setTextData?: () => void }>;
  batchDraw: () => void;
}

/** Re-measures text (wrapping used the fallback face) and repaints, without touching the node tree. */
export function redrawStage(stage: RedrawableStage | null | undefined): void {
  if (!stage) return;
  try {
    for (const node of Array.from(stage.find?.("Text") ?? [])) {
      if (node.getAttr && node.height && node.wrap) updateTextWrap(node as WrappableText);
      else node._setTextData?.();
    }
  } catch { /* repaint anyway */ }
  stage.batchDraw();
}

interface ElementNodeProps { el: CanvasElement; occurrenceId: string; selected: boolean; nodeRefs?: CanvasStageProps["nodeRefs"] }

/** One drawn element. Memoised on the element object, so a commit re-renders only the elements it replaced. */
const ElementNode = memo(function ElementNode({ el: raw, occurrenceId, selected, nodeRefs }: ElementNodeProps) {
  const el = safe(raw);
  return (
    <Group
      id={el.id}
      ref={nodeRefs ? (node: Konva.Group | null) => { nodeRefs.current[el.id] = node; } : undefined}
      name={selected ? "selected" : undefined}
      x={el.x + el.w / 2}
      y={el.y + el.h / 2}
      offsetX={el.w / 2}
      offsetY={el.h / 2}
      width={el.w}
      height={el.h}
      opacity={el.opacity ?? 1}
      rotation={el.rotation}
    >
      <Body el={el} occurrenceId={occurrenceId} />
    </Group>
  );
});

/**
 * Drawing of a canvas slide. Rotation turns about the element's centre. Read-only: one layer that does not listen.
 * With editor children (the overlay layer): a static background layer and a content layer, neither listening (the
 * editor's hit rectangles take every pointer event), then the overlay: at most 3 layers.
 */
export function CanvasStage({ canvas, occurrenceId, width, selectedId, children, renderWidget, nodeRefs, onStage, area, hiddenId }: CanvasStageProps) {
  const fontsReady = useFontsReady(fontSpecs(canvas.elements));
  const stageRef = useRef<Konva.Stage | null>(null);
  useEffect(() => { if (fontsReady > 0) redrawStage(stageRef.current as unknown as RedrawableStage | null); }, [fontsReady]);
  const onStageRef = useRef(onStage);
  onStageRef.current = onStage;
  useLayoutEffect(() => {
    onStageRef.current?.(stageRef.current);
    return () => onStageRef.current?.(null);
  }, []);
  const scale = width / STAGE_W;
  const height = (width * STAGE_H) / STAGE_W;
  const all = (canvas.elements ?? []).map(safe);
  const raw = canvas.elements ?? [];
  const drawn = renderWidget ? raw.filter((el) => !isOverlay(el)) : raw;
  // Widget and video overlays are HTML above the Konva stage, regardless of array order (by design).
  const widgets = renderWidget ? all.filter(isOverlay) : [];
  const background = <Rect x={0} y={0} width={STAGE_W} height={STAGE_H} fill={canvas.background} listening={false} />;
  const content = drawn.filter((el) => el.id !== hiddenId).map((el) => <ElementNode key={el.id} el={el} occurrenceId={occurrenceId} selected={el.id === selectedId} nodeRefs={nodeRefs} />);
  return (
    // The portal turns font synthesis off and the Konva canvas inherits it, which leaves italic upright for fonts with
    // no italic face.
    <div style={{ position: "relative", width, height, overflow: "hidden", fontSynthesis: "style weight" }}>
      <Stage
        ref={stageRef}
        width={area ? area.width : width}
        height={area ? area.height : height}
        x={area ? -area.left : 0}
        y={area ? -area.top : 0}
        scaleX={scale}
        scaleY={scale}
        style={area ? { position: "absolute", left: area.left, top: area.top } : undefined}
      >
        {children ? (
          <>
            <Layer listening={false}>{background}</Layer>
            <Layer listening={false}>{content}</Layer>
            {children}
          </>
        ) : (
          <Layer listening={false}>{background}{content}</Layer>
        )}
      </Stage>
      {widgets.map((el) => (
        <div
          key={el.id}
          data-widget={el.id}
          style={{ position: "absolute", left: el.x * scale, top: el.y * scale, width: el.w * scale, height: el.h * scale, transform: `rotate(${el.rotation}deg)`, overflow: "hidden", opacity: el.opacity ?? 1 }}
        >
          <WidgetBoundary><WidgetSlot render={renderWidget!} el={el} box={{ x: el.x * scale, y: el.y * scale, w: el.w * scale, h: el.h * scale, scale }} /></WidgetBoundary>
        </div>
      ))}
    </div>
  );
}
