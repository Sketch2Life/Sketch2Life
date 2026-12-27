import { useEffect, useRef, useState, type CSSProperties } from "react";
import { createPortal } from "react-dom";
import { Image as ImageIcon, Pause, Play, Video, Volume2 } from "lucide-react";
import { Button } from "../ui";
import { guideApi, type Clip, type LearningStep, type Mark } from "./guideApi";
import { SECTIONS } from "./guideSections";
import type { LiveVoice } from "./useLiveVoice";
import { zoomTransform } from "./guideChildLogic";
import { cameraView, labelsOf, ringColor, visibleMarks } from "./guideRings";
import { usePhotoUrls } from "./usePhotoUrls";

const EMBED_HOSTS = ["www.youtube-nocookie.com", "player.vimeo.com"];
export const isEmbedHost = (url: string) => /^https:\/\//.test(url) && EMBED_HOSTS.includes(url.slice(8).split(/[/?#]/)[0]);
const sourceName = (url: string) => {
  const host = (/^https?:\/\/([^/?#]+)/.exec(url)?.[1] ?? "").replace(/^www\./, "");
  return host.endsWith("wikimedia.org") ? "Wikimedia Commons" : host || "Nguồn";
};
const pause = (ms: number) => new Promise<void>((resolve) => window.setTimeout(resolve, ms));

/** Reads a text aloud with the browser's own voice (Vietnamese when it has one); resolves when it ends. */
function speak(text: string): Promise<void> {
  return new Promise((resolve) => {
    const synth = typeof window !== "undefined" ? window.speechSynthesis : undefined;
    if (!synth || typeof SpeechSynthesisUtterance === "undefined") { void pause(Math.max(1500, text.length * 70)).then(resolve); return; }
    const said = new SpeechSynthesisUtterance(text);
    said.lang = "vi-VN";
    const voice = synth.getVoices().find((item) => item.lang.toLowerCase().startsWith("vi"));
    if (voice) said.voice = voice;
    said.onend = () => resolve();
    said.onerror = () => resolve();
    synth.cancel();
    synth.speak(said);
  });
}

interface FrameProps {
  id: string; aspect: number; alt: string; url: string | undefined;
  marks?: readonly Mark[]; shown?: readonly Mark[]; badges?: boolean; transform?: string; allMarks?: readonly Mark[];
}

/** One picture in its frame, with the rings that sit on it (none for a close-up). */
function Frame({ aspect, alt, url, marks = [], shown = [], badges = false, transform, allMarks = marks }: FrameProps) {
  const labels = labelsOf(marks);
  return (
    <div className="gp-frame" style={{ aspectRatio: String(aspect), "--aspect": aspect } as CSSProperties}>
      <div className="gp-canvas" style={transform ? { transform } : undefined}>
        {url ? <img src={url} alt={alt} draggable={false} /> : <p className="gs-loading">Đang tải…</p>}
        {shown.length > 0 && (
          <svg className="gp-rings" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
            {shown.map((mark, i) => {
              const at = { cx: (mark.x + mark.w / 2) * 100, cy: (mark.y + mark.h / 2) * 100, rx: (mark.w / 2) * 100, ry: (mark.h / 2) * 100 };
              return (
                <g key={`${mark.label}-${i}`} className="gp-ring">
                  <ellipse {...at} className="gp-halo" />
                  <ellipse {...at} className="gp-line" stroke={ringColor(mark, allMarks)} />
                </g>
              );
            })}
          </svg>
        )}
        {badges && labels.length > 1 && shown.map((mark, i) => (
          <b key={`n${i}`} className="gp-badge" style={{ left: `${(mark.x + mark.w * 0.15) * 100}%`, top: `${(mark.y + mark.h * 0.15) * 100}%`, background: ringColor(mark, allMarks) }}>{labels.indexOf(mark.label) + 1}</b>
        ))}
      </div>
    </div>
  );
}

interface Props { step: LearningStep; live?: LiveVoice; compact?: boolean; readAloudHost?: HTMLDivElement | null }

/** The step the way the child gets it, beside the editor: it follows every change; Phát tells it with voice, circles, then clips. */
export function GuideLessonPlayer({ step, live, compact = false, readAloudHost }: Props) {
  const [videoUrls, setVideoUrls] = useState<Record<string, string>>({});
  const [zoomed, setZoomed] = useState(false);
  const [active, setActive] = useState<string | null>(null);
  const [playing, setPlaying] = useState(false);
  const [spoken, setSpoken] = useState(false);
  const [told, setTold] = useState(false);
  const [clipAt, setClipAt] = useState(0);
  const [seeingPhoto, setSeeingPhoto] = useState(false);
  const [swapped, setSwapped] = useState(false);
  const run = useRef(0);
  const audio = useRef<HTMLAudioElement | null>(null);
  const objectUrls = useRef<string[]>([]);
  const { urlOf, want } = usePhotoUrls();

  const photo = step.photo ?? null;
  const closeup = step.closeup ?? null;
  const pair = !!photo && !!closeup; // the close-up large and the whole drawing, with its rings, small beside it
  const videos = step.videos ?? [];
  const embeds = (step.embeds ?? []).filter((item) => isEmbedHost(item.embed_url));
  const total = videos.length + embeds.length;
  const at = Math.min(clipAt, Math.max(total - 1, 0));
  const clip = at < videos.length ? videos[at] : undefined;
  const embed = at >= videos.length ? embeds[at - videos.length] : undefined;
  const showClip = spoken && total > 0 && !seeingPhoto;

  const halt = () => { run.current += 1; live?.stop(); audio.current?.pause(); audio.current = null; window.speechSynthesis?.cancel(); setPlaying(false); };

  /** One clip to its end: the recording when there is one, else the browser voice reads the typed words. */
  const say = async (item: Clip, mine: number): Promise<boolean> => {
    if (live && live.voiceId && await live.say(item.text)) return run.current === mine; // the teacher hears the typed words now, in the chosen voice
    let url: string | undefined;
    if (item.clip_id) { try { url = await guideApi.audioUrl(item.clip_id); objectUrls.current.push(url); } catch { url = undefined; } }
    if (run.current !== mine) return false;
    if (!url) { await speak(item.text); return run.current === mine; }
    const player = new Audio(url);
    audio.current = player;
    await new Promise<void>((resolve) => { player.onended = () => resolve(); player.onerror = () => resolve(); player.play().catch(() => resolve()); });
    return run.current === mine;
  };

  /** One section on its own: the recording when there is one, else the typed words read now. */
  const sayOne = async (slot: "core" | "more" | "challenge" | "answer", text: string) => {
    halt();
    const mine = run.current;
    setPlaying(true);
    await say(step.voice?.[slot] ?? { text }, mine);
    if (run.current === mine) setPlaying(false);
  };

  const tell = async () => {
    halt();
    const mine = run.current;
    setPlaying(true); setSpoken(false); setTold(false); setActive(null); setZoomed(false); setClipAt(0); setSeeingPhoto(false);
    if (photo?.focus && !pair) { await pause(400); if (run.current !== mine) return; setZoomed(true); await pause(900); if (run.current !== mine) return; }
    const core = step.voice?.core ?? { text: step.knowledge.core_vi };
    if (!(await say(core, mine))) return;
    for (const stop of step.tour) {
      setActive(stop.label);
      if (core.clip_id && stop.clip.clip_id === core.clip_id) continue;
      if (!(await say(stop.clip, mine))) return;
    }
    setActive(null); setTold(true); setSpoken(true);
    // Then what the child is told next: something to know, a question, and (after a moment to think) its answer.
    for (const slot of ["more", "challenge", "answer"] as const) {
      const text = step.knowledge[`${slot}_vi` as "more_vi" | "challenge_vi" | "answer_vi"];
      if (!text) continue;
      if (slot === "answer") { await pause(2500); if (run.current !== mine) return; }
      if (!(await say(step.voice?.[slot] ?? { text }, mine))) return;
    }
    setPlaying(false);
  };

  useEffect(() => { want(photo?.photo_id); want(closeup?.photo_id); }, [photo?.photo_id, closeup?.photo_id, want]);
  useEffect(() => { halt(); setZoomed(false); setActive(null); setTold(false); setSpoken(false); setClipAt(0); setSeeingPhoto(false); setSwapped(false); }, [step.step_index]);
  useEffect(() => {
    if (!showClip || !clip || videoUrls[clip.video_id]) return undefined;
    let live = true;
    guideApi.videoUrl(clip.video_id).then((url) => { objectUrls.current.push(url); if (live) setVideoUrls((value) => ({ ...value, [clip.video_id]: url })); }).catch(() => undefined);
    return () => { live = false; };
  }, [showClip, clip?.video_id]);
  useEffect(() => () => { halt(); objectUrls.current.forEach((url) => URL.revokeObjectURL(url)); }, []);

  const marks = photo?.marks ?? [];
  const labels = labelsOf(marks);
  const shownMarks = visibleMarks(marks, active, told);
  const view = cameraView(marks, photo?.focus, active);
  const moved = !pair && (zoomed || active !== null);
  const wholeIsBig = pair && (swapped || active !== null); // while the parts are told one by one the rings are the point: show them large
  return (
    <div className="gl-player">
      {showClip && embed ? (
        <div className="gl-media">
          <div className="gl-frame" style={{ aspectRatio: "16 / 9" }}>
            <iframe title={embed.label_vi} src={embed.embed_url} allow="autoplay; encrypted-media" referrerPolicy="strict-origin" sandbox="allow-scripts allow-same-origin allow-presentation" />
          </div>
          <p className="gl-label">{embed.label_vi}</p>
        </div>
      ) : showClip && clip ? (
        <div className="gl-media">
          <div className="gl-frame" style={{ aspectRatio: String(Math.min(Math.max(clip.aspect ?? 1.6, 0.6), 1.8)) }}>
            {videoUrls[clip.video_id]
              ? <video src={videoUrls[clip.video_id]} autoPlay muted playsInline loop={total === 1} onEnded={() => total > 1 && setClipAt((at + 1) % total)} />
              : <p className="gs-loading">Đang tải clip…</p>}
          </div>
          <p className="gl-label">{clip.label_vi}</p>
          {clip.author ? <p className="gl-credit">Clip: {clip.author} · {clip.license}{clip.source_url ? <> · <a href={clip.source_url} target="_blank" rel="noreferrer noopener">{sourceName(clip.source_url)}</a></> : null}</p> : null}
        </div>
      ) : photo ? (
        <div className="gl-media">
          {pair && closeup ? (
            <div className="gp-pair">
              <div className="gp-main">
                {wholeIsBig
                  ? <Frame id={photo.photo_id} aspect={photo.aspect ?? 1} alt={`Hình gốc: ${step.term_vi}`} url={urlOf(photo.photo_id)} marks={marks} shown={shownMarks} badges />
                  : <Frame id={closeup.photo_id} aspect={closeup.aspect ?? 1} alt={step.term_vi} url={urlOf(closeup.photo_id)} />}
              </div>
            </div>
          ) : (
            <Frame id={photo.photo_id} aspect={photo.aspect ?? 1} alt={step.term_vi} url={urlOf(photo.photo_id)} marks={marks} shown={shownMarks}
              badges={!active && !told} transform={moved ? zoomTransform(view) : undefined} />
          )}
          {pair && <button type="button" className="gp-image-toggle" aria-label={wholeIsBig ? "Xem ảnh nhìn gần" : "Xem hình gốc"} aria-pressed={wholeIsBig} disabled={active !== null} onClick={() => setSwapped((value) => !value)}><ImageIcon size={15} aria-hidden="true" />{wholeIsBig ? "Xem ảnh nhìn gần" : "Xem hình gốc"}</button>}
          {!compact && labels.length > 1 && (
            <ul className="gp-chips" aria-label="Các bộ phận">
              {labels.map((label, i) => (
                <li key={label} className={active && active !== label ? "is-dim" : undefined}>
                  <b style={{ background: ringColor(marks.find((mark) => mark.label === label)!, marks) }}>{i + 1}</b>{label}
                </li>
              ))}
            </ul>
          )}
        </div>
      ) : null}
      <h3 className="gl-label">{active ?? step.term_vi}</h3>
      <p className="gl-sub">{step.callout_vi}</p>
      <div className="gl-actions">
        <Button size="sm" variant="primary" iconLeft={playing ? <Pause size={16} aria-hidden="true" /> : <Play size={16} aria-hidden="true" />}
          onClick={() => (playing ? halt() : void tell())}>{playing ? "Dừng" : "Phát"}</Button>
        {total > 0 ? (
          <Button size="sm" iconLeft={showClip ? <ImageIcon size={16} aria-hidden="true" /> : <Video size={16} aria-hidden="true" />}
            onClick={() => { halt(); if (showClip) setSeeingPhoto(true); else { setSeeingPhoto(false); setSpoken(true); } }}>{showClip ? "Xem hình" : `Xem clip (${total})`}</Button>
        ) : null}
        {total > 1 && showClip ? <Button size="sm" onClick={() => setClipAt((at + 1) % total)}>Clip khác</Button> : null}
      </div>
      {(readAloudHost ? createPortal(<details className="gp-more gp-read-cards" open>
        <summary>Lời đọc của bước {step.step_index}</summary>
        <ul className="gp-lines">
          {SECTIONS.map(({ key, slot, label, purpose }) => {
            const text = step.knowledge[key as "core_vi" | "more_vi" | "challenge_vi" | "answer_vi"] ?? "";
            if (!text) return null;
            return <li key={key}><div className="gp-line-head"><b>{label}</b><button type="button" className="gp-say" aria-label={`Nghe ${label.toLowerCase()}`} onClick={() => void sayOne(slot, text)}><Volume2 size={15} aria-hidden="true" /></button></div><span>{text}</span><small className="gp-purpose">{purpose}</small></li>;
          })}
        </ul>
      </details>, readAloudHost) : !compact && <details className="gp-more" open>
        <summary>Lời đọc</summary>
        <ul className="gp-lines">
          {SECTIONS.map(({ key, slot, label, purpose }) => {
            const text = step.knowledge[key as "core_vi" | "more_vi" | "challenge_vi" | "answer_vi"] ?? "";
            if (!text) return null;
            return (
              <li key={key}>
                <div className="gp-line-head">
                  <b>{label}</b>
                  <button type="button" className="gp-say" aria-label={`Nghe ${label.toLowerCase()}`} onClick={() => void sayOne(slot, text)}><Volume2 size={14} aria-hidden="true" /></button>
                </div>
                <small className="gp-purpose">{purpose}</small>
                <span>{text}</span>
              </li>
            );
          })}
        </ul>
      </details>)}
    </div>
  );
}
