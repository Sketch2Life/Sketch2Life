import type Konva from "konva";
import { Component, memo, useEffect, useLayoutEffect, useRef, type MutableRefObject, type ReactNode } from "react";
import { Arrow, Ellipse, Group, Image as KImage, Layer, Line, Rect, RegularPolygon, Stage, Star, Text } from "react-konva";
import { CANVAS_LINE_HEIGHT, FONT_STACK } from "./canvasFonts";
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
  const style = `${el.italic ? "italic " : ""}${el.bold ? "bold" : "normal"}`;
  return <Text text={el.text} width={el.w} height={el.h} fontFamily={(FONT_STACK[el.font] ?? FONT_STACK.SANS)} fontSize={el.font_size} fontStyle={style} align={el.align} fill={el.color} lineHeight={CANVAS_LINE_HEIGHT} wrap="char" />;
}

function ImageNode({ el, occurrenceId }: { el: CanvasImage; occurrenceId: string }) {
  const image = useCanvasImage(el, occurrenceId);
  if (!image) return <Rect width={el.w} height={el.h} fill="#E5E7EB" />;
  return <KImage image={image} width={el.w} height={el.h} />;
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
      <Text text={videoProvider(el.url)} x={0} y={el.h - 36} width={el.w} align="center" fontSize={20} fontFamily={FONT_STACK.SANS} fill="#D1D5DB" />
    </>
  );
}

function WidgetPlaceholder({ el }: { el: CanvasWidget }) {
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

export interface RedrawableStage {
  find?: (selector: string) => ArrayLike<{ _setTextData?: () => void }>;
  batchDraw: () => void;
}

/** Re-measures text (wrapping used the fallback face) and repaints, without touching the node tree. */
export function redrawStage(stage: RedrawableStage | null | undefined): void {
  if (!stage) return;
  try { Array.from(stage.find?.("Text") ?? []).forEach((node) => node._setTextData?.()); } catch { /* repaint anyway */ }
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
export function CanvasStage({ canvas, occurrenceId, width, selectedId, children, renderWidget, nodeRefs, onStage, area }: CanvasStageProps) {
  const fontsReady = useFontsReady();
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
  const content = drawn.map((el) => <ElementNode key={el.id} el={el} occurrenceId={occurrenceId} selected={el.id === selectedId} nodeRefs={nodeRefs} />);
  return (
    <div style={{ position: "relative", width, height, overflow: "hidden" }}>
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
          style={{ position: "absolute", left: el.x * scale, top: el.y * scale, width: el.w * scale, height: el.h * scale, transform: `rotate(${el.rotation}deg)`, overflow: "hidden" }}
        >
          <WidgetBoundary><WidgetSlot render={renderWidget!} el={el} box={{ x: el.x * scale, y: el.y * scale, w: el.w * scale, h: el.h * scale, scale }} /></WidgetBoundary>
        </div>
      ))}
    </div>
  );
}
