import { createPortal } from "react-dom";
import { useEffect, useLayoutEffect, useRef, useState, type KeyboardEvent } from "react";
import { ArrowDown, ArrowUp, Plus, Trash2, X } from "lucide-react";
import { SlideBlocksView } from "../../../shared/slides/SlideBlocksView";
import { ADDABLE_BLOCKS, BLOCK_LABELS, MAX_BLOCKS, isSlideLayout, newBlock, type SlideBlock, type SlideBlockType } from "../../../shared/slides/slideBlocks";
import "./slide-canvas-editor.css";

/** FEAT-119: the slide itself is the form. Click a line on the slide and type; nothing scrolls away to a form. */

export type SlideCanvasValue = { title: string; body_text: string; layout?: string; blocks?: SlideBlock[] };
export type SlideCanvasPatch = { title?: string; body_text?: string; blocks?: SlideBlock[] };

const isMediaBlock = (block: SlideBlock) => block.type === "PHOTO" || block.type === "CLIP" || block.type === "DRAW_STEPS";
const MAX_ITEMS: Record<string, number> = { BULLETS: 12, SAFETY: 8, QUESTIONS: 8, VOCAB: 12 };
const ADD_LABELS: Partial<Record<SlideBlockType, string>> = { TEXT: "Đoạn chữ", BULLETS: "Danh sách", QUESTIONS: "Câu hỏi", VOCAB: "Từ mới", SAFETY: "An toàn" };

/** A borderless textarea that grows with its text. It is a real field, so the Vietnamese keyboard and the caret behave. */
function InlineText({ value, onChange, label, placeholder, className, single, maxLength, disabled, fieldId, onEnter, onBackspaceEmpty }: {
  value: string; onChange: (text: string) => void; label: string; placeholder: string; className?: string; single?: boolean;
  maxLength: number; disabled?: boolean; fieldId: string; onEnter?: () => void; onBackspaceEmpty?: () => void;
}) {
  const ref = useRef<HTMLTextAreaElement>(null);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = "0px";
    el.style.height = `${el.scrollHeight}px`;
  }, [value]);
  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.nativeEvent.isComposing) return;
    if (event.key === "Enter" && !event.shiftKey && single) {
      event.preventDefault();
      onEnter?.();
    } else if (event.key === "Backspace" && value === "" && onBackspaceEmpty) {
      event.preventDefault();
      onBackspaceEmpty();
    }
  };
  return (
    <textarea
      ref={ref}
      rows={1}
      data-field={fieldId}
      className={`sce-field${className ? ` ${className}` : ""}`}
      aria-label={label}
      placeholder={placeholder}
      maxLength={maxLength}
      disabled={disabled}
      value={value}
      onChange={(event) => onChange(single ? event.target.value.replace(/\r?\n/g, " ") : event.target.value)}
      onKeyDown={onKeyDown}
    />
  );
}

export function SlideCanvasEditor({ slide, slideKey, referencePhotoId, disabled, onChange, onChangeMedia, hasMedia, toolbarHost }: {
  slide: SlideCanvasValue;
  /** Identifies the slide, so typing in one field merges into one undo step. */
  slideKey: string;
  referencePhotoId?: string;
  disabled?: boolean;
  onChange: (patch: SlideCanvasPatch, mergeKey?: string) => void;
  onChangeMedia?: () => void;
  hasMedia?: boolean;
  toolbarHost?: HTMLElement | null;
}) {
  const blocks = slide.blocks ?? [];
  const layout = isSlideLayout(slide.layout) ? slide.layout : "TEXT";
  const root = useRef<HTMLDivElement>(null);
  const [focusField, setFocusField] = useState<string | null>(null);
  useEffect(() => {
    if (!focusField) return;
    root.current?.querySelector<HTMLTextAreaElement>(`[data-field="${focusField}"]`)?.focus();
    setFocusField(null);
  }, [focusField, blocks]);

  const setBlocks = (next: SlideBlock[], mergeKey?: string) => onChange({ blocks: next }, mergeKey ? `${slideKey}:${mergeKey}` : undefined);
  const replace = (index: number, block: SlideBlock, mergeKey?: string) => setBlocks(blocks.map((current, at) => at === index ? block : current), mergeKey);
  const remove = (index: number) => setBlocks(blocks.filter((_, at) => at !== index));
  // Pictures sit before the words on the slide, so an arrow moves a block only among its own kind.
  const move = (index: number, delta: -1 | 1) => {
    const media = isMediaBlock(blocks[index]);
    let to = index + delta;
    while (to >= 0 && to < blocks.length && isMediaBlock(blocks[to]) !== media) to += delta;
    if (to < 0 || to >= blocks.length) return;
    const next = [...blocks];
    [next[index], next[to]] = [next[to], next[index]];
    setBlocks(next);
  };
  const canMove = (index: number, delta: -1 | 1) => {
    const media = isMediaBlock(blocks[index]);
    for (let to = index + delta; to >= 0 && to < blocks.length; to += delta) if (isMediaBlock(blocks[to]) === media) return true;
    return false;
  };
  const add = (type: SlideBlockType) => {
    const block = newBlock(type);
    if (!block || blocks.length >= MAX_BLOCKS) return;
    setBlocks([...blocks, block]);
    setFocusField(`b${blocks.length}-0-0`);
  };

  const tools = (index: number) => (
    <span className="sce-tools" role="group" aria-label={`Khối ${index + 1}: ${BLOCK_LABELS[blocks[index].type]}`}>
      <button type="button" aria-label={`Đưa khối ${index + 1} lên`} disabled={disabled || !canMove(index, -1)} onClick={() => move(index, -1)}><ArrowUp size={14} aria-hidden="true" /></button>
      <button type="button" aria-label={`Đưa khối ${index + 1} xuống`} disabled={disabled || !canMove(index, 1)} onClick={() => move(index, 1)}><ArrowDown size={14} aria-hidden="true" /></button>
      <button type="button" aria-label={`Xóa khối ${index + 1}`} disabled={disabled} onClick={() => remove(index)}><Trash2 size={14} aria-hidden="true" /></button>
    </span>
  );

  /** A list of one-line items: Enter adds the next, Backspace on an empty item removes it. */
  const itemList = (index: number, items: string[], build: (items: string[]) => SlideBlock, label: string, placeholder: string, listClass: string) => {
    const max = MAX_ITEMS[blocks[index].type] ?? 12;
    return (
      <ul className={listClass}>
        {items.map((item, at) => (
          <li key={at}>
            <InlineText single fieldId={`b${index}-${at}-0`} label={`${label} ${at + 1}`} placeholder={placeholder} maxLength={300} disabled={disabled} value={item}
              onChange={(text) => replace(index, build(items.map((current, i) => i === at ? text : current)), `b${index}-${at}`)}
              onEnter={() => { if (items.length >= max) return; replace(index, build([...items.slice(0, at + 1), "", ...items.slice(at + 1)])); setFocusField(`b${index}-${at + 1}-0`); }}
              onBackspaceEmpty={items.length > 1 ? () => { replace(index, build(items.filter((_, i) => i !== at))); setFocusField(`b${index}-${Math.max(0, at - 1)}-0`); } : undefined} />
          </li>
        ))}
        {items.length < max && <li className="sce-add-row"><button type="button" disabled={disabled} onClick={() => { replace(index, build([...items, ""])); setFocusField(`b${index}-${items.length}-0`); }}><Plus size={13} aria-hidden="true" />Thêm ý</button></li>}
      </ul>
    );
  };

  const editor = (block: SlideBlock, index: number) => {
    switch (block.type) {
      case "TEXT":
        return <InlineText fieldId={`b${index}-0-0`} className="sb-text" label={`Đoạn chữ ${index + 1}`} placeholder="Gõ nội dung…" maxLength={1200} disabled={disabled} value={block.text}
          onChange={(text) => replace(index, { type: "TEXT", text }, `b${index}`)} />;
      case "BULLETS":
        return itemList(index, block.items, (items) => ({ type: "BULLETS", items }), "Ý", "Gõ một ý…", "sb-bullets sce-list");
      case "SAFETY":
        return <div className="sb-safety-box" role="note"><strong>Lưu ý an toàn</strong>{itemList(index, block.items, (items) => ({ type: "SAFETY", items }), "Lưu ý", "Gõ một lưu ý…", "sce-list")}</div>;
      case "VOCAB": {
        const items = block.items;
        const max = MAX_ITEMS.VOCAB;
        return (
          <div>
          <dl className="sce-pairs sb-vlist">
            {items.map((item, at) => (
              <div key={at} className="sce-pair">
                <button type="button" className="sce-pair-x" aria-label={`Xóa từ ${at + 1}`} disabled={disabled || items.length <= 1} onClick={() => replace(index, { type: "VOCAB", items: items.filter((_, i) => i !== at) })}><X size={12} aria-hidden="true" /></button>
                <dt><InlineText single fieldId={`b${index}-${at}-0`} label={`Từ ${at + 1}`} placeholder="Từ" maxLength={60} disabled={disabled} value={item.term}
                  onChange={(text) => replace(index, { type: "VOCAB", items: items.map((current, i) => i === at ? { ...current, term: text } : current) }, `b${index}-${at}-t`)}
                  onEnter={() => setFocusField(`b${index}-${at}-1`)} /></dt>
                <dd><InlineText single fieldId={`b${index}-${at}-1`} label={`Nghĩa của từ ${at + 1}`} placeholder="Nghĩa dễ hiểu" maxLength={300} disabled={disabled} value={item.plain}
                  onChange={(text) => replace(index, { type: "VOCAB", items: items.map((current, i) => i === at ? { ...current, plain: text } : current) }, `b${index}-${at}-p`)}
                  onEnter={() => { if (at === items.length - 1 && items.length < max) { replace(index, { type: "VOCAB", items: [...items, { term: "", plain: "" }] }); setFocusField(`b${index}-${at + 1}-0`); } else setFocusField(`b${index}-${Math.min(at + 1, items.length - 1)}-0`); }} /></dd>
              </div>
            ))}
          </dl>
            {items.length < max && <button type="button" className="sce-add-card" disabled={disabled} onClick={() => { replace(index, { type: "VOCAB", items: [...items, { term: "", plain: "" }] }); setFocusField(`b${index}-${items.length}-0`); }}><Plus size={13} aria-hidden="true" />Thêm từ</button>}
          </div>
        );
      }
      case "QUESTIONS": {
        const items = block.items;
        const max = MAX_ITEMS.QUESTIONS;
        return (
          <ol className="sb-qlist sce-qlist">
            {items.map((item, at) => (
              <li key={at}>
                <div className="sce-q">
                  <InlineText single fieldId={`b${index}-${at}-0`} className="sce-q-text" label={`Câu hỏi ${at + 1}`} placeholder="Gõ câu hỏi…" maxLength={300} disabled={disabled} value={item.text}
                    onChange={(text) => replace(index, { type: "QUESTIONS", items: items.map((current, i) => i === at ? { ...current, text } : current) }, `b${index}-${at}-q`)}
                    onEnter={() => setFocusField(`b${index}-${at}-1`)}
                    onBackspaceEmpty={items.length > 1 && !item.answer ? () => { replace(index, { type: "QUESTIONS", items: items.filter((_, i) => i !== at) }); setFocusField(`b${index}-${Math.max(0, at - 1)}-0`); } : undefined} />
                  <InlineText single fieldId={`b${index}-${at}-1`} className="sce-q-answer" label={`Đáp án của câu ${at + 1}`} placeholder="Đáp án (hiện khi bấm vào câu hỏi)" maxLength={300} disabled={disabled} value={item.answer ?? ""}
                    onChange={(text) => replace(index, { type: "QUESTIONS", items: items.map((current, i) => i === at ? { ...current, answer: text } : current) }, `b${index}-${at}-a`)}
                    onEnter={() => { if (at === items.length - 1 && items.length < max) { replace(index, { type: "QUESTIONS", items: [...items, { text: "", answer: "" }] }); setFocusField(`b${index}-${at + 1}-0`); } else setFocusField(`b${index}-${Math.min(at + 1, items.length - 1)}-0`); }} />
                </div>
              </li>
            ))}
            {items.length < max && <li className="sce-add-row"><button type="button" disabled={disabled} onClick={() => { replace(index, { type: "QUESTIONS", items: [...items, { text: "", answer: "" }] }); setFocusField(`b${index}-${items.length}-0`); }}><Plus size={13} aria-hidden="true" />Thêm câu hỏi</button></li>}
          </ol>
        );
      }
      default:
        // Picture, clip and drawing steps are not typed; they are shown as the children will see them.
        return <SlideBlocksView layout={layout} blocks={[block]} referencePhotoId={referencePhotoId} />;
    }
  };

  const indexed = blocks.map((block, index) => ({ block, index }));
  const media = indexed.filter(({ block }) => isMediaBlock(block));
  const rest = indexed.filter(({ block }) => !isMediaBlock(block));
  const split = media.length > 0 && rest.length > 0 && layout !== "DRAW_STEPS";
  const row = ({ block, index }: { block: SlideBlock; index: number }) => (
    <div key={index} className="sce-block" data-type={block.type}>{tools(index)}{editor(block, index)}</div>
  );

  const addbar = (
      <div className="sce-addbar" role="group" aria-label="Thêm vào slide">
        {ADDABLE_BLOCKS.map((type) => (
          <button key={type} type="button" disabled={disabled || blocks.length >= MAX_BLOCKS} onClick={() => add(type)}><Plus size={13} aria-hidden="true" />{ADD_LABELS[type] ?? BLOCK_LABELS[type]}</button>
        ))}
        {onChangeMedia && <button type="button" onClick={onChangeMedia}>{hasMedia ? "Đổi hình minh họa" : "Thêm hình minh họa"}</button>}
      </div>
  );

  return (
    <div ref={root} className="sce" data-testid="slide-canvas-editor">
      <h3 className="tp-slide-preview-title sce-title">
        <InlineText single fieldId="title" label="Tiêu đề slide" placeholder="Tiêu đề slide" maxLength={200} disabled={disabled} value={slide.title}
          onChange={(text) => onChange({ title: text }, `${slideKey}:title`)}
          onEnter={() => setFocusField(blocks.length ? "b0-0-0" : "body")} />
      </h3>
      {blocks.length === 0
        ? <InlineText fieldId="body" className="sce-body" label="Nội dung slide" placeholder="Gõ nội dung, hoặc thêm một khối bên dưới…" maxLength={2000} disabled={disabled} value={slide.body_text}
          onChange={(text) => onChange({ body_text: text }, `${slideKey}:body`)} />
        : <div className={`sb sb-${layout.toLowerCase().replace("_", "-")}${split ? " sb-split" : ""}`} data-layout={layout}>
          {media.length > 0 && <div className="sb-media">{media.map(row)}</div>}
          {rest.length > 0 && <div className="sb-body">{rest.map(row)}</div>}
        </div>}
      {toolbarHost === undefined ? addbar : toolbarHost ? createPortal(addbar, toolbarHost) : null}
    </div>
  );
}
