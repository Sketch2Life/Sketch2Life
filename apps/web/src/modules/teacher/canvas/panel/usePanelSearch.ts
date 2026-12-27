import { useMemo } from "react";
import type { LibraryItem } from "./panelItems";

export const normalizePanelSearch = (value: string) => value.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "").replaceAll("đ", "d").trim();

export function matchesPanelSearch(value: string, query: string): boolean {
  return normalizePanelSearch(value).includes(normalizePanelSearch(query));
}

export function usePanelSearch(items: readonly LibraryItem[], query: string): LibraryItem[] {
  return useMemo(() => items.filter((item) => matchesPanelSearch([item.label, ...item.keywords].join(" "), query)), [items, query]);
}
