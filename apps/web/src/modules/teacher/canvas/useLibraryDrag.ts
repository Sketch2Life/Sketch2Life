import { useEffect, useRef, useSyncExternalStore, type MouseEvent, type PointerEvent as ReactPointerEvent } from "react";
import { beginLibraryDrag, endLibraryDrag, getDragSession, subscribeDrag, updateLibraryDrag } from "./libraryDrag";
import type { LibraryItem } from "./panel/panelItems";

export function useLibraryDrag(item: LibraryItem, { onClickAdd, disabled, dragDisabled }: {
  onClickAdd(item: LibraryItem): void; disabled?: boolean;
  /** The item still answers a click, but cannot be dragged (for example a browse tile on a slide that takes no drops). */
  dragDisabled?: boolean;
}) {
  const cleanup = useRef<(() => void) | null>(null);
  const suppressClick = useRef(false);
  const dragging = useSyncExternalStore(subscribeDrag, () => getDragSession()?.item === item, () => false);
  useEffect(() => () => cleanup.current?.(), [disabled, item]);

  const onPointerDown = (start: ReactPointerEvent<HTMLButtonElement>) => {
    if (disabled || dragDisabled || start.button !== 0 || getDragSession()) return;
    cleanup.current?.();
    suppressClick.current = false;
    const { pointerId, clientX, clientY, pointerType } = start;
    const originTime = Date.now();
    let active = false;
    const finish = () => {
      window.removeEventListener("pointermove", move, true);
      window.removeEventListener("pointerup", up, true);
      window.removeEventListener("pointercancel", cancel, true);
      window.removeEventListener("keydown", key, true);
      window.removeEventListener("touchmove", touchMove, true);
      window.removeEventListener("blur", finish);
      if (active) endLibraryDrag();
      cleanup.current = null;
    };
    const move = (event: PointerEvent) => {
      if (event.pointerId !== pointerId) return;
      if (!active) {
        if (Math.hypot(event.clientX - clientX, event.clientY - clientY) < 4) return;
        if (pointerType === "touch" && Date.now() - originTime < 150) return;
        active = true;
        suppressClick.current = true;
        beginLibraryDrag(item, event);
      }
      event.preventDefault();
      updateLibraryDrag(event);
    };
    // The panel scrolls by finger (touch-action: pan-y). After a 150ms hold the touchmove is cancelled, so the browser
    // does not turn the move into a scroll (and a pointercancel) and the drag runs.
    const touchMove = (event: Event) => { if (Date.now() - originTime >= 150 && event.cancelable) event.preventDefault(); };
    const up = (event: PointerEvent) => {
      if (event.pointerId !== pointerId) return;
      if (active) updateLibraryDrag(event, true);
      finish();
    };
    const cancel = (event: PointerEvent) => { if (event.pointerId === pointerId) finish(); };
    const key = (event: KeyboardEvent) => {
      if (event.key !== "Escape" || !active) return;
      event.preventDefault();
      event.stopImmediatePropagation();
      finish();
    };
    cleanup.current = finish;
    window.addEventListener("pointermove", move, { capture: true, passive: false });
    window.addEventListener("pointerup", up, true);
    window.addEventListener("pointercancel", cancel, true);
    window.addEventListener("keydown", key, true);
    if (pointerType === "touch") window.addEventListener("touchmove", touchMove, { capture: true, passive: false });
    window.addEventListener("blur", finish);
  };
  const onClick = (event: MouseEvent<HTMLButtonElement>) => {
    if (disabled || (suppressClick.current && event.detail !== 0)) {
      suppressClick.current = false;
      return;
    }
    // The second click of a double click is not a second request.
    if (event.detail > 1) return;
    onClickAdd(item);
    event.currentTarget.focus({ preventScroll: true });
  };
  // Enter and Space use the button's native click, including assistive technology activation.
  return { handlers: { onPointerDown, onClick }, dragging };
}
