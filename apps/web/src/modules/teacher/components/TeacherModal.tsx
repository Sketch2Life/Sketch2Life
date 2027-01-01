import { useEffect, useId, useRef, type ReactNode } from "react";
import { X } from "lucide-react";
import { ModalPortal } from "../../../shared/ui/ModalPortal";
import "./TeacherModal.css";

const FOCUSABLE = 'button:not(:disabled), input:not(:disabled):not([tabindex="-1"]), select:not(:disabled), textarea:not(:disabled), [href], [role="combobox"]';

/* Not built on the shared AccessibleDialog: its focus trap and outside-click rule would lock out
   the date and select popups, which render on document.body. */
export function TeacherModal({ title, onClose, className = "", children }: { title: string; onClose: () => void; className?: string; children: ReactNode }) {
  const panel = useRef<HTMLDivElement>(null);
  const titleId = useId();

  useEffect(() => {
    const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const overflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    panel.current?.focus();
    return () => { document.body.style.overflow = overflow; if (opener?.isConnected) opener.focus(); };
  }, []);

  return (
    <ModalPortal>
      <div className="teacher-modal-overlay" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
        <div ref={panel} className={`teacher-modal ${className}`.trim()} role="dialog" aria-modal="true" aria-labelledby={titleId} tabIndex={-1}
          onKeyDown={(event) => {
            // The date and select popups handle their own Escape and mark the event.
            if (event.key === "Escape" && !event.defaultPrevented) { event.preventDefault(); onClose(); return; }
            if (event.key !== "Tab" || !panel.current?.contains(event.target as Node)) return;
            const items = [...panel.current.querySelectorAll<HTMLElement>(FOCUSABLE)];
            const edge = event.shiftKey ? items[0] : items.at(-1);
            if (document.activeElement === edge || document.activeElement === panel.current) {
              event.preventDefault();
              (event.shiftKey ? items.at(-1) : items[0])?.focus();
            }
          }}>
          <header className="teacher-modal-header">
            <h2 id={titleId}>{title}</h2>
            <button type="button" className="teacher-modal-close" aria-label="Đóng" onClick={onClose}><X size={18} aria-hidden="true" /></button>
          </header>
          <div className="teacher-modal-body">{children}</div>
        </div>
      </div>
    </ModalPortal>
  );
}
