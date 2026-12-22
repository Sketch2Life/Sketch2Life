import "./editor-chrome.css";
import { useLayoutEffect, useRef } from "react";
import type { CSSProperties } from "react";
import { FONT_CATALOG, effectColor, fontOf, fontSpecs, konvaTextProps } from "./canvasFonts";
import type { CanvasText } from "./canvasTypes";
import { useFontsReady } from "./useFontsReady";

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
  /** The box is full: something typed or pasted did not all get in. */
  onLimit?: () => void;
  /** A box just added: its placeholder is selected, so typing replaces it. */
  selectAll?: boolean;
}

export const MAX_TEXT_LENGTH = 600;

/**
 * Plain textarea laid over the Konva text so Vietnamese Telex/IME input works (never contentEditable).
 * Konva rotates about the element centre, so the CSS rotation uses the same centre.
 */
export function TextOverlay({ element, scale, stageOrigin, onChange, onDone, onGrow, onLimit, selectAll }: TextOverlayProps) {
  const ref = useRef<HTMLTextAreaElement>(null);
  const composing = useRef(false);
  const finished = useRef(false);
  const finish = () => {
    if (finished.current) return;
    finished.current = true;
    onDone();
  };
  const s = Number.isFinite(scale) && scale > 0 ? scale : 1;
  /** The text the box was last grown for: a change of style is fitted by the editor, in its own step. */
  const grownFor = useRef<string>(undefined);

  useLayoutEffect(() => {
    const area = ref.current;
    if (!area) return;
    area.focus({ preventScroll: true });
    area.setSelectionRange(selectAll ? 0 : area.value.length, area.value.length);
  }, []);

  const family = FONT_CATALOG[fontOf(element)].stack;
  // The text is measured again when its face arrives.
  const fontsReady = useFontsReady(fontSpecs([element]));

  useLayoutEffect(() => {
    const area = ref.current;
    if (!area) return;
    area.style.height = "auto";
    area.style.height = `${Math.max(element.h * s, area.scrollHeight)}px`;
    if (!onGrow || grownFor.current === element.text) return;
    grownFor.current = element.text;
    const needed = Math.ceil(area.scrollHeight / s);
    if (needed > element.h + 1) onGrow(needed);
  }, [element.text, element.h, element.w, element.font_size, family, element.bold, element.italic, element.uppercase, element.letter_spacing, element.line_height, fontsReady, s, onGrow]);

  const look = konvaTextProps(element);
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
    lineHeight: look.lineHeight,
    letterSpacing: `${look.letterSpacing * s}px`,
    textTransform: element.uppercase ? "uppercase" : "none",
    textDecoration: [element.underline ? "underline" : "", element.strike ? "line-through" : ""].filter(Boolean).join(" ") || "none",
    textShadow: element.effect === "SHADOW" ? `0 ${4 * s}px ${8 * s}px ${effectColor(element)}` : "none",
    opacity: element.opacity ?? 1,
    fontFamily: family,
    fontSize: `${element.font_size * s}px`,
    fontWeight: element.bold ? "bold" : "normal",
    fontStyle: element.italic ? "italic" : "normal",
    fontSynthesis: "style weight",
    textAlign: element.align,
    color: element.color,
  };

  return (
    <>
    {element.effect === "HIGHLIGHT" && (
      // A copy behind the textarea, only for the colour behind each line.
      <div aria-hidden="true" style={{ ...style, border: "1px solid transparent", color: "transparent", textShadow: "none", pointerEvents: "none" }}>
        <span style={{ background: effectColor(element), boxDecorationBreak: "clone", WebkitBoxDecorationBreak: "clone" }}>{element.text}</span>
      </div>
    )}
    <textarea
      ref={ref}
      className="ed-canvas-text-overlay"
      aria-label="Nội dung chữ"
      spellCheck={false}
      maxLength={MAX_TEXT_LENGTH}
      value={element.text}
      style={style}
      onChange={(event) => {
        finished.current = false;
        // Reaching the limit is said too: a composing keyboard adds letters without a key of its own.
        if (event.target.value.length >= MAX_TEXT_LENGTH) onLimit?.();
        onChange(event.target.value);
      }}
      onPaste={(event) => {
        const area = event.currentTarget;
        const kept = area.value.length - (area.selectionEnd - area.selectionStart);
        if (kept + (event.clipboardData?.getData("text").length ?? 0) > MAX_TEXT_LENGTH) onLimit?.();
      }}
      onFocus={() => { finished.current = false; }}
      onCompositionStart={() => { composing.current = true; }}
      onCompositionEnd={() => { composing.current = false; }}
      onKeyDown={(event) => {
        event.stopPropagation();
        const area = event.currentTarget;
        if (event.key.length === 1 && !event.ctrlKey && !event.metaKey && area.value.length >= MAX_TEXT_LENGTH && area.selectionStart === area.selectionEnd) onLimit?.();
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
    </>
  );
}
