import { Icon, type IconName } from "./canvasIcons";

export function EmptyState({ icon, title, body, action }: {
  icon?: IconName; title: string; body?: string; action?: { label: string; onClick(): void };
}) {
  return <div className="ed-empty-state">
    {icon && <Icon name={icon} size={24} />}
    <strong>{title}</strong>
    {body && <p>{body}</p>}
    {action && <button type="button" onClick={action.onClick}>{action.label}</button>}
  </div>;
}
