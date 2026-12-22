import { useLayoutEffect, useRef } from "react";
import { createPortal } from "react-dom";
import { getDragSession, subscribeDrag } from "./libraryDrag";

export function DragGhost() {
  const ghost = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => subscribeDrag(() => {
    const node = ghost.current;
    const session = getDragSession();
    if (!node) return;
    node.hidden = !session;
    if (!session) return;
    const { point, ghostSize, zoom, item } = session;
    node.textContent = item.label;
    node.style.transform = `translate(${point.x}px, ${point.y}px) translate(-50%, -50%)`;
    node.style.width = `${(ghostSize?.w ?? 120) * zoom}px`;
    node.style.height = `${(ghostSize?.h ?? 80) * zoom}px`;
    if (item.preview.src) node.style.backgroundImage = `url("${item.preview.src}")`;
    else node.style.removeProperty("background-image");
  }), []);
  return createPortal(<div ref={ghost} className="ed-root ed-ghost" aria-hidden="true" hidden />, document.body);
}
