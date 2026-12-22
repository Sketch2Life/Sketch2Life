import { Fragment, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { InMenu, OneSection, Pop, useBarRoom } from "./barParts";

/*
 * The bar is one row. Each control says how wide it is; when they do not all fit, the last ones that may leave go into
 * the "⋯" menu, where every button shows its name.
 */
export interface BarItem {
  id: string;
  /** Width in the bar, in px. */
  w: number;
  /** Never goes into "⋯". */
  keep?: boolean;
  /** A divider: not shown at the ends of the row, next to another one, or in the menu. */
  sep?: boolean;
  node: ReactNode;
}

const GAP = 2;
const MORE_W = 38;
const total = (items: readonly BarItem[]) => items.reduce((sum, item) => sum + item.w + GAP, 0);

const movable = (item: BarItem) => !item.keep && !item.sep;

/** `extra`: controls to move out on top of what the declared widths ask for, because the real row still overflowed. */
export function splitItems(items: readonly BarItem[], room: number, extra = 0): { shown: BarItem[]; more: BarItem[] } {
  const shown = [...items];
  const more: BarItem[] = [];
  const crowded = total(shown) > room;
  let forced = extra;
  for (let i = shown.length - 1; i >= 0; i -= 1) {
    if (!movable(shown[i])) continue;
    if (!crowded || total(shown) + MORE_W <= room) {
      if (forced <= 0) break;
      forced -= 1;
    }
    more.unshift(...shown.splice(i, 1));
  }
  const tidy = shown.filter((item, i) => !item.sep || (i > 0 && !shown[i - 1].sep));
  while (tidy.at(-1)?.sep) tidy.pop();
  return { shown: tidy, more };
}

/** A control ends past the right edge of its row (measured by box, so an open tooltip does not count). */
const overflows = (row: HTMLElement) => {
  const { right } = row.getBoundingClientRect();
  return Array.from(row.children).some((child) => child.getBoundingClientRect().right > right + 1);
};

/** The menu rows: one of their sections is open at a time. */
function MenuRows({ items }: { items: readonly BarItem[] }) {
  const [openId, setOpenId] = useState<string | null>(null);
  return (
    <OneSection.Provider value={{ openId, setOpenId }}>
      <InMenu.Provider value={true}>
        <div className="ed-canvas-more">{items.map((item) => <Fragment key={item.id}>{item.node}</Fragment>)}</div>
      </InMenu.Provider>
    </OneSection.Provider>
  );
}

export function FitRow({ items }: { items: (BarItem | null | false | undefined)[] }) {
  const room = useBarRoom();
  const list = items.filter((item): item is BarItem => Boolean(item));
  const key = `${room}|${list.map((item) => `${item.id}:${item.w}`).join(",")}`;
  const [cut, setCut] = useState({ key: "", extra: 0 });
  const extra = cut.key === key ? cut.extra : 0;
  const { shown, more } = splitItems(list, room, extra);
  const mark = useRef<HTMLSpanElement>(null);
  // The declared widths are estimates: the row is checked as drawn. What still overflows goes into "⋯"; when only the
  // controls that must stay are left, the font button may shrink, then the row may wrap. Nothing is ever cut off.
  useLayoutEffect(() => {
    const row = mark.current?.parentElement;
    if (!row) return;
    delete row.dataset.tight;
    delete row.dataset.wrap;
    if (!overflows(row)) return;
    if (shown.some(movable)) { setCut({ key, extra: extra + 1 }); return; }
    row.dataset.tight = "true";
    if (overflows(row)) row.dataset.wrap = "true";
  });
  return <>
    <span ref={mark} hidden />
    {shown.map((item) => <Fragment key={item.id}>{item.node}</Fragment>)}
    {more.length > 0 && (
      <Pop label="Thêm công cụ" chevron={false} trigger={<span aria-hidden="true">⋯</span>}>
        <MenuRows items={more} />
      </Pop>
    )}
  </>;
}
