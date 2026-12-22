/**
 * Outline icons for the slide editor chrome (FEAT-120 Task 21): 24-unit grid, stroke 1.75, drawn inline so the
 * editor adds no icon dependency. Always decorative: the button that holds one carries the Vietnamese name.
 */
import type { ReactNode } from "react";

const PATHS = {
  decks: <><rect x="3" y="3" width="18" height="18" rx="2" /><path d="M3 9h18M9 21V9" /></>,
  text: <path d="M5 6V4h14v2M12 4v16M9 20h6" />,
  image: <><rect x="3" y="3" width="18" height="18" rx="2" /><circle cx="9" cy="9" r="2" /><path d="m21 15-3.1-3.1a2 2 0 0 0-2.8 0L6 21" /></>,
  shapes: <><circle cx="7.5" cy="7.5" r="4.5" /><rect x="12" y="12" width="9" height="9" rx="1.5" /><path d="M16.5 3 20 9h-7z" /></>,
  video: <><rect x="2" y="5" width="15" height="14" rx="2" /><path d="m17 10 5-3v10l-5-3" /></>,
  widget: <><path d="M12 3 2 8l10 5 10-5-10-5Z" /><path d="M6 10.5V16c0 1.5 3 3 6 3s6-1.5 6-3v-5.5" /></>,
  copy: <><rect x="8" y="8" width="13" height="13" rx="2" /><path d="M4 16a2 2 0 0 1-1-1.7V5a2 2 0 0 1 2-2h9.3A2 2 0 0 1 16 4" /></>,
  lock: <><rect x="4" y="11" width="16" height="10" rx="2" /><path d="M8 11V7a4 4 0 0 1 8 0v4" /></>,
  unlock: <><rect x="4" y="11" width="16" height="10" rx="2" /><path d="M8 11V7a4 4 0 0 1 7.9-1" /></>,
  trash: <path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6M10 11v6M14 11v6" />,
  minus: <path d="M5 12h14" />,
  plus: <path d="M5 12h14M12 5v14" />,
  fit: <path d="M8 3H5a2 2 0 0 0-2 2v3M21 8V5a2 2 0 0 0-2-2h-3M3 16v3a2 2 0 0 0 2 2h3M16 21h3a2 2 0 0 0 2-2v-3" />,
  keyboard: <><rect x="2" y="6" width="20" height="12" rx="2" /><path d="M6 10h.01M10 10h.01M14 10h.01M18 10h.01M7 14h10" /></>,
  close: <path d="M18 6 6 18M6 6l12 12" />,
  alignLeft: <path d="M3 6h18M3 12h12M3 18h16" />,
  alignCenter: <path d="M3 6h18M6 12h12M4 18h16" />,
  alignRight: <path d="M3 6h18M9 12h12M5 18h16" />,
  up: <path d="m6 11 6-6 6 6M12 5v14" />,
  down: <path d="m6 13 6 6 6-6M12 19V5" />,
  top: <path d="M5 4h14M8 12l4-4 4 4M12 8v12" />,
  bottom: <path d="M5 20h14M8 12l4 4 4-4M12 16V4" />,
  edgeLeft: <><path d="M4 3v18" /><rect x="8" y="6" width="12" height="4" rx="1" /><rect x="8" y="14" width="7" height="4" rx="1" /></>,
  centerX: <><path d="M12 3v18" /><rect x="5" y="6" width="14" height="4" rx="1" /><rect x="8" y="14" width="8" height="4" rx="1" /></>,
  edgeRight: <><path d="M20 3v18" /><rect x="4" y="6" width="12" height="4" rx="1" /><rect x="9" y="14" width="7" height="4" rx="1" /></>,
  edgeTop: <><path d="M3 4h18" /><rect x="6" y="8" width="4" height="12" rx="1" /><rect x="14" y="8" width="4" height="7" rx="1" /></>,
  centerY: <><path d="M3 12h18" /><rect x="6" y="5" width="4" height="14" rx="1" /><rect x="14" y="8" width="4" height="8" rx="1" /></>,
  edgeBottom: <><path d="M3 20h18" /><rect x="6" y="4" width="4" height="12" rx="1" /><rect x="14" y="9" width="4" height="7" rx="1" /></>,
  spreadX: <><path d="M3 4v16M21 4v16" /><rect x="9" y="8" width="6" height="8" rx="1" /></>,
  spreadY: <><path d="M4 3h16M4 21h16" /><rect x="8" y="9" width="8" height="6" rx="1" /></>,
  position: <><rect x="3" y="3" width="18" height="18" rx="2" /><rect x="8" y="8" width="8" height="8" rx="1" /></>,
  replace: <><path d="M3 12a9 9 0 0 1 15.5-6.2L21 8M21 3v5h-5" /><path d="M21 12a9 9 0 0 1-15.5 6.2L3 16M3 21v-5h5" /></>,
  chevron: <path d="m6 9 6 6 6-6" />,
  crop: <path d="M6 2v14a2 2 0 0 0 2 2h14M2 6h14a2 2 0 0 1 2 2v14" />,
  flip: <path d="M12 3v18M8 8l-5 8h5V8ZM16 8l5 8h-5V8Z" />,
  radius: <path d="M4 20V12a8 8 0 0 1 8-8h8" />,
  border: <><rect x="3" y="3" width="18" height="18" rx="2" strokeWidth={3} /><rect x="8" y="8" width="8" height="8" rx="1" /></>,
  brush: <><rect x="3" y="3" width="14" height="6" rx="1" /><path d="M17 6h3v6h-9v3M9 15h4v6H9z" /></>,
  list: <path d="M9 6h12M9 12h12M9 18h12M4 6h.01M4 12h.01M4 18h.01" />,
  spacing: <path d="M11 6h10M11 12h10M11 18h10M5 4v16M2 7l3-3 3 3M2 17l3 3 3-3" />,
  effect: <path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3ZM19 16v5M16.5 18.5h5" />,
  opacity: <><circle cx="12" cy="12" r="9" /><path d="M12 3v18M12 8h7.5M12 12h9M12 16h7.5" /></>,
} satisfies Record<string, ReactNode>;

export type IconName = keyof typeof PATHS;

export function Icon({ name, size = 20 }: { name: IconName; size?: number }) {
  return (
    <svg
      aria-hidden="true"
      focusable="false"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.75}
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {PATHS[name]}
    </svg>
  );
}
