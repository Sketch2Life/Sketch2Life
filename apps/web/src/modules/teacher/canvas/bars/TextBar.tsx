import type { ReactNode } from "react";
import type { CanvasEffect, CanvasFontFamily, CanvasText } from "../canvasTypes";
import { CANVAS_LINE_HEIGHT, FONT_CATALOG, effectColor, fontOf } from "../canvasFonts";
import { Icon } from "../canvasIcons";
import { listModeOf, nextListMode, withList } from "../textList";
import { FontPicker } from "./FontPicker";
import { ALIGNS, Btn, ColourPanel, ColourPop, NumField, OpacityPop, Pop, Sep, Slider, clamp, useBarRoom } from "./barParts";
import { FitRow, type BarItem } from "./FitRow";

const MAX_TEXT = 600;
const EFFECTS: { value: CanvasEffect | undefined; label: string; name: string }[] = [
  { value: undefined, label: "Không hiệu ứng", name: "Không" }, { value: "SHADOW", label: "Bóng", name: "Bóng" }, { value: "HIGHLIGHT", label: "Nền màu", name: "Nền màu" },
];

/**
 * The text controls, for one text or several: what shows is the first one's value (a toggle is on only when every
 * text has it) and `apply` patches each text with its own change, as one edit.
 */
export function TextBar({ elements, apply, usedFonts = [], onFontPreview, onNotice, extra = [] }: {
  /** Controls of the surrounding bar (brush, align…), after the text ones. */
  extra?: (BarItem | null | false)[];
  elements: readonly CanvasText[];
  apply: (change: (el: CanvasText) => Partial<CanvasText>, mergeKey?: string) => void;
  usedFonts?: readonly CanvasFontFamily[];
  onFontPreview?: (family: CanvasFontFamily | null) => void;
  onNotice?: (message: string) => void;
}) {
  const el = elements[0];
  const set = (patch: Partial<CanvasText>, mergeKey?: string) => apply(() => patch, mergeKey);
  /** Lit only when every text has it; pressing then switches it off for all, otherwise on for all. */
  const toggle = (key: "bold" | "italic" | "underline" | "strike" | "uppercase", label: string, glyph: ReactNode, shortcut?: string) => {
    const on = elements.every((t) => t[key]);
    return <Btn label={label} shortcut={shortcut} on={on} onClick={() => set({ [key]: !on })}>{glyph}</Btn>;
  };
  // A narrow bar gives the font name less room.
  const narrow = useBarRoom() < 760;
  const family = elements.every((t) => fontOf(t) === fontOf(el)) ? fontOf(el) : null;
  const align = ALIGNS.find((a) => a.value === el.align) ?? ALIGNS[0];
  const list = () => {
    const mode = nextListMode(listModeOf(el.text));
    if (elements.some((t) => withList(t.text, mode).length > MAX_TEXT)) {
      onNotice?.(`Ô chữ chỉ chứa ${MAX_TEXT} ký tự, không thêm được danh sách.`);
      return;
    }
    apply((t) => ({ text: withList(t.text, mode) }));
  };
  const spacing = el.letter_spacing ?? 0;
  const lineHeight = el.line_height ?? CANVAS_LINE_HEIGHT;
  const items: (BarItem | null | false)[] = [
    { id: "font", w: narrow ? 118 : 150, keep: true, node: (
      <FontPicker value={family} used={usedFonts} onPreview={onFontPreview}
        onPick={(font_family) => set({ font_family, font: FONT_CATALOG[font_family].fallback })} />
    ) },
    { id: "size", w: 122, keep: true, node: (
      <div className="ed-canvas-bar__group ed-canvas-bar__size" role="group" aria-label="Chỉnh cỡ chữ">
        <Btn label="Giảm cỡ chữ" icon="minus" onClick={() => apply((t) => ({ font_size: clamp(t.font_size - 2, 8, 200) }))} />
        <NumField label="Cỡ chữ" value={elements.every((t) => t.font_size === el.font_size) ? el.font_size : null} min={8} max={200} onCommit={(font_size) => set({ font_size })} />
        <Btn label="Tăng cỡ chữ" icon="plus" onClick={() => apply((t) => ({ font_size: clamp(t.font_size + 2, 8, 200) }))} />
      </div>
    ) },
    { id: "colour", w: 36, keep: true, node: (
      <ColourPop label="Màu chữ" current={el.color} mergeKey={`style:${el.id}`} onPick={(color, key) => set({ color }, key)}
        trigger={<span className="ed-canvas-bar__ink" aria-hidden="true">A<span style={{ background: el.color }} /></span>} />
    ) },
    { id: "sep-style", w: 9, sep: true, node: <Sep /> },
    { id: "styles", w: 150, keep: true, node: (
      <div className="ed-canvas-bar__group" role="group" aria-label="Kiểu chữ">
        {toggle("bold", "Đậm", <b>B</b>, "bold")}
        {toggle("italic", "Nghiêng", <i>I</i>, "italic")}
        {toggle("underline", "Gạch dưới", <u>U</u>, "underline")}
        {toggle("strike", "Gạch ngang", <s>S</s>, "strike")}
      </div>
    ) },
    { id: "case", w: 36, node: toggle("uppercase", "Chữ hoa", <span>aA</span>) },
    { id: "sep-para", w: 9, sep: true, node: <Sep /> },
    { id: "align", w: 36, node: <Btn label="Đổi căn lề" icon={align.icon} onClick={() => set({ align: ALIGNS[(ALIGNS.indexOf(align) + 1) % ALIGNS.length].value })} /> },
    { id: "list", w: 36, node: <Btn label="Danh sách" icon="list" on={listModeOf(el.text) !== "none"} onClick={list} /> },
    { id: "spacing", w: 36, node: (
      <Pop label="Giãn cách" chevron={false} trigger={<Icon name="spacing" />}>
        <div className="ed-canvas-pop__stack">
          <Slider label="Giãn chữ" min={-5} max={50} step={0.5} value={spacing} shown={String(spacing)} onChange={(letter_spacing) => set({ letter_spacing }, `spacing:${el.id}`)} />
          <Slider label="Giãn dòng" min={0.8} max={3} step={0.05} value={lineHeight} shown={String(lineHeight)} onChange={(line_height) => set({ line_height }, `spacing:${el.id}`)} />
        </div>
      </Pop>
    ) },
    { id: "effect", w: 36, node: (
      <Pop label="Hiệu ứng" chevron={false} trigger={<Icon name="effect" />}>
        <div className="ed-canvas-pop__stack">
          <div className="ed-canvas-bar__group" role="group" aria-label="Kiểu hiệu ứng">
            {EFFECTS.map((effect) => (
              <Btn key={effect.label} label={effect.label} on={el.effect === effect.value} onClick={() => set({ effect: effect.value, effect_color: undefined })}>
                <span className="ed-canvas-effect">
                  <span aria-hidden="true" className={`ed-canvas-effect__sample${effect.value ? ` is-${effect.value.toLowerCase()}` : ""}`}>Aa</span>
                  <span className="ed-canvas-bar__txt">{effect.name}</span>
                </span>
              </Btn>
            ))}
          </div>
          {el.effect ? <ColourPanel kind="Màu hiệu ứng" current={effectColor(el)} mergeKey={`effect:${el.id}`} onPick={(effect_color, key) => set({ effect_color }, key)} /> : null}
        </div>
      </Pop>
    ) },
    { id: "opacity", w: 36, node: (
      <OpacityPop id={el.id} opacity={el.opacity} onChange={(opacity, mergeKey) => set({ opacity }, mergeKey)} />
    ) },
    ...extra,
  ];
  return <FitRow items={items} />;
}
