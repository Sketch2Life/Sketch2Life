import { STAGE_W, STAGE_H, type CanvasElement } from "../canvasTypes";
import { Pop } from "./barParts";

export function WidgetBar({ element, patch, locked }: { element: CanvasElement; patch(value: Partial<CanvasElement>, mergeKey?: string): void; locked: boolean }) {
  if (element.type === "VIDEO" || (element.type === "WIDGET" && element.block.type === "CLIP")) {
    return <button type="button" disabled={locked} onClick={() => {
      const w = Math.min(STAGE_W, Math.max(element.w, 640));
      const h = w * 9 / 16;
      patch({ w, h, x: Math.max(0, Math.min(STAGE_W - w, element.x)), y: Math.max(0, Math.min(STAGE_H - h, element.y)) });
    }}>Khung video 16:9</button>;
  }
  if (element.type !== "WIDGET" || (element.block.type !== "QUESTIONS" && element.block.type !== "VOCAB")) {
    return <span className="ed-canvas-bar__hint">Kéo hoặc đổi kích thước học liệu trên slide.</span>;
  }
  const block = element.block;
  return <Pop label="Chỉnh nội dung hoạt động" trigger="Chỉnh nội dung" wide>
    <div style={{ display: "grid", gap: 8, maxHeight: "50vh", overflow: "auto", minWidth: 240 }}>
      {block.type === "QUESTIONS" ? block.items.map((item, index) => <fieldset key={index} disabled={locked}>
        <legend>Câu hỏi {index + 1}</legend>
        <textarea aria-label={`Câu hỏi ${index + 1}`} maxLength={300} value={item.text} onChange={e => patch({ block: { ...block, items: block.items.map((entry, i) => i === index ? { ...entry, text: e.target.value } : entry) } }, `question-${index}`)} />
        <textarea aria-label={`Đáp án ${index + 1}`} maxLength={300} value={item.answer ?? ""} onChange={e => patch({ block: { ...block, items: block.items.map((entry, i) => i === index ? { ...entry, answer: e.target.value } : entry) } }, `answer-${index}`)} />
        <button type="button" onClick={() => patch({ block: { ...block, items: block.items.filter((_, i) => i !== index) } })}>Xóa câu hỏi</button>
      </fieldset>) : block.items.map((item, index) => <fieldset key={index} disabled={locked}>
        <legend>Từ mới {index + 1}</legend>
        <input aria-label={`Từ mới ${index + 1}`} maxLength={60} value={item.term} onChange={e => patch({ block: { ...block, items: block.items.map((entry, i) => i === index ? { ...entry, term: e.target.value } : entry) } }, `term-${index}`)} />
        <textarea aria-label={`Giải nghĩa ${index + 1}`} maxLength={300} value={item.plain} onChange={e => patch({ block: { ...block, items: block.items.map((entry, i) => i === index ? { ...entry, plain: e.target.value } : entry) } }, `plain-${index}`)} />
        <button type="button" onClick={() => patch({ block: { ...block, items: block.items.filter((_, i) => i !== index) } })}>Xóa từ mới</button>
      </fieldset>)}
      <button type="button" disabled={locked || block.items.length >= (block.type === "QUESTIONS" ? 8 : 12)} onClick={() => patch({ block: block.type === "QUESTIONS" ? { ...block, items: [...block.items, { text: "", answer: "" }] } : { ...block, items: [...block.items, { term: "", plain: "" }] } })}>Thêm mục</button>
    </div>
  </Pop>;
}
