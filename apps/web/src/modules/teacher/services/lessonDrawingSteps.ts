/** A saved AI lesson writes each step as "Bước N: <action> — vị trí: <placement>". */
export function parseLessonDrawingStep(line: string): { action: string; placement: string } {
  const text = line.trim().replace(/^Bước\s+\d+\s*:\s*/i, "");
  const [action, ...rest] = text.split(/\s*—\s*vị trí\s*:\s*/i);
  return { action: action.trim(), placement: rest.join(" ").trim() };
}
