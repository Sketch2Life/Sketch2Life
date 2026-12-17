import { useCallback, useEffect, useRef, useState } from "react";
import { guideApi, type VoiceOption } from "./guideApi";

export interface LiveVoice {
  options: VoiceOption[];
  voiceId: string;
  setVoiceId: (id: string) => void;
  /** Reads the text now in the chosen cloud voice. Resolves true when it played to the end or was stopped, false when the voice is unavailable. */
  say: (text: string) => Promise<boolean>;
  stop: () => void;
  busy: boolean;
}

/** The teacher's listen-now voice: types a sentence, hears it at once, nothing saved. Empty options means no cloud voice is switched on. */
export function useLiveVoice(): LiveVoice {
  const [options, setOptions] = useState<VoiceOption[]>([]);
  const [voiceId, setVoiceId] = useState("");
  const [busy, setBusy] = useState(false);
  const player = useRef<HTMLAudioElement | null>(null);
  const cache = useRef(new Map<string, string>());
  const turn = useRef(0);

  useEffect(() => {
    let live = true;
    guideApi.voices().then((reply) => {
      if (!live) return;
      const found = reply.preview_voices ?? [];
      setOptions(found);
      setVoiceId((now) => now || found[0]?.voice_id || "");
    }).catch(() => undefined);
    return () => { live = false; };
  }, []);

  const stop = useCallback(() => { turn.current += 1; player.current?.pause(); player.current = null; setBusy(false); }, []);
  useEffect(() => () => { stop(); cache.current.forEach((url) => URL.revokeObjectURL(url)); }, [stop]);

  const say = useCallback(async (text: string): Promise<boolean> => {
    if (!voiceId || !text.trim()) return false;
    stop();
    const mine = turn.current;
    const key = `${voiceId}|${text}`;
    setBusy(true);
    try {
      let url = cache.current.get(key);
      if (!url) { url = await guideApi.speak(text, voiceId); cache.current.set(key, url); }
      if (turn.current !== mine) return true;
      const audio = new Audio(url);
      player.current = audio;
      await new Promise<void>((resolve) => { audio.onended = () => resolve(); audio.onerror = () => resolve(); audio.play().catch(() => resolve()); });
      return true;
    } catch { return false; } finally { if (turn.current === mine) setBusy(false); }
  }, [voiceId, stop]);

  return { options, voiceId, setVoiceId, say, stop, busy };
}
