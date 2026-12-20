import { useEffect, useMemo, type CSSProperties } from "react";
import { CanvasStage } from "./CanvasStage";
import { CANVAS_TEMPLATES } from "./canvasTemplates";
import type { CanvasBlock } from "./canvasTypes";

export type TemplateChoice = { kind: "FREE"; canvas: CanvasBlock } | { kind: "BLOCKS" };

export interface TemplateGalleryProps {
  onPick: (choice: TemplateChoice) => void;
  onClose: () => void;
}

const THUMB_W = 240;
const overlay: CSSProperties = { position: "fixed", inset: 0, background: "rgba(17,24,39,.55)", display: "flex", alignItems: "center", justifyContent: "center", zIndex: 50, padding: 16 };
const panel: CSSProperties = { background: "#fff", borderRadius: 14, padding: 20, width: "min(960px, 100%)", maxHeight: "90vh", overflow: "auto", boxShadow: "0 12px 40px rgba(0,0,0,.25)" };
const grid: CSSProperties = { display: "grid", gridTemplateColumns: `repeat(auto-fill, minmax(${THUMB_W}px, 1fr))`, gap: 14, listStyle: "none", margin: 0, padding: 0 };
const card: CSSProperties = { display: "flex", flexDirection: "column", gap: 6, width: "100%", padding: 8, border: "1px solid #d1d5db", borderRadius: 10, background: "#f9fafb", color: "#1f2937", cursor: "pointer", font: "inherit", textAlign: "center" };

export function TemplateGallery({ onPick, onClose }: TemplateGalleryProps) {
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => { if (event.key === "Escape") onClose(); };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);

  // Thumbnails are drawn once; a pick builds a separate fresh block with new ids.
  const previews = useMemo(() => CANVAS_TEMPLATES.map((template) => ({ template, canvas: template.build() })), []);

  return (
    <div style={overlay} onClick={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <div role="dialog" aria-modal="true" aria-label="Thêm slide" style={panel}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
          <h2 style={{ margin: 0, fontSize: 20 }}>Thêm slide</h2>
          <button type="button" aria-label="Đóng" onClick={onClose} style={{ ...card, width: "auto", padding: "4px 12px" }}>Đóng</button>
        </div>
        <p style={{ margin: "0 0 12px", color: "#4b5563" }}>Chọn một mẫu để bắt đầu. Em có thể sửa mọi thứ sau đó.</p>
        <ul style={grid}>
          {previews.map(({ template, canvas }) => (
            <li key={template.id}>
              <button type="button" style={card} aria-label={`Chọn mẫu ${template.name}`} onClick={() => onPick({ kind: "FREE", canvas: template.build() })}>
                <span aria-hidden="true" style={{ display: "block", border: "1px solid #e5e7eb", pointerEvents: "none" }}>
                  <CanvasStage canvas={canvas} occurrenceId="" width={THUMB_W} />
                </span>
                <span>{template.name}</span>
              </button>
            </li>
          ))}
          <li>
            <button type="button" style={card} aria-label="Chọn mẫu Slide chữ cổ điển" onClick={() => onPick({ kind: "BLOCKS" })}>
              <span aria-hidden="true" style={{ display: "flex", alignItems: "center", justifyContent: "center", width: THUMB_W, height: (THUMB_W * 9) / 16, border: "1px dashed #9ca3af", background: "#fff", fontSize: 14, color: "#4b5563" }}>Tiêu đề và đoạn chữ</span>
              <span>Slide chữ cổ điển</span>
            </button>
          </li>
        </ul>
      </div>
    </div>
  );
}
