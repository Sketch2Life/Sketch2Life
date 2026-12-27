import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { BarRoom, useBarRoom } from "./bars/barParts";
import { barDensity } from "./useBarDensity";

const sides = (el: Element) => {
  const style = getComputedStyle(el);
  return [style.paddingLeft, style.paddingRight, style.borderLeftWidth, style.borderRightWidth]
    .reduce((sum, value) => sum + (parseFloat(value) || 0), 0);
};

/**
 * The one fixed-height (44px) bar above the slide. `children` are the controls of the selected kind; `actions` are
 * Vị trí and ⋯. Below 1024px the controls fold behind "Chỉnh sửa" (opened as a floating row under the bar, so nothing
 * moves) and only the actions stay in the bar.
 */
export function ContextBar({ kind, width, children, actions, idle }: {
  /** Nothing is picked: the bar keeps its row (the page must not jump) but is not shown. */
  idle?: boolean;
  kind: string; width: number; children: ReactNode; actions?: ReactNode;
}) {
  const density = barDensity(width);
  const folded = density === "min";
  const [open, setOpen] = useState(false);
  const toggle = useRef<HTMLButtonElement>(null);
  // A different selection starts folded again.
  useEffect(() => { setOpen(false); }, [kind]);
  const shown = !folded || open;
  const row = useRef<HTMLDivElement>(null);
  const controls = useRef<HTMLDivElement>(null);
  const beside = useRef<HTMLDivElement>(null);
  const estimate = useBarRoom();
  // The room the controls really have: the row's width less what stands beside them. null: nothing to measure.
  const [measured, setMeasured] = useState<number | null>(null);
  const hasActions = Boolean(actions);
  useLayoutEffect(() => {
    const el = row.current;
    if (!el) return undefined;
    const measure = () => {
      if (!el.clientWidth) { setMeasured(null); return; }
      const taken = folded ? 0 : beside.current?.offsetWidth ?? 0;
      const own = controls.current ? sides(controls.current) : 0;
      setMeasured(Math.max(0, el.clientWidth - sides(el) - taken - own));
    };
    measure();
    const sizes = typeof ResizeObserver === "function" ? new ResizeObserver(measure) : null;
    sizes?.observe(el);
    if (beside.current) sizes?.observe(beside.current);
    return () => sizes?.disconnect();
  }, [folded, shown, hasActions]);
  return <div ref={row} className="ed-canvas-ctx" data-testid="editor-ctxbar" data-kind={kind} data-density={density} data-idle={idle || undefined}
    onKeyDown={(event) => {
      if (event.key !== "Escape" || !folded || !open) return;
      event.preventDefault();
      event.stopPropagation();
      setOpen(false);
      toggle.current?.focus({ preventScroll: true });
    }}>
    {folded && <button ref={toggle} type="button" className="ed-canvas-bar__btn ed-canvas-bar__btn--text ed-context-toggle"
      aria-expanded={open} aria-label="Chỉnh sửa" onClick={() => setOpen((on) => !on)}>Chỉnh sửa</button>}
    {shown && <div ref={controls} className="ed-context-controls" data-collapsed={folded || undefined}>
      <BarRoom.Provider value={measured ?? estimate}>{children}</BarRoom.Provider>
    </div>}
    {actions && <div ref={beside} className="ed-context-actions" data-testid="editor-ctx-actions">{actions}</div>}
  </div>;
}
