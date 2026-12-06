function normalizeSearch(value: string) {
  return value.toLocaleLowerCase("vi").normalize("NFD").replace(/\p{M}/gu, "").replaceAll("đ", "d");
}

export function matchesTeacherSearch(query: string, ...fields: (string | null | undefined)[]) {
  const terms = normalizeSearch(query).trim().split(/\s+/);
  const text = normalizeSearch(fields.filter(Boolean).join(" "));
  return terms.every((term) => text.includes(term));
}
