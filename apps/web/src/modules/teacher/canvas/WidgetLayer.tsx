import { Component, type ReactNode } from "react";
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
export function WidgetBody({ el, box, interactive, referencePhotoId }: {
  el: CanvasElement; box: WidgetBox; interactive: boolean; referencePhotoId?: string;
}): ReactNode {
  if (el.type === "VIDEO") {
    const src = embedUrlOf(el.url);
    if (!src) return <div role="note" style={note}>Không phát được video này. Hãy dùng liên kết YouTube hoặc Vimeo.</div>;
    return (
      <iframe
        src={src}
        title="Video bài học"
        sandbox="allow-scripts allow-same-origin allow-presentation"
        allow="fullscreen; picture-in-picture"
        allowFullScreen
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
  return (
    <div
      className="sb"
      style={{ width: w, height: h, transform: `scale(${box.scale})`, transformOrigin: "0 0", overflow: "hidden", fontSize: 24, pointerEvents: interactive ? "auto" : "none", ["--sb-scale" as string]: 1 }}
    >
      <BlockBoundary><BlockView block={el.block} photoId={referencePhotoId} /></BlockBoundary>
    </div>
  );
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
