import "./editor-chrome.css";
import { useEffect, useLayoutEffect, useRef, type CSSProperties, type KeyboardEvent, type PointerEvent as ReactPointerEvent } from "react";
import { dragHandle, movePicture, type Area, type CropHandle, type CropState } from "./cropGeometry";
import type { CanvasImage } from "./canvasTypes";
import type { CanvasPicture } from "./useCanvasImage";
import { shortcutId } from "./shortcutMap";

const HANDLES: { id: CropHandle; label: string; x: number; y: number }[] = [
  { id: "nw", label: "trên trái", x: 0, y: 0 }, { id: "n", label: "trên", x: 0.5, y: 0 }, { id: "ne", label: "trên phải", x: 1, y: 0 },
  { id: "e", label: "phải", x: 1, y: 0.5 }, { id: "se", label: "dưới phải", x: 1, y: 1 }, { id: "s", label: "dưới", x: 0.5, y: 1 },
  { id: "sw", label: "dưới trái", x: 0, y: 1 }, { id: "w", label: "trái", x: 0, y: 0.5 },
];
const ARROWS: Record<string, [number, number]> = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };

/** The picture painted into a canvas, so both an <img> and a resized bitmap can be shown. */
function Painted({ image, style }: { image: CanvasPicture; style: CSSProperties }) {
  const ref = useRef<HTMLCanvasElement>(null);
  const size = image as { naturalWidth?: number; naturalHeight?: number; width: number; height: number };
  const w = size.naturalWidth || size.width;
  const h = size.naturalHeight || size.height;
  useLayoutEffect(() => { ref.current?.getContext("2d")?.drawImage(image, 0, 0, w, h); }, [image, w, h]);
  return <canvas ref={ref} width={w} height={h} style={style} aria-hidden="true" />;
}

/**
 * Crop mode over the slide: the whole picture dimmed, the kept part bright inside a frame with eight handles. Dragging
 * inside the frame slides the picture. Enter or a press outside applies, Escape cancels.
 */
export function CropOverlay({ element, image, scale, state, onChange, onApply, onCancel }: {
  element: CanvasImage;
  image: CanvasPicture;
  /** Stage pixel width / 1280. */
  scale: number;
  state: CropState;
  onChange: (state: CropState) => void;
  onApply: () => void;
  onCancel: () => void;
}) {
  const root = useRef<HTMLDivElement>(null);
  const drag = useRef<{ handle: CropHandle | "move"; x: number; y: number; from: CropState } | null>(null);
  const apply = useRef(onApply);
  apply.current = onApply;
  /** The frame before each drag or arrow step, for Ctrl+Z while cropping. */
  const past = useRef<CropState[]>([]);
  const undo = useRef(() => {});
  undo.current = () => {
    const before = past.current.pop();
    if (before) onChange(before);
    else onCancel();
  };

  useEffect(() => {
    root.current?.focus({ preventScroll: true });
    // Anywhere but the picture and the crop buttons finishes the crop.
    const outside = (event: Event) => {
      const target = event.target as Element;
      if (!root.current?.contains(target) && !target.closest?.("[data-crop-ui]")) apply.current();
    };
    // Caught first, wherever the focus is: in crop mode Ctrl+Z never undoes the slide.
    const keys = (event: globalThis.KeyboardEvent) => {
      if (shortcutId(event) !== "undo") return;
      event.preventDefault();
      event.stopImmediatePropagation();
      undo.current();
    };
    document.addEventListener("pointerdown", outside, true);
    window.addEventListener("keydown", keys, true);
    return () => { document.removeEventListener("pointerdown", outside, true); window.removeEventListener("keydown", keys, true); };
  }, []);

  const radians = (element.rotation * Math.PI) / 180;
  /** A movement on screen, in the element's own units. */
  const local = (dx: number, dy: number): [number, number] => [
    (dx * Math.cos(radians) + dy * Math.sin(radians)) / scale,
    (dy * Math.cos(radians) - dx * Math.sin(radians)) / scale,
  ];
  const change = (from: CropState, handle: CropHandle | "move", dx: number, dy: number) =>
    onChange(handle === "move" ? movePicture(from, dx, dy) : dragHandle(from, handle, dx, dy));
  /** One entry per gesture: pushed by its first movement. */
  const remember = (from: CropState) => { if (past.current.at(-1) !== from) past.current.push(from); };
  const start = (handle: CropHandle | "move") => (event: ReactPointerEvent) => {
    event.preventDefault();
    event.stopPropagation();
    (event.currentTarget as Element).setPointerCapture?.(event.pointerId);
    drag.current = { handle, x: event.clientX, y: event.clientY, from: state };
  };
  const move = (event: ReactPointerEvent) => {
    const d = drag.current;
    if (!d || (event.clientX === d.x && event.clientY === d.y)) return;
    remember(d.from);
    change(d.from, d.handle, ...local(event.clientX - d.x, event.clientY - d.y));
  };
  const keys = (event: KeyboardEvent<HTMLDivElement>) => {
    // Nothing typed here reaches the slide: Delete must not remove the picture being cropped.
    event.stopPropagation();
    if (event.key === "Enter") { event.preventDefault(); onApply(); return; }
    if (event.key === "Escape") { event.preventDefault(); onCancel(); return; }
    const arrow = ARROWS[event.key];
    if (!arrow) return;
    event.preventDefault();
    const step = event.shiftKey ? 10 : 1;
    const handle = (event.target as HTMLElement).dataset.handle as CropHandle | undefined;
    remember(state);
    change(state, handle ?? "move", arrow[0] * step, arrow[1] * step);
  };

  const { pic, frame } = state;
  const px = (area: Area): CSSProperties => ({ position: "absolute", left: area.x * scale, top: area.y * scale, width: area.w * scale, height: area.h * scale });
  const mirrored: CSSProperties = { transform: `scale(${element.flip_x ? -1 : 1}, ${element.flip_y ? -1 : 1})` };
  return (
    // Laid on the element's box and turned about its centre, like the drawn picture.
    <div ref={root} data-testid="editor-crop" className="ed-root ed-crop" role="group" aria-label="Cắt ảnh" tabIndex={-1} onKeyDown={keys}
      onPointerMove={move} onPointerUp={() => { drag.current = null; }} onPointerCancel={() => { drag.current = null; }}
      style={{ ...px({ x: element.x, y: element.y, w: element.w, h: element.h }), transform: `rotate(${element.rotation}deg)` }}>
      <div className="ed-crop__whole" style={px(pic)} onPointerDown={start("move")}>
        <Painted image={image} style={{ width: "100%", height: "100%", ...mirrored }} />
      </div>
      <div className="ed-crop__frame" data-testid="editor-crop-frame" style={px(frame)} onPointerDown={start("move")}>
        <div className="ed-crop__kept">
          <Painted image={image} style={{ ...px({ ...pic, x: pic.x - frame.x, y: pic.y - frame.y }), maxWidth: "none", ...mirrored }} />
        </div>
        {HANDLES.map((h) => (
          <button key={h.id} type="button" className="ed-crop__handle" data-handle={h.id} aria-label={`Tay nắm ${h.label}`}
            style={{ left: `${h.x * 100}%`, top: `${h.y * 100}%` }} onPointerDown={start(h.id)} />
        ))}
      </div>
    </div>
  );
}
