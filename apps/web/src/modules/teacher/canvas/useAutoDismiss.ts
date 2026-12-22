import { useEffect, useRef, useState } from "react";

/** How long a short message stays. */
export const NOTICE_MS = 5000;

/**
 * Clears `message` after a while, not while the pointer or the focus is on it (spread the result onto the message).
 * The full time starts again when it is left.
 */
export function useAutoDismiss(message: string | null, clear: () => void) {
  const [held, setHeld] = useState(false);
  const latest = useRef(clear);
  latest.current = clear;
  useEffect(() => {
    if (!message) { setHeld(false); return undefined; }
    if (held) return undefined;
    const timer = setTimeout(() => latest.current(), NOTICE_MS);
    return () => clearTimeout(timer);
  }, [message, held]);
  const hold = () => setHeld(true);
  const release = () => setHeld(false);
  return { onPointerEnter: hold, onPointerLeave: release, onFocus: hold, onBlur: release };
}
