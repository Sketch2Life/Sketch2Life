import "./canvas-editor.css";
import { useState } from "react";
import { parseVideoUrl } from "../../../shared/slides/videoUrl";
import type { TextPreset } from "./canvasFonts";
import { newShape, newText, newVideo } from "./canvasModel";
import type { CanvasElement, CanvasShapeKind } from "./canvasTypes";
import { ImagePicker } from "./ImagePicker";
import { WidgetPicker } from "./WidgetPicker";

export interface ToolRailProps {
  onAdd: (element: CanvasElement) => void;
  occurrenceId: string;
  full: boolean;
}

const FULL_TITLE = "Slide đã đủ 60 phần tử";
const FULL_MESSAGE = "Slide đã đủ 60 phần tử.";
const VIDEO_ERROR = "Chỉ nhận liên kết YouTube hoặc Vimeo.";

const SHAPES: { kind: CanvasShapeKind; label: string }[] = [
  { kind: "RECT", label: "Hình chữ nhật" },
  { kind: "ELLIPSE", label: "Hình elip" },
  { kind: "TRIANGLE", label: "Tam giác" },
  { kind: "STAR", label: "Ngôi sao" },
  { kind: "LINE", label: "Đường thẳng" },
  { kind: "ARROW", label: "Mũi tên" },
];

const PRESETS: { key: TextPreset; label: string }[] = [
  { key: "heading", label: "Tiêu đề" },
  { key: "subheading", label: "Tiêu đề phụ" },
  { key: "body", label: "Nội dung" },
];

type Panel = "text" | "shape" | "image" | "video" | "widget" | null;

export function ToolRail({ onAdd, occurrenceId, full }: ToolRailProps) {
  const [panel, setPanel] = useState<Panel>(null);
  const [link, setLink] = useState("");
  const [message, setMessage] = useState<string | null>(null);

  const add = (element: CanvasElement): boolean => {
    try { onAdd(element); setMessage(null); return true; }
    catch (cause) {
      setMessage(cause instanceof Error && cause.message === "CANVAS_FULL" ? FULL_MESSAGE : "Chưa thêm được phần tử. Hãy thử lại.");
      return false;
    }
  };
  const toggle = (next: Exclude<Panel, null>) => { setMessage(null); setPanel((current) => (current === next ? null : next)); };
  const title = full ? FULL_TITLE : undefined;

  const addVideo = () => {
    const url = link.trim();
    if (!parseVideoUrl(url)) { setMessage(VIDEO_ERROR); return; }
    if (add(newVideo(url))) { setLink(""); setPanel(null); }
  };

  return (
    <div className="sce-toolrail" role="toolbar" aria-label="Thêm vào slide">
      <button type="button" disabled={full} title={title} aria-expanded={panel === "text"} onClick={() => { setMessage(null); if (add(newText())) setPanel("text"); }}>Chữ</button>
      <button type="button" disabled={full} title={title} aria-expanded={panel === "image"} onClick={() => toggle("image")}>Ảnh</button>
      <button type="button" disabled={full} title={title} aria-haspopup="menu" aria-expanded={panel === "shape"} onClick={() => toggle("shape")}>Hình</button>
      <button type="button" disabled={full} title={title} aria-expanded={panel === "video"} onClick={() => toggle("video")}>Video</button>
      <button type="button" disabled={full} title={title} aria-expanded={panel === "widget"} onClick={() => toggle("widget")}>Học liệu</button>

      {!full && panel === "text" && (
        <div className="sce-picker" role="group" aria-label="Kiểu chữ">
          {PRESETS.map((preset) => (
            <button key={preset.key} type="button" onClick={() => { if (add(newText(undefined, preset.key))) setPanel(null); }}>{preset.label}</button>
          ))}
        </div>
      )}
      {!full && panel === "shape" && (
        <div role="menu" aria-label="Chọn hình">
          {SHAPES.map((shape) => (
            <button key={shape.kind} type="button" role="menuitem" onClick={() => { if (add(newShape(shape.kind))) setPanel(null); }}>{shape.label}</button>
          ))}
        </div>
      )}
      {!full && panel === "image" && <ImagePicker occurrenceId={occurrenceId} onPick={(element) => { const ok = add(element); if (ok) setPanel(null); return ok; }} />}
      {!full && panel === "widget" && <WidgetPicker occurrenceId={occurrenceId} onPick={(element) => { const ok = add(element); if (ok) setPanel(null); return ok; }} />}
      {!full && panel === "video" && (
        <div className="sce-picker">
          <label>Liên kết YouTube hoặc Vimeo
            <input type="url" maxLength={2048} value={link} onChange={(event) => { setLink(event.target.value); setMessage(null); }} />
          </label>
          <button type="button" onClick={addVideo}>Thêm video</button>
        </div>
      )}
      {message && <p role="alert">{message}</p>}
    </div>
  );
}
