/**
 * The arithmetic of cropping a picture. Everything is in the element's own unrotated units, with (0, 0) at the top left
 * of its box, as the picture is seen (a flip is already applied). Pure.
 */
import { MIN_CROP, type CanvasCrop, type CanvasImage } from "./canvasTypes";

export interface Area { x: number; y: number; w: number; h: number }
/** `pic`: where the whole picture lies. `frame`: the part that will be kept. */
export interface CropState { pic: Area; frame: Area }
export type CropHandle = "n" | "ne" | "e" | "se" | "s" | "sw" | "w" | "nw";

/** No smaller than the smallest element the editor keeps. */
const MIN_SIDE = 8;
const WHOLE: CanvasCrop = { x: 0, y: 0, w: 1, h: 1 };
const clamp = (n: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, n));
const round = (n: number) => Math.round(n * 1e6) / 1e6;

export function startCrop(el: CanvasImage): CropState {
  const c = el.crop ?? WHOLE;
  const w = el.w / c.w;
  const h = el.h / c.h;
  return {
    // "|| 0": no negative zero.
    pic: { x: -(el.flip_x ? 1 - c.x - c.w : c.x) * w || 0, y: -(el.flip_y ? 1 - c.y - c.h : c.y) * h || 0, w, h },
    frame: { x: 0, y: 0, w: el.w, h: el.h },
  };
}

/** The picture slides under the frame, which it always covers. */
export function movePicture({ pic, frame }: CropState, dx: number, dy: number): CropState {
  return {
    frame,
    pic: { ...pic, x: clamp(pic.x + dx, frame.x + frame.w - pic.w, frame.x), y: clamp(pic.y + dy, frame.y + frame.h - pic.h, frame.y) },
  };
}

export function dragHandle({ pic, frame }: CropState, handle: CropHandle, dx: number, dy: number): CropState {
  const minW = Math.max(MIN_SIDE, MIN_CROP * pic.w);
  const minH = Math.max(MIN_SIDE, MIN_CROP * pic.h);
  let { x: left, y: top } = frame;
  let right = left + frame.w;
  let bottom = top + frame.h;
  if (handle.includes("w")) left = clamp(left + dx, pic.x, right - minW);
  if (handle.includes("e")) right = clamp(right + dx, left + minW, pic.x + pic.w);
  if (handle.includes("n")) top = clamp(top + dy, pic.y, bottom - minH);
  if (handle.includes("s")) bottom = clamp(bottom + dy, top + minH, pic.y + pic.h);
  return { pic, frame: { x: left, y: top, w: right - left, h: bottom - top } };
}

/** One side of the crop as fractions of the source, in range; a mirrored picture counts from the other end. */
function side(start: number, size: number, flipped: boolean | undefined): [number, number] {
  const from = clamp(flipped ? 1 - start - size : start, 0, 1 - MIN_CROP);
  const x = round(from);
  return [x, round(clamp(size, MIN_CROP, 1 - x))];
}

/** The element's new box and crop: what is inside the frame stays exactly where it is on the slide. */
export function applyCrop(el: CanvasImage, { pic, frame }: CropState): Pick<CanvasImage, "x" | "y" | "w" | "h" | "crop"> {
  const [x, w] = side((frame.x - pic.x) / pic.w, frame.w / pic.w, el.flip_x);
  const [y, h] = side((frame.y - pic.y) / pic.h, frame.h / pic.h, el.flip_y);
  // The box turns about its centre, so the frame's centre is carried round the old one.
  const dx = frame.x + frame.w / 2 - el.w / 2;
  const dy = frame.y + frame.h / 2 - el.h / 2;
  const angle = (el.rotation * Math.PI) / 180;
  const cx = el.x + el.w / 2 + dx * Math.cos(angle) - dy * Math.sin(angle);
  const cy = el.y + el.h / 2 + dx * Math.sin(angle) + dy * Math.cos(angle);
  return {
    x: round(cx - frame.w / 2), y: round(cy - frame.h / 2), w: round(frame.w), h: round(frame.h),
    crop: w > 1 - 1e-4 && h > 1 - 1e-4 ? undefined : { x, y, w, h },
  };
}

/** "Bỏ cắt": the whole picture again, at the scale it is shown at. */
export function uncrop(el: CanvasImage) {
  const { pic } = startCrop(el);
  return applyCrop(el, { pic, frame: pic });
}
