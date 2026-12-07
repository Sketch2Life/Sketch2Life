import { Search } from "lucide-react";
import type { ReactNode } from "react";
import { Select } from "../../../shared/ui";

export function TeacherPanelHeading({ title, id, children }: { title: string; id?: string; children?: ReactNode }) {
  return <div className="teacher-panel-heading"><h2 id={id}>{title}</h2>{children}</div>;
}

export function TeacherSearch({ label, value, onChange }: {
  label: string;
  value: string;
  onChange: (value: string) => void;
}) {
  return <label className="teacher-search">
    <Search size={17} aria-hidden="true" />
    <input className="cozy-input" type="search" aria-label={label} placeholder={label} value={value} onChange={(event) => onChange(event.target.value)} />
  </label>;
}

export function TeacherFilter({ label, value, onChange, children, disabled }: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  children: ReactNode;
  disabled?: boolean;
}) {
  return <Select className="teacher-filter" aria-label={label} value={value} onChange={(event) => onChange(event.target.value)} disabled={disabled}>{children}</Select>;
}
