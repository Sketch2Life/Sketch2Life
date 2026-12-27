/** Where the floating bar of a selection goes: the spot around it that covers the other elements least. Screen px. */
export interface Area { left: number; top: number; right: number; bottom: number }

const GAP = 10;
/** Konva's rotate handle sits 50px above the selection box: the bar goes above it, never on it. */
const ROTATE_HANDLE = 50 + 6;

const covered = (a: Area, b: Area) => Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left)) * Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top));

/** `left` is the bar's centre, `top` its upper edge. Order of preference on a tie: above, below, right, left. */
export function placeMini(box: Area, others: readonly Area[], room: Area, size: { w: number; h: number }): { left: number; top: number } {
  const half = size.w / 2;
  const inX = (x: number) => Math.min(Math.max(x, room.left + half), Math.max(room.left + half, room.right - half));
  const inY = (y: number) => Math.max(room.top, Math.min(y, room.bottom - size.h));
  const centre = (box.left + box.right) / 2;
  const spots = [
    { left: inX(centre), top: box.top - ROTATE_HANDLE - size.h - GAP },
    { left: inX(centre), top: box.bottom + GAP },
    { left: inX(box.right + GAP + half), top: inY(box.top) },
    { left: inX(box.left - GAP - half), top: inY(box.top) },
  ];
  let best: { left: number; top: number } | null = null;
  let least = Infinity;
  for (const spot of spots) {
    if (spot.top < room.top || spot.top + size.h > room.bottom) continue;
    const area = { left: spot.left - half, top: spot.top, right: spot.left + half, bottom: spot.top + size.h };
    // Covering the selection itself (a side spot pushed back by the room's edge) is worse than covering a neighbour.
    const cost = others.reduce((sum, other) => sum + covered(area, other), covered(area, box) * 2);
    if (cost < least) { best = spot; least = cost; }
  }
  return best ?? { left: inX(centre), top: inY(box.top + GAP) };
}
