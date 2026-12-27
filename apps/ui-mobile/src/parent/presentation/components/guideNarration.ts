import { Audio } from 'expo-av';
import * as FileSystem from 'expo-file-system';
import { useEffect, useState } from 'react';
import { guideNarrationClips } from './guideNarrationClips';

const preference = FileSystem.documentDirectory && FileSystem.documentDirectory + 'guide-muted.txt';
let saving = Promise.resolve();

export async function readMuted(): Promise<boolean> {
  await saving;
  if (!preference) return false;
  return FileSystem.readAsStringAsync(preference).then(value => value === '1', () => false);
}

export function saveMuted(muted: boolean): Promise<void> {
  if (preference) {
    saving = saving.then(() => FileSystem.writeAsStringAsync(preference, muted ? '1' : '0'))
      .catch(() => undefined);
  }
  return saving;
}

export function narrationKey(subject?: string, digest?: string | null, step?: number) {
  if (!subject || !digest || !/^[a-f0-9]{64}$/.test(digest) || !step) return undefined;
  return `${subject}.${digest.slice(0, 12)}.${String(step).padStart(2, '0')}`;
}

// Serialize native operations across rapid replays and screen remounts.
// A superseded load must never start playing after mute or unmount.
let revision = 0;
let pending = Promise.resolve();
let active: Audio.Sound | undefined;

export function playNarration(key?: string, muted = false): Promise<void> {
  const request = ++revision;
  const clip = !muted && key ? guideNarrationClips[key] : undefined;
  pending = pending.then(async () => {
    if (active) {
      const previous = active;
      active = undefined;
      await previous.unloadAsync();
    }
    if (!clip || request !== revision) return;
    const { sound } = await Audio.Sound.createAsync(clip.asset, { shouldPlay: false });
    if (request !== revision) {
      await sound.unloadAsync();
      return;
    }
    active = sound;
    await sound.playAsync();
  }).catch(() => undefined);
  return pending;
}

export function useGuideNarration(enabled: boolean, key?: string) {
  const [muted, setMuted] = useState<boolean | null>(null);
  useEffect(() => {
    if (!enabled) return;
    let current = true;
    void readMuted().then(value => { if (current) setMuted(value); });
    return () => { current = false; };
  }, [enabled]);

  useEffect(() => {
    if (!enabled || muted === null) return;
    void playNarration(key, muted);
    return () => { void playNarration(); };
  }, [enabled, key, muted]);

  return {
    muted,
    toggle() {
      if (muted === null) return;
      setMuted(!muted);
      void saveMuted(!muted);
    },
    replay() {
      if (enabled && muted === false) void playNarration(key);
    },
  };
}
