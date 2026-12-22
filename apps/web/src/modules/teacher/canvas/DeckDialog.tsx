import "./editor-chrome.css";
import { useEffect, useMemo, useRef, useState, type FormEvent, type KeyboardEvent as ReactKeyboardEvent } from "react";
import { CanvasStage } from "./CanvasStage";
import { DECK_THEMES, LESSON_DECKS, type DeckThemeId } from "./canvasDecks";
import type { CanvasBlock } from "./canvasTypes";
import { deckSlideName } from "./deckInsert";

export interface DeckPick { deckId: string; slides: CanvasBlock[]; mode: "append" | "replace" }

export interface DeckDialogProps {
  /** Inserts the deck; returns null on success (the page closes the dialog) or the reason it was refused. */
  onPick: (pick: DeckPick) => string | null | void;
  onClose: () => void;
  /** The deck already has slides that a replace would swap out. */
  canReplace: boolean;
  /** Slides in the deck now: an append past 100 is warned about here and refused by the page. */
  slideCount: number;
  /**
   * Slides saved on the server. A replace saves as one delete per saved slide plus one add per new slide,
   * so it is offered only while that stays within 50 operations. Defaults to 0.
   */
  savedSlideCount?: number;
  /** The deck card chosen before the dialog opened (the empty-deck cards). */
  initialDeckId?: string;
}

const MAX_SLIDES = 100;
const PREVIEW_W = 200;
const PREVIEW_COUNT = 3;
const DEBOUNCE_MS = 250;
const MAX_OPERATIONS = 50;
const FULL_NOTICE = "Bài đã có đủ 100 slide. Hãy xóa bớt trước khi thêm.";
const REPLACE_NOTICE = "Bài có quá nhiều slide đã lưu để thay thế một lần. Hãy xóa bớt slide cũ và lưu, hoặc chọn “Cuối bài”.";
const FOCUSABLE = "button:not([disabled]), input:not([disabled])";

export function DeckDialog({ onPick, onClose, canReplace, slideCount, savedSlideCount = 0, initialDeckId }: DeckDialogProps) {
  const dialogRef = useRef<HTMLDivElement>(null);
  const topicRef = useRef<HTMLInputElement>(null);
  const [deckId, setDeckId] = useState(() => LESSON_DECKS.find((d) => d.id === initialDeckId)?.id ?? LESSON_DECKS[0].id);
  const [topic, setTopic] = useState("");
  const [previewTopic, setPreviewTopic] = useState("");
  const [themeId, setThemeId] = useState<DeckThemeId>("sun");
  const [mode, setMode] = useState<DeckPick["mode"]>("append");
  const deck = LESSON_DECKS.find((d) => d.id === deckId) ?? LESSON_DECKS[0];
  const replaceTooBig = savedSlideCount + deck.slideCount > MAX_OPERATIONS;
  const effectiveMode = canReplace && !replaceTooBig ? mode : "append";
  const [refusal, setRefusal] = useState<string | null>(null);
  useEffect(() => setRefusal(null), [deckId, effectiveMode]);

  useEffect(() => {
    // Capture phase so the editor's own Escape (deselect) does not also fire.
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      event.preventDefault();
      event.stopPropagation();
      onClose();
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  }, [onClose]);

  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null;
    topicRef.current?.focus();
    return () => { if (previous && typeof previous.focus === "function") previous.focus(); };
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => setPreviewTopic(topic), DEBOUNCE_MS);
    return () => window.clearTimeout(timer);
  }, [topic]);

  const trapTab = (event: ReactKeyboardEvent<HTMLDivElement>) => {
    if (event.key !== "Tab") return;
    const root = dialogRef.current;
    if (!root) return;
    const items = Array.from(root.querySelectorAll<HTMLElement>(FOCUSABLE));
    if (!items.length) { event.preventDefault(); return; }
    const first = items[0];
    const last = items[items.length - 1];
    const active = document.activeElement;
    if (event.shiftKey && (active === first || active === root)) { event.preventDefault(); last.focus(); }
    else if (!event.shiftKey && active === last) { event.preventDefault(); first.focus(); }
  };

  // Built once per (topic, theme): the filmstrips of the cards and the live preview of the chosen deck.
  const strips = useMemo(
    () => LESSON_DECKS.map((d) => ({ deck: d, slides: d.build({ topic: previewTopic, themeId }).slice(0, PREVIEW_COUNT) })),
    [previewTopic, themeId],
  );
  const preview = strips.find((s) => s.deck.id === deck.id)?.slides ?? [];

  const submit = () => setRefusal(onPick({ deckId: deck.id, slides: deck.build({ topic, themeId }), mode: effectiveMode }) || null);
  const onSubmit = (event: FormEvent) => { event.preventDefault(); submit(); };
  const overflow = effectiveMode === "append" && slideCount + deck.slideCount > MAX_SLIDES;

  return (
    <div className="ed-root ed-deck-overlay" onClick={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <div ref={dialogRef} className="ed-deck" role="dialog" aria-modal="true" aria-labelledby="ed-deck-title" tabIndex={-1} onKeyDown={trapTab}>
        <header className="ed-deck__head">
          <h2 id="ed-deck-title">Bài học có sẵn</h2>
          <p>Chọn một bài, nhập tên bài vẽ. Mọi slide đều sửa được sau khi thêm.</p>
        </header>
        <div className="ed-deck__body">
          <ul className="ed-deck__decks" aria-label="Các bài học có sẵn">
            {strips.map(({ deck: d, slides }) => (
              <li key={d.id}>
                <button type="button" className="ed-deck-card" aria-pressed={d.id === deck.id} aria-label={`${d.name} · ${d.slideCount} slide`} aria-describedby={`ed-deck-desc-${d.id}`} onClick={() => setDeckId(d.id)}>
                  <span className="ed-deck-card__top"><strong>{d.name}</strong><span className="ed-deck-pill">{d.slideCount} slide</span></span>
                  <span className="ed-deck-card__desc" id={`ed-deck-desc-${d.id}`}>{d.description}</span>
                  <span className="ed-deck-strip" aria-hidden="true">
                    {slides.map((slide, index) => (
                      <span key={index} className="ed-deck-strip__tile" style={{ background: slide.background }}><span>{deckSlideName(slide)}</span></span>
                    ))}
                  </span>
                </button>
              </li>
            ))}
          </ul>
          <form className="ed-deck__form" onSubmit={onSubmit}>
            <div className="ed-deck-field">
              <label className="ed-deck-label" htmlFor="ed-deck-topic">Tên bài vẽ</label>
              <input
                ref={topicRef}
                id="ed-deck-topic"
                type="text"
                value={topic}
                maxLength={40}
                placeholder="con mèo"
                aria-describedby="ed-deck-topic-hint"
                autoComplete="off"
                onChange={(event) => setTopic(event.target.value)}
                onKeyDown={(event) => {
                  // Enter that confirms an IME composition (Vietnamese Telex/VNI) is not a submit.
                  if (event.key !== "Enter" || event.nativeEvent.isComposing || event.keyCode === 229) return;
                  event.preventDefault();
                  submit();
                }}
              />
              <span className="ed-deck-hint" id="ed-deck-topic-hint">Tối đa 40 ký tự. Để trống sẽ dùng “bài vẽ”.</span>
            </div>
            <fieldset className="ed-deck-fieldset">
              <legend className="ed-deck-label">Màu chủ đề</legend>
              <div className="ed-deck-swatches">
                {DECK_THEMES.map((theme) => (
                  <label key={theme.id} className="ed-deck-swatch" title={theme.name}>
                    <input type="radio" name="ed-deck-theme" value={theme.id} aria-label={theme.name} checked={themeId === theme.id} onChange={() => setThemeId(theme.id)} />
                    <span className="ed-deck-swatch__dot" aria-hidden="true" style={{ background: theme.primary, borderColor: theme.accent }} />
                  </label>
                ))}
              </div>
            </fieldset>
            <fieldset className="ed-deck-fieldset">
              <legend className="ed-deck-label">Thêm vào</legend>
              <div className="ed-deck-modes">
                <label className="ed-deck-mode"><input type="radio" name="ed-deck-mode" value="append" checked={effectiveMode === "append"} onChange={() => setMode("append")} />Cuối bài</label>
                {canReplace && <label className="ed-deck-mode" data-disabled={replaceTooBig || undefined}><input type="radio" name="ed-deck-mode" value="replace" disabled={replaceTooBig} aria-describedby={replaceTooBig ? "ed-deck-replace-note" : undefined} checked={effectiveMode === "replace"} onChange={() => setMode("replace")} />Thay thế bài hiện tại</label>}
              </div>
              {effectiveMode === "replace" && <p className="ed-deck-warn" role="note">Các slide hiện có sẽ bị thay thế. Bạn có thể hoàn tác.</p>}
              {canReplace && replaceTooBig && <p className="ed-deck-warn" id="ed-deck-replace-note" role="note">{REPLACE_NOTICE}</p>}
              {overflow && <p className="ed-deck-warn" role="note">{FULL_NOTICE}</p>}
            </fieldset>
            <section className="ed-deck-preview" aria-label="Xem trước bộ slide">
              <span className="ed-deck-label">Xem trước</span>
              <div className="ed-deck-preview__row">
                {preview.map((slide, index) => (
                  <span key={index} className="ed-deck-preview__stage" aria-hidden="true">
                    <CanvasStage canvas={slide} occurrenceId="" width={PREVIEW_W} />
                  </span>
                ))}
              </div>
              <span className="ed-deck-hint">{`${Math.min(PREVIEW_COUNT, deck.slideCount)} slide đầu trong ${deck.slideCount} slide của bài.`}</span>
            </section>
            {refusal && <p className="ed-deck-refusal" role="alert">{refusal}</p>}
            <div className="ed-deck__actions">
              <button type="button" className="ed-deck-btn" onClick={onClose}>Đóng</button>
              <button type="submit" className="ed-deck-btn ed-deck-btn--primary">{`Thêm ${deck.slideCount} slide`}</button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
