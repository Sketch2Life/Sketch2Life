import type { CanvasBlock } from "./canvasTypes";
import type { DeckPick } from "./DeckDialog";

/** What a new slide is made from: a free layout, a text-block slide, or a whole ready deck. */
export type TemplateChoice = { kind: "FREE"; canvas: CanvasBlock } | { kind: "BLOCKS" } | { kind: "DECK"; pick: DeckPick };
