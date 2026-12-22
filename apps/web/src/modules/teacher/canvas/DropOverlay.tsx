export function DropOverlay({ visible }: { visible: boolean }) {
  return <div data-testid="editor-drop-overlay" className="ed-drop-overlay" aria-live="polite" aria-hidden={!visible} hidden={!visible}>
    {visible && <div>
      <strong>Thả ảnh vào đây</strong>
      <span>JPG, PNG hoặc WebP, tối đa 20 MB mỗi ảnh</span>
    </div>}
  </div>;
}
