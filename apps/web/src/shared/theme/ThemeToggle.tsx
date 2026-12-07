import { useSyncExternalStore } from "react";
import { Monitor, Moon, Sun } from "lucide-react";
import { readThemeMode, setThemeMode, subscribeTheme, type ThemeMode } from "./theme";
import "./ThemeToggle.css";

const OPTIONS: ReadonlyArray<{ mode: ThemeMode; label: string; icon: typeof Sun }> = [
  { mode: "light", label: "Sáng", icon: Sun },
  { mode: "dark", label: "Tối", icon: Moon },
  { mode: "system", label: "Theo hệ thống", icon: Monitor },
];

/** Three-way theme switch. `compact` hides the text labels (login page). */
export function ThemeToggle({ compact = false }: { compact?: boolean }) {
  const mode = useSyncExternalStore(subscribeTheme, readThemeMode, () => "system" as ThemeMode);
  return <div className={"s2l-theme-toggle" + (compact ? " is-compact" : "")} role="group" aria-label="Giao diện">
    {OPTIONS.map(({ mode: value, label, icon: Icon }) => <button key={value} type="button" className="s2l-theme-option" aria-pressed={mode === value} aria-label={label} title={label} onClick={() => setThemeMode(value)}>
      <Icon size={16} aria-hidden="true" />{!compact && <span>{label}</span>}
    </button>)}
  </div>;
}
