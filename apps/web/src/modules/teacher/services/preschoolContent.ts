import rules from "../../../../../../backend/src/sketch2life/resources/preschool_content_vi.json";

const words = (text: string) => text.toLowerCase().normalize("NFC").match(/[\p{L}\p{N}]+/gu) ?? [];
const units = new Set(rules.units.map((term) => words(term).join(" ")));
const phrases = [...rules.abbreviations, ...rules.science].map((term) => ` ${words(term).join(" ")} `);

export function preschoolFactWarning(text: string): boolean {
  const tokens = words(text);
  const padded = ` ${tokens.join(" ")} `;
  if (/\p{Nd}/u.test(text) || phrases.some((term) => padded.includes(term))) return true;
  return tokens.some((word, i) => {
    if (rules.largeNumbers.includes(word)) return true;
    const compound = tokens[i - 1] === "mười" && ["lăm", "tư", "mốt"].includes(word);
    if (!compound && !rules.numbers.includes(word)) return false;
    if (tokens.slice(i, i + 3).join(" ") === "một ngày nọ") return false;
    return [2, 3, 4].some((end) => units.has(tokens.slice(i + 1, i + end).join(" ")));
  });
}

export function preschoolNotesWarning(text: string): boolean {
  const ideas = text.split(/[.!?…\n]+/).map((idea) => idea.trim()).filter(Boolean);
  return ideas.length !== 4 || ideas.some((idea) =>
    idea.split(/\s+/).length > 10 || preschoolFactWarning(idea)
    || words(idea).some((word) => rules.aboveFive.includes(word)),
  );
}
