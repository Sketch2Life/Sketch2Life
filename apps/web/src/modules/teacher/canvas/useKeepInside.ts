import { useLayoutEffect, type RefObject } from "react";

const EDGE = 8;

/** The `popover` value of a menu that goes to the top layer; absent where the browser has no top layer (and in jsdom). */
export const topLayer = () => (typeof HTMLElement !== "undefined" && "showPopover" in HTMLElement.prototype ? "manual" as const : undefined);

/** Puts a top-layer panel under its button (`align`: which edges line up), or above it when only there it fits. */
function hang(el: HTMLElement, button: HTMLElement, align: "left" | "right") {
  const from = button.getBoundingClientRect();
  const { width, height } = el.getBoundingClientRect();
  const below = from.bottom + 6;
  const above = from.top - 6 - height;
  Object.assign(el.style, {
    right: "auto", bottom: "auto",
    left: `${align === "right" ? from.right - width : from.left}px`,
    top: `${below + height > window.innerHeight - EDGE && above >= EDGE ? above : below}px`,
  });
}

/**
 * Keeps an open menu panel inside the window on every side, again whenever its content or the window changes size.
 * A panel with the `popover` attribute is first put in the top layer, and hung on `anchor` there.
 * `open`: falsy when closed; a new value places it again.
 */
export function useKeepInside(panel: RefObject<HTMLElement | null>, open: unknown, anchor?: RefObject<HTMLElement | null>, align: "left" | "right" = "left"): void {
  useLayoutEffect(() => {
    const el = panel.current;
    if (!open || !el) return undefined;
    if (el.hasAttribute("popover")) el.showPopover?.();
    const place = () => {
      Object.assign(el.style, { marginLeft: "", marginTop: "", maxHeight: "" });
      if (anchor?.current && el.hasAttribute("popover")) hang(el, anchor.current, align);
      let box = el.getBoundingClientRect();
      if (!box.width) return;
      const shift = Math.max(EDGE - box.left, Math.min(0, window.innerWidth - EDGE - box.right));
      if (shift) el.style.marginLeft = `${shift}px`;
      if (box.bottom <= window.innerHeight - EDGE && box.top >= EDGE) return;
      // Taller than the room: move up as far as needed, and scroll what still does not fit.
      const lift = Math.max(Math.min(0, window.innerHeight - EDGE - box.bottom), EDGE - box.top);
      if (lift) el.style.marginTop = `${lift}px`;
      box = el.getBoundingClientRect();
      // A panel hung by its bottom edge does not move with a margin: it is made shorter instead.
      if (box.bottom > window.innerHeight - EDGE) Object.assign(el.style, { maxHeight: `${window.innerHeight - EDGE - box.top}px`, overflowY: "auto" });
      else if (box.top < EDGE) Object.assign(el.style, { maxHeight: `${box.bottom - EDGE}px`, overflowY: "auto" });
    };
    place();
    window.addEventListener("resize", place);
    const sizes = typeof ResizeObserver === "function" ? new ResizeObserver(place) : null;
    sizes?.observe(el);
    return () => { window.removeEventListener("resize", place); sizes?.disconnect(); };
  }, [panel, open, anchor, align]);
}
