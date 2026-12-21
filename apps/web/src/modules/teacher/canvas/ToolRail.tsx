import "./canvas-editor.css";
import { useState } from "react";
import { parseVideoUrl } from "../../../shared/slides/videoUrl";
import { Icon, type IconName } from "./canvasIcons";
import type { TextPreset } from "./canvasFonts";
import { newShape, newText, newVideo } from "./canvasModel";
import type { CanvasElement, CanvasShapeKind } from "./canvasTypes";
import { ImagePicker } from "./ImagePicker";
import { WidgetPicker } from "./WidgetPicker";

export interface ToolRailProps {
  onAdd: (element: CanvasElement) => void;
  occurrenceId: string;
  full: boolean;
  /** Opens the ready-made lesson decks (Task 21). Hidden when absent. */
  onDecks?: () => void;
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

type Panel = "text" | "shape" | "image" | "video" | "widget";

const TOOLS: { panel: Panel; label: string; icon: IconName; title: string }[] = [
  { panel: "text", label: "Chữ", icon: "text", title: "Thêm chữ" },
  { panel: "image", label: "Ảnh", icon: "image", title: "Thêm ảnh" },
  { panel: "shape", label: "Hình", icon: "shapes", title: "Thêm hình" },
  { panel: "video", label: "Video", icon: "video", title: "Thêm video" },
  { panel: "widget", label: "Học liệu", icon: "widget", title: "Thêm học liệu" },
];

/**
 * The narrow left rail of the slide editor: ready-made lessons first, then the element tools. One 280px panel opens
 * next to the rail at a time and closes after an insert, so the canvas stays calm.
 */
export function ToolRail({ onAdd, occurrenceId, full, onDecks }: ToolRailProps) {
  const [panel, setPanel] = useState<Panel | null>(null);
  const [link, setLink] = useState("");
  const [message, setMessage] = useState<string | null>(null);

  const add = (element: CanvasElement): boolean => {
    try { onAdd(element); setMessage(null); return true; }
    catch (cause) {
      setMessage(cause instanceof Error && cause.message === "CANVAS_FULL" ? FULL_MESSAGE : "Chưa thêm được phần tử. Hãy thử lại.");
      return false;
    }
  };
  const open = (next: Panel) => {
    setMessage(null);
    // "Chữ" puts a text on the slide at once (every click) and offers the three text styles.
    if (next === "text") { if (add(newText())) setPanel("text"); return; }
    setPanel((cur) => (cur === next ? null : next));
  };
  const title = full ? FULL_TITLE : undefined;

  const addVideo = () => {
    const url = link.trim();
    if (!parseVideoUrl(url)) { setMessage(VIDEO_ERROR); return; }
    if (add(newVideo(url))) { setLink(""); setPanel(null); }
  };
  const current = full ? undefined : TOOLS.find((t) => t.panel === panel);

  return (
    <div className="sce-rail" role="toolbar" aria-orientation="vertical" aria-label="Thêm vào slide">
      {onDecks ? (
        <button type="button" className="sce-rail__btn sce-rail__btn--decks" aria-label="Bài có sẵn" title="Bài học có sẵn: cả bộ slide theo chủ đề" onClick={() => { setPanel(null); onDecks(); }}>
          <Icon name="decks" />
          <span className="sce-rail__label" aria-hidden="true">Bài có sẵn</span>
        </button>
      ) : null}
      {TOOLS.map((tool) => (
        <button
          key={tool.panel}
          type="button"
          className="sce-rail__btn"
          aria-label={tool.label}
          disabled={full}
          title={title ?? tool.title}
          aria-haspopup={tool.panel === "shape" ? "menu" : undefined}
          aria-expanded={panel === tool.panel}
          onClick={() => open(tool.panel)}
        >
          <Icon name={tool.icon} />
          <span className="sce-rail__label" aria-hidden="true">{tool.label}</span>
        </button>
      ))}

      {current && (
        <div className="sce-panel" role="group" aria-label={current.title}>
          <div className="sce-panel__head">
            <h3 className="sce-panel__title">{current.title}</h3>
            <button type="button" className="sce-panel__close" aria-label="Đóng bảng" title="Đóng" onClick={() => { setPanel(null); setMessage(null); }}>
              <Icon name="close" size={18} />
            </button>
          </div>
          {panel === "text" && (
            <div className="sce-picker" role="group" aria-label="Kiểu chữ">
              {PRESETS.map((preset) => (
                <button key={preset.key} type="button" className={`sce-preset sce-preset--${preset.key}`} onClick={() => { if (add(newText(undefined, preset.key))) setPanel(null); }}>{preset.label}</button>
              ))}
            </div>
          )}
          {panel === "shape" && (
            <div role="menu" aria-label="Chọn hình" className="sce-shapes">
              {SHAPES.map((shape) => (
                <button key={shape.kind} type="button" role="menuitem" onClick={() => { if (add(newShape(shape.kind))) setPanel(null); }}>{shape.label}</button>
              ))}
            </div>
          )}
          {panel === "image" && <ImagePicker occurrenceId={occurrenceId} onPick={(element) => { const ok = add(element); if (ok) setPanel(null); return ok; }} />}
          {panel === "widget" && <WidgetPicker occurrenceId={occurrenceId} onPick={(element) => { const ok = add(element); if (ok) setPanel(null); return ok; }} />}
          {panel === "video" && (
            <div className="sce-picker">
              <label>Liên kết YouTube hoặc Vimeo
                <input type="url" maxLength={2048} value={link} onChange={(event) => { setLink(event.target.value); setMessage(null); }} />
              </label>
              <button type="button" onClick={addVideo}>Thêm video</button>
            </div>
          )}
          {message && <p role="alert">{message}</p>}
        </div>
      )}
      {message && !current && <p role="alert" className="sce-rail__alert">{message}</p>}
    </div>
  );
}
