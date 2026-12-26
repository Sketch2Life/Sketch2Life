import { afterEach, expect, it, vi } from 'vitest';
import { narrationKey, playNarration, readMuted, saveMuted } from '../../../src/parent/presentation/components/guideNarration';

const native = vi.hoisted(() => ({ create: vi.fn(), read: vi.fn(), write: vi.fn() }));
vi.mock('expo-av', () => ({ Audio: { Sound: { createAsync: native.create } } }));
vi.mock('expo-file-system', () => ({
  documentDirectory: 'file:///device/',
  readAsStringAsync: native.read,
  writeAsStringAsync: native.write,
}));
vi.mock('../../../src/parent/presentation/components/guideNarrationClips', () => ({
  guideNarrationClips: { 'cat.aaaaaaaaaaaa.01': { asset: 7 } },
}));

const key = narrationKey('cat', 'a'.repeat(64), 1);
const sound = () => ({ playAsync: vi.fn(), unloadAsync: vi.fn() });

afterEach(async () => {
  await playNarration();
  vi.resetAllMocks();
});

it('keys by recipe and step, restarts on replay and unloads on mute', async () => {
  expect(key).toBe('cat.aaaaaaaaaaaa.01');
  const first = sound();
  const second = sound();
  native.create.mockResolvedValueOnce({ sound: first }).mockResolvedValueOnce({ sound: second });
  await playNarration(key);
  expect(native.create).toHaveBeenCalledWith(7, { shouldPlay: false });
  expect(first.playAsync).toHaveBeenCalledOnce();
  expect(first.unloadAsync).not.toHaveBeenCalled();
  await playNarration(key);
  expect(first.unloadAsync).toHaveBeenCalledBefore(second.playAsync);
  await playNarration(key, true);
  expect(second.unloadAsync).toHaveBeenCalledOnce();
  expect(native.create).toHaveBeenCalledTimes(2);
});

it('stops when the next stage has no clip and stays silent for missing metadata', async () => {
  const current = sound();
  native.create.mockResolvedValue({ sound: current });
  await playNarration(key);
  await playNarration(narrationKey('cat', 'a'.repeat(64), 2));
  await playNarration(narrationKey('cat', null, 1));
  expect(current.unloadAsync).toHaveBeenCalledOnce();
  expect(native.create).toHaveBeenCalledOnce();
});

it('discards an in-flight load on unmount', async () => {
  const late = sound();
  let finish!: () => void;
  native.create.mockImplementation(() => new Promise(resolve => {
    finish = () => resolve({ sound: late });
  }));
  const loading = playNarration(key);
  await Promise.resolve();
  const leaving = playNarration();
  finish();
  await Promise.all([loading, leaving]);
  expect(late.playAsync).not.toHaveBeenCalled();
  expect(late.unloadAsync).toHaveBeenCalledOnce();
});

it('starts with sound enabled and reads back a device mute preference', async () => {
  native.read.mockRejectedValueOnce(new Error('missing'));
  expect(await readMuted()).toBe(false);
  await saveMuted(true);
  expect(native.write).toHaveBeenCalledWith('file:///device/guide-muted.txt', '1');
  native.read.mockResolvedValueOnce('1');
  expect(await readMuted()).toBe(true);
});
