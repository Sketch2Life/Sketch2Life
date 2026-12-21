import "./canvas-editor.css";
import { useEffect, useMemo, useRef, useState, type FormEvent, type KeyboardEvent as ReactKeyboardEvent } from "react";
import { CanvasStage } from "./CanvasStage";
import { DECK_THEMES, LESSON_DECKS, type DeckThemeId } from "./canvasDecks";
import type { CanvasBlock } from "./canvasTypes";
import { deckSlideName } from "./deckInsert";

export interface DeckPick { deckId: string; slides: CanvasBlock[]; mode: "append" | "replace" }

export interface DeckDialogProps {
  onPick: (pick: DeckPick) => void;
  onClose: () => void;
  /** The deck already has slides that a replace would swap out. */
  canReplace: boolean;
  /** Slides in the deck now: an append past 100 is warned about here and refused by the page. */
  slideCount: number;
  /** The deck card chosen before the dialog opened (the empty-deck cards). */
  initialDeckId?: string;
}

const MAX_SLIDES = 100;
const PREVIEW_W = 200;
const PREVIEW_COUNT = 3;
const DEBOUNCE_MS = 250;
const FULL_NOTICE = "Bài đã có đủ 100 slide. Hãy xóa bớt trước khi thêm.";
const FOCUSABLE = "button:not([disabled]), input:not([disabled])";

export function DeckDialog({ onPick, onClose, canReplace, slideCount, initialDeckId }: DeckDialogProps) {
  const dialogRef = useRef<HTMLDivElement>(null);
  const topicRef = useRef<HTMLInputElement>(null);
  const [deckId, setDeckId] = useState(() => LESSON_DECKS.find((d) => d.id === initialDeckId)?.id ?? LESSON_DECKS[0].id);
  const [topic, setTopic] = useState("");
  const [previewTopic, setPreviewTopic] = useState("");
  const [themeId, setThemeId] = useState<DeckThemeId>("sun");
  const [mode, setMode] = useState<DeckPick["mode"]>("append");
  const deck = LESSON_DECKS.find((d) => d.id === deckId) ?? LESSON_DECKS[0];
  const effectiveMode = canReplace ? mode : "append";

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

  const submit = () => onPick({ deckId: deck.id, slides: deck.build({ topic, themeId }), mode: effectiveMode });
  const onSubmit = (event: FormEvent) => { event.preventDefault(); submit(); };
  const overflow = effectiveMode === "append" && slideCount + deck.slideCount > MAX_SLIDES;

  return (
    <div className="dkd-overlay" onClick={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <div ref={dialogRef} className="dkd" role="dialog" aria-modal="true" aria-labelledby="dkd-title" tabIndex={-1} onKeyDown={trapTab}>
        <header className="dkd__head">
          <h2 id="dkd-title">Bài học có sẵn</h2>
          <p>Chọn một bài, nhập tên bài vẽ. Mọi slide đều sửa được sau khi thêm.</p>
        </header>
        <div className="dkd__body">
          <ul className="dkd__decks" aria-label="Các bài học có sẵn">
            {strips.map(({ deck: d, slides }) => (
              <li key={d.id}>
                <button type="button" className="dkd-card" aria-pressed={d.id === deck.id} aria-label={`${d.name} · ${d.slideCount} slide`} aria-describedby={`dkd-desc-${d.id}`} onClick={() => setDeckId(d.id)}>
                  <span className="dkd-card__top"><strong>{d.name}</strong><span className="dkd-pill">{d.slideCount} slide</span></span>
                  <span className="dkd-card__desc" id={`dkd-desc-${d.id}`}>{d.description}</span>
                  <span className="dkd-strip" aria-hidden="true">
                    {slides.map((slide, index) => (
                      <span key={index} className="dkd-strip__tile" style={{ background: slide.background }}><span>{deckSlideName(slide)}</span></span>
                    ))}
                  </span>
                </button>
              </li>
            ))}
          </ul>
          <form className="dkd__form" onSubmit={onSubmit}>
            <div className="dkd-field">
              <label className="dkd-label" htmlFor="dkd-topic">Tên bài vẽ</label>
              <input
                ref={topicRef}
                id="dkd-topic"
                type="text"
                value={topic}
                maxLength={40}
                placeholder="con mèo"
                aria-describedby="dkd-topic-hint"
                autoComplete="off"
                onChange={(event) => setTopic(event.target.value)}
                onKeyDown={(event) => { if (event.key === "Enter") { event.preventDefault(); submit(); } }}
              />
              <span className="dkd-hint" id="dkd-topic-hint">Tối đa 40 ký tự. Để trống sẽ dùng “bài vẽ”.</span>
            </div>
            <fieldset className="dkd-fieldset">
              <legend className="dkd-label">Màu chủ đề</legend>
              <div className="dkd-swatches">
                {DECK_THEMES.map((theme) => (
                  <label key={theme.id} className="dkd-swatch" title={theme.name}>
                    <input type="radio" name="dkd-theme" value={theme.id} aria-label={theme.name} checked={themeId === theme.id} onChange={() => setThemeId(theme.id)} />
                    <span className="dkd-swatch__dot" aria-hidden="true" style={{ background: theme.primary, borderColor: theme.accent }} />
                  </label>
                ))}
              </div>
            </fieldset>
            <fieldset className="dkd-fieldset">
              <legend className="dkd-label">Thêm vào</legend>
              <div className="dkd-modes">
                <label className="dkd-mode"><input type="radio" name="dkd-mode" value="append" checked={effectiveMode === "append"} onChange={() => setMode("append")} />Cuối bài</label>
                {canReplace && <label className="dkd-mode"><input type="radio" name="dkd-mode" value="replace" checked={effectiveMode === "replace"} onChange={() => setMode("replace")} />Thay thế bài hiện tại</label>}
              </div>
              {effectiveMode === "replace" && <p className="dkd-warn" role="note">Các slide hiện có sẽ bị thay thế. Bạn có thể hoàn tác.</p>}
              {overflow && <p className="dkd-warn" role="note">{FULL_NOTICE}</p>}
            </fieldset>
            <section className="dkd-preview" aria-label="Xem trước bộ slide">
              <span className="dkd-label">Xem trước</span>
              <div className="dkd-preview__row">
                {preview.map((slide, index) => (
                  <span key={index} className="dkd-preview__stage" aria-hidden="true">
                    <CanvasStage canvas={slide} occurrenceId="" width={PREVIEW_W} />
                  </span>
                ))}
              </div>
              <span className="dkd-hint">{`${Math.min(PREVIEW_COUNT, deck.slideCount)} slide đầu trong ${deck.slideCount} slide của bài.`}</span>
            </section>
            <div className="dkd__actions">
              <button type="button" className="dkd-btn" onClick={onClose}>Đóng</button>
              <button type="submit" className="dkd-btn dkd-btn--primary">{`Thêm ${deck.slideCount} slide`}</button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
