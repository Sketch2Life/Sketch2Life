import { Component, useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { teacherPresentationApi } from "../../../shared/api/teacherPresentationApi";
import { canvasUploadFile } from "./canvasUploadCache";
import { BlockView } from "../../../shared/slides/SlideBlocksView";
import { parseVideoUrl } from "../../../shared/slides/videoUrl";
import type { CanvasElement, CanvasWidget } from "./canvasTypes";
import type { WidgetBox } from "./CanvasStage";

/** Only ever build the iframe address from a parsed id, never from the raw text. Raw and saved (normalised) urls both parse. */
export function embedUrlOf(raw: unknown): string | null {
  const parsed = typeof raw === "string" ? parseVideoUrl(raw) : null;
  if (!parsed) return null;
  return parsed.provider === "YOUTUBE"
    ? `https://www.youtube-nocookie.com/embed/${parsed.video_id}`
    : `https://player.vimeo.com/video/${parsed.video_id}`;
}

export type DrawLayout = "wide" | "tall" | "small";

/** How a drawing widget arranges itself, from its own box in slide units (never the screen's). */
export function drawLayout(w: number, h: number): DrawLayout {
  if (h >= w * 1.15 && h >= 420) return "tall";
  return w >= 520 && h >= 240 ? "wide" : "small";
}

/** Text size in slide units, so that what a layout shows fits its height without scrolling. */
const drawFont = (layout: DrawLayout, w: number, h: number) => Math.round(
  layout === "wide" ? Math.min(24, h / 13, w / 36) : layout === "tall" ? Math.min(24, w / 14, h / 28) : Math.max(16, Math.min(24, h / 12)));

/** Slide units: a list shrinks from the first to no smaller than the second, then scrolls. */
const LIST_FONT = 24;
const LIST_MIN_FONT = 16;

/** The largest text size at which a list fits its box; looked for again when an answer opens or closes. */
function useFitText() {
  const ref = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const box = ref.current;
    if (!box) return undefined;
    const fit = () => {
      let size = LIST_FONT;
      box.style.fontSize = `${size}px`;
      while (size > LIST_MIN_FONT && box.scrollHeight > box.clientHeight) box.style.fontSize = `${--size}px`;
    };
    fit();
    void document.fonts?.ready.then(fit);
    if (typeof MutationObserver === "undefined") return undefined;
    const observer = new MutationObserver(fit);
    observer.observe(box, { subtree: true, childList: true, characterData: true });
    return () => observer.disconnect();
  });
  return ref;
}

const note: React.CSSProperties = {
  width: "100%", height: "100%", background: "#E5E7EB", color: "#6B7280", display: "flex",
  alignItems: "center", justifyContent: "center", textAlign: "center", fontSize: 14, padding: 8, boxSizing: "border-box",
};

/** Widget payloads are only shallowly validated, so a block with missing nested fields shows a grey tile instead of throwing. */
class BlockBoundary extends Component<{ children?: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  componentDidCatch() { /* shown as a grey tile */ }
  render() {
    return this.state.failed ? <div role="note" style={note}>Không hiển thị được công cụ này</div> : this.props.children;
  }
}

/** The body of a WIDGET or VIDEO element, sized to its on-screen box (stage units scaled by box.scale). */
export function WidgetBody({ el, box, interactive, referencePhotoId, occurrenceId = "" }: {
  el: CanvasElement; box: WidgetBox; interactive: boolean; referencePhotoId?: string; occurrenceId?: string;
}): ReactNode {
  if (el.type === "VIDEO") {
    if (el.asset_ref) return <UploadedVideo occurrenceId={occurrenceId} assetRef={el.asset_ref} interactive={interactive} />;
    const src = embedUrlOf(el.url);
    if (!src) return <div role="note" style={note}>Không phát được video này. Hãy dùng liên kết YouTube hoặc Vimeo.</div>;
    return (
      <iframe
        src={src}
        title="Video bài học"
        sandbox="allow-scripts allow-same-origin allow-presentation"
        allow="fullscreen; picture-in-picture"
        referrerPolicy="strict-origin-when-cross-origin"
        loading="lazy"
        style={{ width: "100%", height: "100%", border: 0, display: "block", pointerEvents: interactive ? "auto" : "none" }}
      />
    );
  }
  if (el.type !== "WIDGET" || !el.block) return <div role="note" style={note}>Không hiển thị được công cụ này</div>;
  // The block is laid out at stage size, then shrunk with the stage so its text and pictures keep their proportions.
  const w = Math.max(1, el.w);
  const h = Math.max(1, el.h);
  const layout = el.block.type === "DRAW_STEPS" ? drawLayout(w, h) : null;
  const size = { width: w, height: h, transform: `scale(${box.scale})`, transformOrigin: "0 0", pointerEvents: interactive ? "auto" : "none", ["--sb-scale" as string]: 1 } as const;
  if (el.block.type === "QUESTIONS" || el.block.type === "VOCAB") {
    return <ListWidget style={size}><BlockBoundary><BlockView block={el.block} /></BlockBoundary></ListWidget>;
  }
  return (
    <div
      className={`sb sb--widget${layout ? ` sb--draw-${layout}` : ""}`}
      style={{ ...size, overflow: "hidden", fontSize: layout ? drawFont(layout, w, h) : 24 }}
    >
      <BlockBoundary><BlockView block={el.block} photoId={referencePhotoId} compact={layout === "small"} /></BlockBoundary>
    </div>
  );
}

function UploadedVideo({ occurrenceId, assetRef, interactive }: { occurrenceId: string; assetRef: string; interactive: boolean }) {
  const [url, setUrl] = useState<string>();
  const [error, setError] = useState(false);
  useEffect(() => {
    const abort = new AbortController();
    let objectUrl: string | undefined;
    setUrl(undefined);
    setError(false);
    const load = async () => {
      try {
        const blob = canvasUploadFile(occurrenceId, assetRef) ?? await teacherPresentationApi.video(occurrenceId, assetRef, abort.signal);
        if (!abort.signal.aborted) { objectUrl = URL.createObjectURL(blob); setUrl(objectUrl); }
      } catch { if (!abort.signal.aborted) setError(true); }
    };
    void load();
    return () => { abort.abort(); if (objectUrl) URL.revokeObjectURL(objectUrl); };
  }, [occurrenceId, assetRef]);
  if (!url) return <div style={note}>{error ? "Không tải được video." : "Đang tải video…"}</div>;
  return <video src={url} controls={interactive} playsInline preload="metadata" style={{ width: "100%", height: "100%", objectFit: "contain", background: "#000", pointerEvents: interactive ? "auto" : "none" }} />;
}

/** Questions and new words: shrunk to fit, then scrolled inside their own box. */
function ListWidget({ style, children }: { style: React.CSSProperties; children: ReactNode }) {
  const ref = useFitText();
  return <div ref={ref} className="sb sb--widget sb--list" style={{ ...style, overflowX: "hidden", overflowY: "auto" }}>{children}</div>;
}

/** Draws widgets as HTML boxes in stage coordinates scaled by `scale`. The canvas editor uses `WidgetBody` through CanvasStage instead. */
export function WidgetLayer({ elements, scale, interactive, referencePhotoId }: {
  elements: CanvasWidget[]; scale: number; interactive: boolean; referencePhotoId?: string;
}) {
  return (
    <>
      {elements.map((el) => {
        const box: WidgetBox = { x: el.x * scale, y: el.y * scale, w: el.w * scale, h: el.h * scale, scale };
        return (
          <div
            key={el.id}
            data-widget={el.id}
            style={{ position: "absolute", left: box.x, top: box.y, width: box.w, height: box.h, transform: `rotate(${el.rotation}deg)`, overflow: "hidden", pointerEvents: interactive ? "auto" : "none" }}
          >
            <WidgetBody el={el} box={box} interactive={interactive} referencePhotoId={referencePhotoId} />
          </div>
        );
      })}
    </>
  );
}
