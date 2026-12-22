import type { CanvasElement, CanvasFont, CanvasFontFamily, CanvasText } from "./canvasTypes";

/** Shared by the Konva stage and the textarea overlay so edit and display wrap identically (phone: CanvasSlide.tsx). */
export const CANVAS_LINE_HEIGHT = 1.25;

/** The stacks of the three old `font` values; each catalog font falls back to one of them. */
export const FONT_STACK: Record<CanvasFont, string> = {
  SANS: "'Be Vietnam Pro', system-ui, -apple-system, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif",
  ROUNDED: "'Baloo 2', 'Be Vietnam Pro', ui-rounded, 'Varela Round', 'Segoe UI', system-ui, sans-serif",
  SERIF: "'Noto Serif', Georgia, 'Times New Roman', Times, serif",
};

/** First family of a stack, unquoted. */
export const firstFamily = (stack: string): string => stack.split(",")[0].trim().replace(/^['"]|['"]$/g, "");

export interface CatalogFont { name: string; stack: string; /** What is written to `font` for readers without `font_family`. */ fallback: CanvasFont }

const face = (name: string, fallback: CanvasFont): CatalogFont =>
  ({ name, fallback, stack: firstFamily(FONT_STACK[fallback]) === name ? FONT_STACK[fallback] : `'${name}', ${FONT_STACK[fallback]}` });

/** The 18 fonts a text can use, all shipped with the editor (their CSS is in canvasFontFaces.ts). Menu order. */
export const FONT_CATALOG: Record<CanvasFontFamily, CatalogFont> = {
  BE_VIETNAM_PRO: face("Be Vietnam Pro", "SANS"),
  ROBOTO: face("Roboto", "SANS"),
  OPEN_SANS: face("Open Sans", "SANS"),
  MONTSERRAT: face("Montserrat", "SANS"),
  NUNITO: face("Nunito", "SANS"),
  LEXEND: face("Lexend", "SANS"),
  QUICKSAND: face("Quicksand", "ROUNDED"),
  COMFORTAA: face("Comfortaa", "ROUNDED"),
  BALOO_2: face("Baloo 2", "ROUNDED"),
  LORA: face("Lora", "SERIF"),
  MERRIWEATHER: face("Merriweather", "SERIF"),
  PLAYFAIR_DISPLAY: face("Playfair Display", "SERIF"),
  NOTO_SERIF: face("Noto Serif", "SERIF"),
  PATRICK_HAND: face("Patrick Hand", "ROUNDED"),
  MALI: face("Mali", "ROUNDED"),
  ITIM: face("Itim", "ROUNDED"),
  DANCING_SCRIPT: face("Dancing Script", "ROUNDED"),
  PACIFICO: face("Pacifico", "ROUNDED"),
};

/** The font a text without `font_family` is drawn in. */
export const FAMILY_OF_FONT: Record<CanvasFont, CanvasFontFamily> = { SANS: "BE_VIETNAM_PRO", ROUNDED: "BALOO_2", SERIF: "NOTO_SERIF" };

export function fontOf({ font, font_family }: Pick<CanvasText, "font" | "font_family">): CanvasFontFamily {
  return font_family && Object.hasOwn(FONT_CATALOG, font_family) ? font_family : FAMILY_OF_FONT[font] ?? "BE_VIETNAM_PRO";
}

export const fontsOf = (elements: readonly CanvasElement[]): CanvasFontFamily[] =>
  [...new Set(elements.flatMap((el) => (el?.type === "TEXT" ? [fontOf(el)] : [])))];

/** One CSS font shorthand per face the elements are drawn with (video and widget placeholders use the sans face). */
export function fontSpecs(elements: readonly CanvasElement[] = []): string[] {
  const specs = new Set<string>();
  for (const el of elements) {
    if (el?.type === "TEXT") specs.add(`${el.italic ? "italic " : ""}${el.bold ? 700 : 400} 32px "${FONT_CATALOG[fontOf(el)].name}"`);
    else if (el?.type === "VIDEO" || el?.type === "WIDGET") specs.add(`400 32px "${FONT_CATALOG.BE_VIETNAM_PRO.name}"`);
  }
  return [...specs].sort();
}

/** The text as it is shown: capitals are a style, the typed text stays. */
export const shownText = ({ text, uppercase }: Pick<CanvasText, "text" | "uppercase">) => (uppercase ? text.toLocaleUpperCase("vi") : text);

/** What decides how a text wraps, shared by the stage and the measuring of its box. */
export const konvaTextProps = (el: CanvasText) => ({
  text: shownText(el), fontFamily: FONT_CATALOG[fontOf(el)].stack, fontSize: el.font_size,
  fontStyle: `${el.italic ? "italic " : ""}${el.bold ? "bold" : "normal"}`,
  lineHeight: el.line_height ?? CANVAS_LINE_HEIGHT, letterSpacing: el.letter_spacing ?? 0,
});

export const effectColor = (el: Pick<CanvasText, "effect" | "effect_color">) => el.effect_color ?? (el.effect === "HIGHLIGHT" ? "#FEF08A" : "#000000");

const plain = (value: string) => value.normalize("NFD").replace(/\p{M}/gu, "").replace(/[đĐ]/g, "d").toLowerCase().trim();
/** Menu search: ignores case and diacritics. */
export const matchesFontName = (name: string, query: string) => plain(name).includes(plain(query));

export const TEXT_PRESETS = {
  heading: { font_size: 64, bold: true },
  subheading: { font_size: 40, bold: true },
  body: { font_size: 28, bold: false },
} as const;
export type TextPreset = keyof typeof TEXT_PRESETS;
