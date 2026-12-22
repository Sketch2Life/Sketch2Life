import { useEffect, useRef, useState, type ReactNode } from "react";
import { topLayer, useKeepInside } from "./useKeepInside";

export interface OverflowAction { id: string; label: string; run(): void; disabled?: boolean }

export function OverflowMenu({ label, menuLabel = label, icon, items, disabled, testId }: {
  label: string; menuLabel?: string; icon: ReactNode; items: OverflowAction[]; disabled?: boolean; testId?: string;
}) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const menu = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  // In the top layer (nothing clips or covers it): under its button, or above it when there is no room below.
  useKeepInside(menu, open && !disabled, trigger, "right");
  const close = () => {
    setOpen(false);
    trigger.current?.focus({ preventScroll: true });
  };
  useEffect(() => {
    if (!open) return;
    const outside = (event: Event) => { if (!root.current?.contains(event.target as Node)) setOpen(false); };
    root.current?.querySelector<HTMLElement>('[role="menuitem"]:not(:disabled)')?.focus({ preventScroll: true });
    document.addEventListener("pointerdown", outside, true);
    return () => document.removeEventListener("pointerdown", outside, true);
  }, [open]);
  return <div className="ed-shell-tools" ref={root} onBlur={(event) => {
    if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setOpen(false);
  }} onKeyDown={(event) => {
    if (!open) return;
    if (event.key === "Escape") {
      event.preventDefault();
      event.stopPropagation();
      close();
    } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      const actions = Array.from(root.current?.querySelectorAll<HTMLElement>('[role="menuitem"]:not(:disabled)') ?? []);
      if (!actions.length) return;
      event.preventDefault();
      const index = actions.indexOf(document.activeElement as HTMLElement);
      actions[(index + (event.key === "ArrowDown" ? 1 : -1) + actions.length) % actions.length].focus();
    }
  }}>
    <button ref={trigger} type="button" data-testid={testId} className="ed-shell-btn ed-shell-tools__btn"
      aria-label={label} aria-haspopup="menu" aria-expanded={open} disabled={disabled} onClick={() => setOpen(!open)}>{icon}</button>
    {open && !disabled && <div ref={menu} popover={topLayer()} className="ed-shell-tools__menu" role="menu" aria-label={menuLabel}>
      {items.map((item) => <button key={item.id} type="button" role="menuitem" disabled={item.disabled}
        onClick={() => { close(); item.run(); }}>{item.label}</button>)}
    </div>}
  </div>;
}
