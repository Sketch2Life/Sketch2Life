import "./editor-chrome.css";
import { useRef, type RefObject } from "react";
import { MoreHorizontal, Play, Redo2, Save, Undo2, X } from "lucide-react";
import { OverflowMenu } from "./OverflowMenu";
import { Tooltip } from "./Tooltip";
import { shortcutKeys } from "./shortcutMap";

export interface EditorShellTool { id: string; label: string }

export interface TopBarProps {
  title: string;
  slideLabel?: string;
  exitRoute?: boolean;
  onClose(): void;
  saving: boolean;
  dirty: boolean;
  saveDisabled?: boolean;
  onSave(): unknown;
  onPresent(button: HTMLElement | null): void;
  presentRef?: RefObject<HTMLButtonElement | null>;
  presentDisabled?: boolean;
  canUndo?: boolean;
  canRedo?: boolean;
  onUndo?(): void;
  onRedo?(): void;
  tools?: EditorShellTool[];
  onTool?(id: string): void;
}

export function TopBar({
  title, slideLabel, exitRoute, onClose, saving, dirty, saveDisabled, onSave,
  onPresent, presentRef, presentDisabled, onUndo, onRedo, canUndo, canRedo, tools, onTool,
}: TopBarProps) {
  const localPresent = useRef<HTMLButtonElement>(null);
  const present = presentRef ?? localPresent;
  const cannotSave = saveDisabled ?? (saving || !dirty);
  const status = saving ? "Đang lưu…" : dirty ? "Chưa lưu" : "Đã lưu";
  return <header data-testid="editor-topbar" className="ed-shell-top">
    <Tooltip label={saving ? "Đang lưu…" : exitRoute ? "Về buổi dạy" : "Đóng toàn màn hình"} shortcut={saving ? undefined : shortcutKeys("escape")?.split(" ")[0]}>
      <button type="button" className="ed-shell-iconbtn" aria-label={exitRoute ? "Về buổi dạy" : "Đóng toàn màn hình"} title={saving ? "Đang lưu…" : undefined} disabled={saving} onClick={onClose}>
        <X size={20} aria-hidden="true" />
      </button>
    </Tooltip>
    <div className="ed-shell-titles">
      <strong className="ed-shell-lesson" title={title}>{title}</strong>
      <div className="ed-top-slide">
        {slideLabel && <span data-testid="editor-slide-position" className="ed-shell-slide" title={slideLabel}>{slideLabel}</span>}
      </div>
    </div>
    <div className="ed-shell-actions">
      <Tooltip label="Hoàn tác" shortcut={shortcutKeys("undo")}>
      <button type="button" className="ed-shell-iconbtn" aria-label="Hoàn tác (Ctrl+Z)"
        disabled={saving || !canUndo || !onUndo} onClick={onUndo}><Undo2 size={18} aria-hidden="true" /></button>
      </Tooltip>
      <Tooltip label="Làm lại" shortcut={shortcutKeys("redo")}>
      <button type="button" className="ed-shell-iconbtn" aria-label="Làm lại (Ctrl+Shift+Z)"
        disabled={saving || !canRedo || !onRedo} onClick={onRedo}><Redo2 size={18} aria-hidden="true" /></button>
      </Tooltip>
      <span className="ed-shell-status" data-state={saving ? "saving" : dirty ? "dirty" : "clean"} aria-live="polite">{status}</span>
      <Tooltip label="Lưu" shortcut={shortcutKeys("save")}>
        <button type="button" className="ed-shell-btn ed-shell-btn--primary" aria-label="Lưu (Ctrl+S)"
          disabled={cannotSave} aria-busy={saving || undefined} onClick={() => void onSave()}>
          <Save size={16} aria-hidden="true" /><span aria-hidden="true">Lưu</span>
        </button>
      </Tooltip>
      <button ref={present} type="button" className="ed-shell-btn ed-top-present" disabled={presentDisabled} onClick={() => onPresent(present.current)}>
        <Play size={16} aria-hidden="true" />Trình chiếu
      </button>
      {Boolean(tools?.length && onTool) && <OverflowMenu label="Thêm" menuLabel={exitRoute ? "Công cụ trình soạn" : "Công cụ trên trang soạn"}
        disabled={saving} testId="editor-tools-toggle" icon={<MoreHorizontal size={18} aria-hidden="true" />}
        items={tools!.map(({ id, label }) => ({ id, label, run: () => onTool?.(id) }))} />}
    </div>
  </header>;
}
