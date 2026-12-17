import { useEffect, useRef, useState } from "react";
import { Play } from "lucide-react";
import { Button, FormField } from "../ui";
import { guideApi, type AudioState, type GuideDoc, type VoiceState } from "./guideApi";

interface Props {
  doc: GuideDoc;
  onChange: (next: GuideDoc) => void;
  onError: (text: string) => void;
  voice?: VoiceState;
  guideId?: string;
  /** A platform admin also sets the voice the system guides are read in. */
  isAdmin?: boolean;
  busy: boolean;
}

const SAMPLE = "Xin chào các bạn nhỏ. Hôm nay mình cùng vẽ nào.";
const POLL_MS = 4000;
const WAIT_MS = 60000;

export const audioLine = (audio: AudioState) =>
  audio.pending > 0 ? `Đang tạo giọng: ${audio.ready}/${audio.total} câu đã xong`
    : audio.failed > 0 ? `${audio.failed} câu chưa tạo được giọng, hãy lưu lại để thử lại`
      : `Đủ giọng đọc: ${audio.ready}/${audio.total} câu`;

/** Which voice reads the guide, how far the voices are made, and a sentence to listen to before saving. */
export function GuideVoicePanel({ doc, onChange, onError, voice, guideId, isAdmin, busy }: Props) {
  const [audio, setAudio] = useState<AudioState | undefined>(voice?.audio);
  const [text, setText] = useState(SAMPLE);
  const [listening, setListening] = useState(false);
  const [systemVoice, setSystemVoice] = useState<string | null>(null);
  const alive = useRef(true);
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);
  useEffect(() => { setAudio(voice?.audio); }, [voice]);

  // While clips are being made, look again now and then; the worker writes them in the background.
  useEffect(() => {
    if (!audio || audio.pending === 0) return;
    const timer = window.setInterval(() => {
      guideApi.voiceStatus(doc.subject_id, guideId).then((next) => { if (alive.current) setAudio(next.audio); }).catch(() => undefined);
    }, POLL_MS);
    return () => window.clearInterval(timer);
  }, [audio, doc.subject_id, guideId]);

  if (!voice) return null;
  const chosen = doc.voice_id ?? voice.voice_id;
  const label = (id: string) => voice.voices.find((item) => item.voice_id === id)?.label_vi ?? id;

  const listen = async () => {
    setListening(true);
    try {
      const asked = await guideApi.previewVoice(text.trim(), chosen);
      if (asked.state === "off") { onError("Máy chủ chưa bật tạo giọng đọc."); return; }
      const until = Date.now() + WAIT_MS;
      for (;;) {
        try {
          const url = await guideApi.audioUrl(asked.clip_id);
          await new Audio(url).play();
          return;
        } catch {
          if (Date.now() > until || !alive.current) { onError("Giọng chưa tạo xong, thử lại sau ít phút."); return; }
          await new Promise((resolve) => window.setTimeout(resolve, 1500));
        }
      }
    } catch (cause) { onError(cause instanceof Error ? cause.message : "Không nghe thử được."); }
    finally { if (alive.current) setListening(false); }
  };
  const setDefault = async (voiceId: string) => {
    try { setSystemVoice(await guideApi.setDefaultVoice(voiceId)); } catch (cause) { onError(cause instanceof Error ? cause.message : "Không đổi được giọng của hệ thống."); }
  };

  return (
    <section className="gs-card" aria-label="Giọng đọc">
      <header><h3>Giọng đọc</h3></header>
      <div className="gs-body">
        <FormField label="Giọng đọc của bài này">
          <select className="cozy-input" value={chosen} disabled={busy}
            onChange={(event) => onChange({ ...doc, voice_id: event.target.value })}>
            {voice.voices.map((item) => <option key={item.voice_id} value={item.voice_id}>{item.label_vi}</option>)}
          </select>
        </FormField>
        {audio && <p className={`gs-note gv-state${audio.failed ? " is-bad" : ""}`} role="status">{audioLine(audio)}</p>}
        <FormField label="Câu nghe thử">
          <input className="cozy-input" value={text} maxLength={300} onChange={(event) => setText(event.target.value)} />
        </FormField>
        <Button size="sm" iconLeft={<Play size={14} aria-hidden="true" />} onClick={listen} disabled={listening || !text.trim()}>
          {listening ? "Đang tạo…" : `Nghe thử bằng giọng ${label(chosen).split(" — ")[0]}`}
        </Button>
        <p className="gs-note">Gõ chữ mới ở các bước rồi bấm Lưu, giọng đọc tự được tạo ở nền. Bé nghe giọng đã chọn.</p>
        {isAdmin && (
          <FormField label="Giọng mặc định của hệ thống (các bản chưa chọn giọng)">
            <select className="cozy-input" value={systemVoice ?? voice.voice_id} disabled={busy} onChange={(event) => void setDefault(event.target.value)}>
              {voice.voices.map((item) => <option key={item.voice_id} value={item.voice_id}>{item.label_vi}</option>)}
            </select>
          </FormField>
        )}
      </div>
    </section>
  );
}
