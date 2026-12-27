import { cloneElement, useEffect, useId, useRef, useState, type HTMLAttributes, type ReactElement } from "react";

export function Tooltip({ label, shortcut, side = "bottom", hidden, children }: {
  label: string; shortcut?: string; side?: "bottom" | "right"; /** While the button's own menu is open. */ hidden?: boolean; children: ReactElement<HTMLAttributes<HTMLElement>>;
}) {
  const id = useId();
  const [open, setOpen] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const hide = () => { clearTimeout(timer.current); setOpen(false); };
  useEffect(() => () => clearTimeout(timer.current), []);
  useEffect(() => { if (hidden) { clearTimeout(timer.current); setOpen(false); } }, [hidden]);
  const props = children.props;
  return <span className="ed-tooltip-anchor">
    {cloneElement(children, {
      "aria-describedby": [props["aria-describedby"], open ? id : undefined].filter(Boolean).join(" ") || undefined,
      onMouseEnter(event) {
        props.onMouseEnter?.(event);
        clearTimeout(timer.current);
        timer.current = setTimeout(() => setOpen(true), 500);
      },
      onMouseLeave(event) { props.onMouseLeave?.(event); hide(); },
      onFocus(event) {
        props.onFocus?.(event);
        // Focus coming back from the button's own menu is not a request for its name.
        const from = event.relatedTarget as Node | null;
        if (from && event.currentTarget.closest(".ed-canvas-pop")?.contains(from)) return;
        if (event.currentTarget.matches(":focus-visible") || document.activeElement !== event.currentTarget) setOpen(true);
      },
      onBlur(event) { props.onBlur?.(event); hide(); },
      onKeyDown(event) {
        props.onKeyDown?.(event);
        if (event.key !== "Escape" || !open || event.defaultPrevented) return;
        event.preventDefault();
        event.stopPropagation();
        hide();
      },
    })}
    {open && !hidden && <span role="tooltip" id={id} className="ed-tooltip" data-side={side}>{label}{shortcut ? ` (${shortcut})` : ""}</span>}
  </span>;
}
