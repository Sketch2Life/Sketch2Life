import "./canvas-editor.css";
import { useLayoutEffect, useRef } from "react";
import type { CSSProperties } from "react";
import { FONT_STACK } from "./canvasFonts";
import type { CanvasText } from "./canvasTypes";

export interface TextOverlayProps {
  element: CanvasText;
  /** Stage pixel width / 1280. */
  scale: number;
  /** Where the stage's top-left corner sits inside the overlay's positioned parent, in px. */
  stageOrigin: { left: number; top: number };
  onChange: (text: string) => void;
  onDone: () => void;
}

/**
 * Plain textarea laid over the Konva text so Vietnamese Telex/IME input works (never contentEditable).
 * Konva rotates about the element centre, so the CSS rotation uses the same centre.
 */
export function TextOverlay({ element, scale, stageOrigin, onChange, onDone }: TextOverlayProps) {
  const ref = useRef<HTMLTextAreaElement>(null);
  const composing = useRef(false);
  const s = Number.isFinite(scale) && scale > 0 ? scale : 1;

  useLayoutEffect(() => {
    const area = ref.current;
    if (!area) return;
    area.focus();
    area.setSelectionRange(area.value.length, area.value.length);
  }, []);

  useLayoutEffect(() => {
    const area = ref.current;
    if (!area) return;
    area.style.height = "auto";
    area.style.height = `${Math.max(element.h * s, area.scrollHeight)}px`;
  }, [element.text, element.h, element.w, element.font_size, element.font, element.bold, s]);

  const style: CSSProperties = {
    position: "absolute",
    left: `${stageOrigin.left + element.x * s}px`,
    top: `${stageOrigin.top + element.y * s}px`,
    width: `${element.w * s}px`,
    minHeight: `${element.h * s}px`,
    transform: `rotate(${element.rotation}deg)`,
    transformOrigin: "50% 50%",
    margin: 0,
    padding: 0,
    border: "1px dashed #4F46E5",
    outline: "none",
    resize: "none",
    overflow: "hidden",
    background: "transparent",
    boxSizing: "border-box",
    whiteSpace: "pre-wrap",
    overflowWrap: "anywhere",
    lineHeight: 1,
    fontFamily: FONT_STACK[element.font] ?? FONT_STACK.SANS,
    fontSize: `${element.font_size * s}px`,
    fontWeight: element.bold ? "bold" : "normal",
    fontStyle: element.italic ? "italic" : "normal",
    textAlign: element.align,
    color: element.color,
  };

  return (
    <textarea
      ref={ref}
      className="cvs-text-overlay"
      aria-label="Nội dung chữ"
      spellCheck={false}
      maxLength={600}
      value={element.text}
      style={style}
      onChange={(event) => onChange(event.target.value)}
      onCompositionStart={() => { composing.current = true; }}
      onCompositionEnd={() => { composing.current = false; }}
      onKeyDown={(event) => {
        event.stopPropagation();
        if (event.key === "Escape" && !composing.current && !event.nativeEvent.isComposing) {
          event.preventDefault();
          onDone();
        }
      }}
      onBlur={onDone}
    />
  );
}
