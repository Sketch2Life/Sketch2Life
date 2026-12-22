import { useEffect, useLayoutEffect, useRef, useState, type RefObject } from "react";
import { createPortal } from "react-dom";
import { guideApi } from "../guides/guideApi";
import { usePhotoUrls } from "../guides/usePhotoUrls";
import { isSlideLayout, type PhotoMark, type SlideBlock, type SlideLayout } from "./slideBlocks";
import "./slide-blocks.css";

const RING: Record<string, string> = { red: "#d6453d", blue: "#2f6fd6", green: "#2f9a52", purple: "#7a4fc9", orange: "#e08a1e", pink: "#d2559b" };
const ringColor = (mark: PhotoMark, index: number) => RING[mark.color ?? ""] ?? Object.values(RING)[index % 6];
const isMedia = (block: SlideBlock) => block.type === "PHOTO" || block.type === "CLIP" || block.type === "DRAW_STEPS";

function PhotoBlockView({ block }: { block: Extract<SlideBlock, { type: "PHOTO" }> }) {
  const { urlOf, want } = usePhotoUrls();
  useEffect(() => want(block.photo_id), [block.photo_id, want]);
  const url = urlOf(block.photo_id);
  const marks = block.marks ?? [];
  const [loaded, setLoaded] = useState<{ url: string; width: number; height: number } | null>(null);
  const dimensions = loaded?.url === url ? loaded : null;
  return (
    <figure className="sb-photo">
      <div className="sb-photo-frame" style={{ aspectRatio: String(block.aspect || 1) }}>
        {url ? (
          <img
            key={url}
            src={url}
            alt={block.caption || "Ảnh minh họa"}
            draggable={false}
            onLoad={({ currentTarget: { naturalWidth: width, naturalHeight: height } }) => {
              if (width > 0 && height > 0) setLoaded({ url, width, height });
            }}
          />
        ) : <p className="sb-muted">Đang tải ảnh…</p>}
        {dimensions && marks.length > 0 && (
          <svg viewBox={`0 0 ${dimensions.width} ${dimensions.height}`} preserveAspectRatio="xMidYMid meet" aria-hidden="true">
            {marks.map((mark, index) => (
              <ellipse
                key={`${mark.label}-${index}`}
                cx={(mark.x + mark.w / 2) * dimensions.width}
                cy={(mark.y + mark.h / 2) * dimensions.height}
                rx={mark.w * dimensions.width / 2}
                ry={mark.h * dimensions.height / 2}
                fill="none"
                stroke={ringColor(mark, index)}
                strokeWidth="1.6"
                vectorEffect="non-scaling-stroke"
              />
            ))}
          </svg>
        )}
      </div>
      {marks.length > 0 && (
        <ul className="sb-legend">
          {[...new Map(marks.map((mark, index) => [mark.label, { mark, index }])).values()].map(({ mark, index }) => (
            <li key={mark.label}><i style={{ background: ringColor(mark, index) }} aria-hidden="true" />{mark.label}</li>
          ))}
        </ul>
      )}
      {block.caption && <figcaption className="sb-caption">{block.caption}</figcaption>}
    </figure>
  );
}

function ClipBlockView({ block }: { block: Extract<SlideBlock, { type: "CLIP" }> }) {
  const [url, setUrl] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => () => { if (url) URL.revokeObjectURL(url); }, [url]);
  const load = () => { setFailed(false); guideApi.videoUrl(block.video_id).then(setUrl).catch(() => setFailed(true)); };
  return (
    <figure className="sb-clip-block">
      {url ? <video src={url} controls playsInline aria-label={block.label || "Clip"} /> : (
        <button type="button" className="sb-play" onClick={load}>Xem clip{block.label ? `: ${block.label}` : ""}</button>
      )}
      {failed && <p className="sb-muted" role="status">Chưa tải được clip.</p>}
    </figure>
  );
}

/** The real animal, small beside the drawing, so the children can look at it while they draw. */
function ReferencePhoto({ photoId }: { photoId: string }) {
  const { urlOf, want } = usePhotoUrls();
  useEffect(() => want(photoId), [photoId, want]);
  const url = urlOf(photoId);
  return url ? <img className="sb-ref" src={url} alt="Ảnh thật để nhìn khi vẽ" draggable={false} /> : null;
}

const REPLAY_MS = 15000;

function DrawBlockView({ block, photoId, compact }: { block: Extract<SlideBlock, { type: "DRAW_STEPS" }>; photoId?: string; compact?: boolean }) {
  const [index, setIndex] = useState(0);
  const [zoom, setZoom] = useState(false);
  const [replay, setReplay] = useState(0);
  const steps = block.steps;
  const last = Math.max(0, steps.length - 1);
  const at = Math.min(index, last);
  // The step being taught is drawn once more, REPLAY_MS after its last stroke has finished drawing (once per step).
  // "Xem lại nét vẽ" draws it again on demand. Moving to another step cancels a replay that is waiting.
  const timer = useRef<number | null>(null);
  const autoPlayed = useRef(false);
  const stopTimer = () => { if (timer.current !== null) { window.clearTimeout(timer.current); timer.current = null; } };
  useEffect(() => {
    setReplay(0);
    autoPlayed.current = false;
    stopTimer();
    return stopTimer;
  }, [at]);
  const strokeCount = steps[at]?.strokes.length ?? 0;
  const strokeDone = (strokeIndex: number) => {
    if (strokeIndex !== strokeCount - 1 || autoPlayed.current) return;
    autoPlayed.current = true;
    timer.current = window.setTimeout(() => setReplay((value) => value + 1), REPLAY_MS);
  };
  const replayNow = () => { stopTimer(); autoPlayed.current = true; setReplay((value) => value + 1); };
  const reference = photoId ? <ReferencePhoto photoId={photoId} /> : null;
  useEffect(() => {
    if (!zoom) return undefined;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setZoom(false);
      else if (event.key === "ArrowRight") setIndex((value) => Math.min(last, value + 1));
      else if (event.key === "ArrowLeft") setIndex((value) => Math.max(0, value - 1));
      else return;
      event.stopPropagation();
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  }, [zoom, last]);
  const picture = (
    <svg viewBox="0 0 100 100" role="img" aria-label={`Bước vẽ ${at + 1} trên ${steps.length}`}>
      {steps.slice(0, at + 1).flatMap((step, stepIndex) => step.strokes.map((stroke, strokeIndex) => {
        const now = stepIndex === at;
        return (
          <polyline key={`${stepIndex}-${strokeIndex}${now ? `-${replay}` : ""}`} points={stroke.map((point) => point.join(",")).join(" ")} fill="none" strokeLinecap="round" strokeLinejoin="round" strokeWidth={now ? 2.2 : 1.6} stroke={now ? "#2f6fd6" : "#3b3b3b"}
            {...(now ? { pathLength: 1, className: "sb-stroke-now", style: { animationDelay: `${strokeIndex * 0.45}s` }, onAnimationEnd: () => strokeDone(strokeIndex) } : {})} />
        );
      }))}
    </svg>
  );
  const nav = (
    <div className="sb-step-nav">
      <button type="button" onClick={() => setIndex(Math.max(0, at - 1))} disabled={at === 0}>Bước trước</button>
      <button type="button" onClick={() => setIndex(Math.min(last, at + 1))} disabled={at === last}>Bước tiếp</button>
    </div>
  );
  if (compact) {
    return (
      <div className="sb-draw">
        {picture}
        <div className="sb-draw-mini">
          <button type="button" aria-label="Bước trước" onClick={() => setIndex(Math.max(0, at - 1))} disabled={at === 0}><span className="sb-chev" data-dir="left" aria-hidden="true" /></button>
          <span>Bước {at + 1}/{steps.length}</span>
          <button type="button" aria-label="Bước tiếp" onClick={() => setIndex(Math.min(last, at + 1))} disabled={at === last}><span className="sb-chev" data-dir="right" aria-hidden="true" /></button>
        </div>
      </div>
    );
  }
  return (
    <div className="sb-draw">
      {picture}
      <div className="sb-draw-side">
        {reference}
        <p className="sb-step-count">Bước {at + 1} / {steps.length}</p>
        <ul className="sb-step-dots" aria-hidden="true">{steps.map((_, i) => <li key={i} data-state={i < at ? "done" : i === at ? "now" : "todo"} />)}</ul>
        {steps[at]?.text ? <p className="sb-step-text">{steps[at].text}</p> : null}
        {nav}
        <span className="sb-draw-tools">
          <button type="button" className="sb-zoom-btn" onClick={replayNow}>Xem lại nét vẽ</button>
          <button type="button" className="sb-zoom-btn" onClick={() => setZoom(true)}>Phóng to hình</button>
        </span>
      </div>
      {zoom ? createPortal(
        <div className="sb-zoom" role="dialog" aria-label="Hình vẽ phóng to">
          <div className="sb-zoom-bar">
            <span>Bước {at + 1} / {steps.length}</span>
            <button type="button" onClick={() => setZoom(false)}>Thu nhỏ</button>
          </div>
          <div className="sb-zoom-stage">{picture}{reference}</div>
          {steps[at]?.text ? <p className="sb-zoom-text">{steps[at].text}</p> : null}
          <div className="sb-zoom-nav">{nav}</div>
        </div>, document.body) : null}
    </div>
  );
}

/** A question shows its answer only after it is tapped, so the Teacher can wait for the children first. */
function QuestionListView({ block }: { block: Extract<SlideBlock, { type: "QUESTIONS" }> }) {
  const [open, setOpen] = useState<ReadonlySet<number>>(() => new Set());
  const toggle = (index: number) => setOpen((current) => {
    const next = new Set(current);
    if (next.has(index)) next.delete(index); else next.add(index);
    return next;
  });
  const hasAnswers = block.items.some((item) => item.answer);
  return (
    <>
      <ol className="sb-qlist">
        {block.items.map((item, i) => {
          const revealed = open.has(i);
          return item.answer ? (
            <li key={i} data-open={revealed || undefined}>
              <button type="button" className="sb-q" aria-expanded={revealed} onClick={() => toggle(i)}>
                <span>{item.text}</span>
                <small className="sb-q-hint" aria-hidden="true">{revealed ? "Ẩn" : "Xem đáp án"}</small>
              </button>
              {revealed ? <p className="sb-answer"><b>Đáp án:</b> {item.answer}</p> : null}
            </li>
          ) : <li key={i}><span className="sb-q"><span>{item.text}</span></span></li>;
        })}
      </ol>
      {hasAnswers ? <p className="sb-hint">Bấm vào câu hỏi để xem đáp án.</p> : null}
    </>
  );
}

/** `compact`: a drawing with only its picture and two step arrows, for a box too small for the rest. */
export function BlockView({ block, photoId, compact }: { block: SlideBlock; photoId?: string; compact?: boolean }) {
  switch (block.type) {
    case "TEXT": return <p className="sb-text">{block.text}</p>;
    case "BULLETS": return <ul className="sb-bullets">{block.items.map((item, i) => <li key={i}>{item}</li>)}</ul>;
    case "PHOTO": return <PhotoBlockView block={block} />;
    case "CLIP": return <ClipBlockView block={block} />;
    case "DRAW_STEPS": return <DrawBlockView block={block} photoId={photoId} compact={compact} />;
    case "QUESTIONS": return <QuestionListView block={block} />;
    case "VOCAB": return (
      <dl className="sb-vlist">{block.items.map((item, i) => <div key={i}><dt>{item.term}</dt><dd>{item.plain}</dd></div>)}</dl>
    );
    case "SAFETY": return (
      <div className="sb-safety-box" role="note"><strong>Lưu ý an toàn</strong><ul>{block.items.map((item, i) => <li key={i}>{item}</li>)}</ul></div>
    );
    default: return null;
  }
}

/** A slide never scrolls: when its canvas is too small for the content, the whole slide shrinks until it fits. */
function useFitToCanvas(ref: RefObject<HTMLDivElement | null>, key: unknown) {
  useLayoutEffect(() => {
    const el = ref.current;
    const canvas = el?.closest<HTMLElement>(".tp-slide-presenter-canvas, .tp-slide-preview-canvas");
    if (!el || !canvas) return;
    let scale = 1;
    const apply = () => el.style.setProperty("--sb-scale", scale.toFixed(3));
    const shrink = () => {
      for (let i = 0; i < 16 && scale > 0.4 && canvas.scrollHeight > canvas.clientHeight + 1; i += 1) { scale *= 0.94; apply(); }
    };
    apply();
    shrink();
    const watcher = new ResizeObserver(() => { scale = 1; apply(); shrink(); });
    watcher.observe(canvas);
    // An opened answer makes the slide taller: shrink again, never grow back (that would flicker).
    const grown = new ResizeObserver(shrink);
    grown.observe(el);
    return () => { watcher.disconnect(); grown.disconnect(); };
  }, [ref, key]);
}

/** The blocks of one slide, laid out by its layout. View only; nothing here edits. */
export function SlideBlocksView({ layout, blocks, referencePhotoId }: { layout?: SlideLayout | string; blocks: readonly SlideBlock[]; referencePhotoId?: string }) {
  const chosen: SlideLayout = isSlideLayout(layout) ? layout : "TEXT";
  const media = blocks.filter(isMedia);
  const rest = blocks.filter((block) => !isMedia(block));
  const split = media.length > 0 && rest.length > 0 && chosen !== "DRAW_STEPS";
  const root = useRef<HTMLDivElement>(null);
  useFitToCanvas(root, blocks);
  return (
    <div ref={root} className={`sb sb-${chosen.toLowerCase().replace("_", "-")}${split ? " sb-split" : ""}`} data-layout={chosen}>
      {media.length > 0 && <div className="sb-media">{media.map((block, i) => <BlockView key={i} block={block} photoId={referencePhotoId} />)}</div>}
      {rest.length > 0 && <div className="sb-body">{rest.map((block, i) => <BlockView key={i} block={block} />)}</div>}
    </div>
  );
}
