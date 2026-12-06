import React from 'react';
import { describe, expect, it, vi } from 'vitest';

vi.mock('react', async (importOriginal) => {
  const actual = await importOriginal<Record<string, unknown>>();
  const { hooks } = await import('./support/hookHost');
  return { ...actual, ...hooks, default: { ...(actual.default as object ?? actual), ...hooks } };
});

import type { ParentApplicationModule } from '../src/parent/application/ports/ParentApplicationModule';
import { useChildNotes, type ChildNotesState } from '../src/parent/presentation/navigation/useChildNotes';
import { createHost } from './support/hookHost';

function setup(overrides: Record<string, unknown> = {}) {
  const family = {
    getSupportNeeds: vi.fn(async () => ({ revision: 0, category: null, note: null })),
    listContextEntries: vi.fn(async () => ({ context_entries: [] })),
    saveSupportNeeds: vi.fn(async () => ({ revision: 1 })),
    addContextEntry: vi.fn(async () => ({ context_entry_id: 'synthetic-entry', short_text: 'Synthetic note' })),
    ...overrides,
  };
  let profile = 'synthetic-profile';
  let state: ChildNotesState;
  const app = { family } as unknown as ParentApplicationModule;
  function Probe() { state = useChildNotes(app, profile); return null; }
  const host = createHost(() => React.createElement(Probe));
  host.render();
  return { family, host, state: () => state!, changeProfile: (id: string) => { profile = id; host.render(); } };
}

describe('Parent notes with partially available APIs', () => {
  it('keeps ordinary notes usable when encrypted support needs is unavailable, and blocks support writes', async () => {
    const check = setup({ getSupportNeeds: vi.fn(async () => { throw { status: 503, code: 'SUPPORT_NEEDS_UNAVAILABLE' }; }) });
    await check.host.settle();
    expect(check.state()).toMatchObject({ loaded: true, supportLoaded: false, entriesLoaded: true, error: '' });
    expect(check.state().supportError).not.toBe('');
    check.state().setCategory('Synthetic support');
    check.state().setEntryText('Synthetic note');
    check.host.render();
    check.state().saveSupport();
    check.state().addEntry();
    await check.host.settle();
    expect(check.family.saveSupportNeeds).not.toHaveBeenCalled();
    expect(check.family.addContextEntry).toHaveBeenCalledWith('synthetic-profile', 'OBSERVATION', 'Synthetic note');
    expect(check.state().entries).toHaveLength(1);
  });

  it('keeps support editing available when ordinary notes cannot load', async () => {
    const check = setup({ listContextEntries: vi.fn(async () => { throw { status: 503 }; }) });
    await check.host.settle();
    expect(check.state()).toMatchObject({ supportLoaded: true, entriesLoaded: false, canAddEntry: false });
    expect(check.state().entriesError).not.toBe('');
    check.state().setCategory('Synthetic support');
    check.host.render();
    check.state().saveSupport();
    await check.host.settle();
    expect(check.family.saveSupportNeeds).toHaveBeenCalled();
  });

  it('discards a late response for the previous child', async () => {
    let finish: (value: unknown) => void = () => undefined;
    const check = setup({ listContextEntries: vi.fn()
      .mockImplementationOnce(() => new Promise((resolve) => { finish = resolve; }))
      .mockResolvedValue({ context_entries: [] }) });
    check.changeProfile('synthetic-other-profile');
    await check.host.settle();
    finish({ context_entries: [{ context_entry_id: 'old-child-entry' }] });
    await check.host.settle();
    expect(check.state().entries).toEqual([]);
  });

  it('does not append a saved note to another child after switching profiles', async () => {
    let finish: (value: unknown) => void = () => undefined;
    const check = setup({ addContextEntry: vi.fn(() => new Promise((resolve) => { finish = resolve; })) });
    await check.host.settle();
    check.state().setEntryText('Synthetic note');
    check.host.render();
    check.state().addEntry();
    check.changeProfile('synthetic-other-profile');
    await check.host.settle();
    finish({ context_entry_id: 'old-child-write', short_text: 'Synthetic note' });
    await check.host.settle();
    expect(check.state().entries).toEqual([]);
  });
});
