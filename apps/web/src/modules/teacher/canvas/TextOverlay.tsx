import "./canvas-editor.css";
import { useLayoutEffect, useRef } from "react";
import type { CSSProperties } from "react";
import { CANVAS_LINE_HEIGHT, FONT_STACK } from "./canvasFonts";
import type { CanvasText } from "./canvasTypes";

export interface TextOverlayProps {
  element: CanvasText;
  /** Stage pixel width / 1280. */
  scale: number;
  /** Where the stage's top-left corner sits inside the overlay's positioned parent, in px. */
  stageOrigin: { left: number; top: number };
  /**
   * Fires on every keystroke (and between IME compositionStart/End) with the raw value. The caller must coalesce
   * these into one undo step with merge key `text:<id>`.
   */
  onChange: (text: string) => void;
  onDone: () => void;
  /** The text needs this height (stage units) to show every line; the caller grows the element so nothing clips. */
  onGrow?: (h: number) => void;
}

/**
 * Plain textarea laid over the Konva text so Vietnamese Telex/IME input works (never contentEditable).
 * Konva rotates about the element centre, so the CSS rotation uses the same centre.
 */
export function TextOverlay({ element, scale, stageOrigin, onChange, onDone, onGrow }: TextOverlayProps) {
  const ref = useRef<HTMLTextAreaElement>(null);
  const composing = useRef(false);
  const finished = useRef(false);
  const finish = () => {
    if (finished.current) return;
    finished.current = true;
    onDone();
  };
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
    const needed = Math.ceil(area.scrollHeight / s);
    if (onGrow && needed > element.h + 1) onGrow(needed);
  }, [element.text, element.h, element.w, element.font_size, element.font, element.bold, s, onGrow]);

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
    lineHeight: CANVAS_LINE_HEIGHT,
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
      onChange={(event) => { finished.current = false; onChange(event.target.value); }}
      onFocus={() => { finished.current = false; }}
      onCompositionStart={() => { composing.current = true; }}
      onCompositionEnd={() => { composing.current = false; }}
      onKeyDown={(event) => {
        event.stopPropagation();
        if (event.key === "Escape" && !composing.current && !event.nativeEvent.isComposing) {
          event.preventDefault();
          finish();
        }
      }}
      onBlur={(event) => {
        composing.current = false;
        const next = event.relatedTarget as Element | null;
        if (next?.closest?.("[role=toolbar]")) return; // user is using the selection bar: keep editing
        finish();
      }}
    />
  );
}
