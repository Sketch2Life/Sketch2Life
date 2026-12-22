/** The list button of a text: prefixes at the start of each written line, so the stored text is what every reader draws. */
export type ListMode = "none" | "bullet" | "number";

const PREFIX: Record<Exclude<ListMode, "none">, RegExp> = { bullet: /^• /, number: /^\d+\. / };

export function listModeOf(text: string): ListMode {
  const lines = text.split("\n").filter((line) => line !== "");
  if (!lines.length) return "none";
  if (lines.every((line) => PREFIX.bullet.test(line))) return "bullet";
  return lines.every((line) => PREFIX.number.test(line)) ? "number" : "none";
}

export const nextListMode = (mode: ListMode): ListMode => (mode === "none" ? "bullet" : mode === "bullet" ? "number" : "none");

/** Only the prefix of the current mode is removed, so what the teacher typed comes back exactly. */
export function withList(text: string, mode: ListMode): string {
  const current = listModeOf(text);
  let number = 0;
  return text.split("\n").map((line) => {
    if (line === "") return line;
    const bare = current === "none" ? line : line.replace(PREFIX[current], "");
    if (mode === "none") return bare;
    number += 1;
    return `${mode === "bullet" ? "•" : `${number}.`} ${bare}`;
  }).join("\n");
}
