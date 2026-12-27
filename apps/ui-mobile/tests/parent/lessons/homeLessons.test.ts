import React from 'react';
import { expect, it, vi } from 'vitest';
import type { ParentApplicationModule } from '../../../src/parent/application/ports/ParentApplicationModule';
import { useHomeLessons } from '../../../src/parent/presentation/navigation/useHomeLessons';
import { createHost } from '../../support/hookHost';

vi.mock('react', async (importOriginal) => {
  const actual = await importOriginal<Record<string, unknown>>();
  const { hooks } = await import('../../support/hookHost');
  return { ...actual, ...hooks, default: { ...(actual.default as object ?? actual), ...hooks } };
});

it('shows loading, recovers on retry and hides the last account’s lessons', async () => {
  const list = vi.fn().mockRejectedValueOnce(new Error('offline'))
    .mockResolvedValue({ items: [{ access_source: 'SHARED' }, { access_source: 'PRIVATE' }] });
  const app = { lessons: { list } } as unknown as ParentApplicationModule;
  let state!: ReturnType<typeof useHomeLessons>;
  let owner = 'first';
  function Probe() { state = useHomeLessons(app, true, owner); return null; }
  const host = createHost(() => React.createElement(Probe));
  host.render();
  expect(state.status).toBe('loading');
  await host.settle();
  expect(state.status).toBe('error');
  state.retry();
  await host.settle();
  expect(state.status).toBe('ready');
  expect(state.items).toEqual([{ access_source: 'SHARED' }]);
  owner = 'second';
  host.render();
  expect(state.items).toEqual([]);
});
