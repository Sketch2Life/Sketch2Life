/**
 * A very small host for rendering real app components in vitest without a React renderer package.
 * It replaces only the hooks (`useState`, `useRef`, `useEffect`, `useMemo`, `useCallback`); elements stay
 * real React elements. Function components are called with per-position hook slots, string element types
 * (the mocked native primitives) become tree nodes. Context reads use the default value only; this host
 * does not implement providers, scheduling priorities or class components.
 */
import type { ReactElement, ReactNode } from 'react';

type Effect = { deps: readonly unknown[] | undefined; cleanup?: (() => void) | void; pending?: () => void | (() => void) };
type Instance = { slots: unknown[]; cursor: number };

export type HostNode = { type: string; props: Record<string, unknown>; children: Array<HostNode | string> };

let current: Instance | null = null;
let dirty = false;

function slot<T>(create: () => T): { value: T; index: number; owner: Instance } {
  if (!current) throw new Error('A hook ran outside the test host.');
  const owner = current;
  const index = owner.cursor++;
  if (!(index in owner.slots)) owner.slots[index] = create();
  return { value: owner.slots[index] as T, index, owner };
}

const changed = (before: readonly unknown[] | undefined, after: readonly unknown[] | undefined) =>
  !before || !after || before.length !== after.length || after.some((item, index) => !Object.is(item, before[index]));

export const hooks = {
  useState<T>(initial: T | (() => T)) {
    const { value } = slot(() => {
      const state = {
        value: typeof initial === 'function' ? (initial as () => T)() : initial,
        set(next: T | ((previous: T) => T)) {
          const resolved = typeof next === 'function' ? (next as (previous: T) => T)(state.value) : next;
          if (Object.is(resolved, state.value)) return;
          state.value = resolved;
          dirty = true;
        },
      };
      return state;
    });
    return [value.value, value.set] as const;
  },
  useRef<T>(initial: T) {
    return slot(() => ({ current: initial })).value;
  },
  useEffect(run: () => void | (() => void), deps?: readonly unknown[]) {
    const { value, owner, index } = slot<Effect>(() => ({ deps: undefined, pending: run }));
    if (value.pending !== run && changed(value.deps, deps)) value.pending = run;
    (owner.slots[index] as Effect).deps = deps;
  },
  useMemo<T>(create: () => T, deps: readonly unknown[]) {
    const { value } = slot(() => ({ deps, result: create() }));
    if (changed(value.deps, deps)) Object.assign(value, { deps, result: create() });
    return value.result;
  },
  useCallback<T>(callback: T, deps: readonly unknown[]) {
    return hooks.useMemo(() => callback, deps);
  },
  useContext<T>(context: { _currentValue: T }): T {
    return context._currentValue;
  },
};

const isEffect = (value: unknown): value is Effect => typeof value === 'object' && value !== null && 'deps' in value && !('result' in value);

export function createHost(root: () => ReactElement) {
  const instances = new Map<string, Instance>();
  let tree: Array<HostNode | string> = [];

  function expand(node: ReactNode, path: string, seen: Set<string>): Array<HostNode | string> {
    if (node === null || node === undefined || typeof node === 'boolean') return [];
    if (typeof node === 'string' || typeof node === 'number') return [String(node)];
    if (Array.isArray(node)) {
      return node.flatMap((child, index) => expand(child, `${path}/${(child as ReactElement)?.key ?? index}`, seen));
    }
    const element = node as ReactElement<Record<string, unknown>>;
    const type = element.type as unknown;
    if (typeof type === 'function') {
      const id = `${path}:${type.name}`;
      let instance = instances.get(id);
      if (!instance) instances.set(id, instance = { slots: [], cursor: 0 });
      seen.add(id);
      instance.cursor = 0;
      const previous = current;
      current = instance;
      let output: ReactNode;
      try {
        output = (type as (props: unknown) => ReactNode)(element.props);
      } finally {
        current = previous;
      }
      return expand(output, `${id}>`, seen);
    }
    const children = element.props.children as ReactNode;
    if (typeof type === 'string') return [{ type, props: element.props, children: expand(children, `${path}.${type}`, seen) }];
    if (typeof type === 'symbol') return expand(children, `${path}.f`, seen);
    throw new Error(`The test host cannot render this element type: ${String(type)}`);
  }

  function renderOnce(): void {
    dirty = false;
    const seen = new Set<string>();
    tree = expand(root(), 'root', seen);
    for (const [id, instance] of instances) {
      if (seen.has(id)) continue;
      instance.slots.filter(isEffect).forEach((effect) => effect.cleanup?.());
      instances.delete(id);
    }
    for (const instance of instances.values()) {
      for (const effect of instance.slots.filter(isEffect)) {
        const run = effect.pending;
        if (!run) continue;
        effect.pending = undefined;
        effect.cleanup?.();
        effect.cleanup = run();
      }
    }
  }

  function render(): void {
    for (let pass = 0; pass < 25; pass += 1) {
      renderOnce();
      if (!dirty) return;
    }
    throw new Error('The screen did not settle.');
  }

  /** Lets pending promises and the renders they cause finish. */
  async function settle(): Promise<void> {
    for (let turn = 0; turn < 5; turn += 1) {
      await new Promise((resolve) => setTimeout(resolve, 0));
      if (dirty) render();
    }
  }

  function nodes(list: Array<HostNode | string> = tree): HostNode[] {
    return list.flatMap((item) => (typeof item === 'string' ? [] : [item, ...nodes(item.children)]));
  }

  const textOf = (list: Array<HostNode | string>): string =>
    list.map((item) => (typeof item === 'string' ? item : textOf(item.children))).join(' ');

  function control(label: string): HostNode | undefined {
    return nodes().find((node) => node.type === 'TouchableOpacity'
      && (node.props.accessibilityLabel === label || textOf(node.children).trim() === label));
  }

  /** Presses like a finger: a missing control fails the test, a disabled one does nothing. */
  async function press(label: string): Promise<'pressed' | 'disabled'> {
    render();
    const target = control(label);
    if (!target) throw new Error(`No control "${label}" on screen. Screen text: ${textOf(tree)}`);
    if (target.props.disabled) return 'disabled';
    (target.props.onPress as () => void)();
    render();
    await settle();
    return 'pressed';
  }

  return { render, settle, press, control, nodes: () => nodes(), text: () => textOf(tree), textOf };
}
