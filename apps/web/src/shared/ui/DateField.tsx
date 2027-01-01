import { forwardRef, useId, useLayoutEffect, useRef, useState, type ChangeEvent, type InputHTMLAttributes } from "react";
import { createPortal } from "react-dom";
import { CalendarDays, ChevronLeft, ChevronRight } from "lucide-react";
import { cn } from "./cn";
import { formatDateEcho, formatDateDdMmYyyy, formatDateTimeDdMmYyyy } from "./dateFormat";
import "./DateField.css";

export type DateFieldProps = Omit<InputHTMLAttributes<HTMLInputElement>, "type"> & {
  type?: "date" | "datetime-local";
  placeholderText?: string;
  echoSelected?: boolean;
};

const pad = (n: number) => String(n).padStart(2, "0");
const isoDay = (date: Date) => `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
function localDay(value: string): Date {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(value);
  return match ? new Date(Number(match[1]), Number(match[2]) - 1, Number(match[3])) : new Date();
}

/** The native input retains form and change-event compatibility; the calendar is themed. */
export const DateField = forwardRef<HTMLInputElement, DateFieldProps>(({
  type = "date", placeholderText, echoSelected = true, className, value, defaultValue,
  onFocus, onBlur, onChange, disabled, min, max, id, ...props
}, ref) => {
  const generated = useId();
  const popupId = `${generated}-calendar`;
  const input = useRef<HTMLInputElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const popup = useRef<HTMLDivElement>(null);
  const [internalValue, setInternalValue] = useState(() => String(defaultValue ?? ""));
  const currentValue = value !== undefined ? String(value) : internalValue;
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(() => localDay(currentValue));
  const [position, setPosition] = useState({ left: 8, top: 8, width: 320, maxHeight: 400 });
  const echo = echoSelected ? formatDateEcho(currentValue, type) : null;
  const placeholder = placeholderText ?? (type === "datetime-local" ? "Chọn ngày và giờ (ngày/tháng/năm)" : "Chọn ngày (ngày/tháng/năm)");
  const time = currentValue.match(/T(\d{2}):(\d{2})/)?.slice(1) ?? ["00", "00"];
  const dayAllowed = (day: string) => (!min || day >= String(min).slice(0, 10)) && (!max || day <= String(max).slice(0, 10));
  const emit = (next: string) => {
    if (next && ((min && next < String(min)) || (max && next > String(max)))) return;
    if (value === undefined) setInternalValue(next);
    if (input.current) {
      const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set;
      setter?.call(input.current, next);
      onChange?.({ target: input.current, currentTarget: input.current } as ChangeEvent<HTMLInputElement>);
    }
  };
  const close = () => { setOpen(false); trigger.current?.focus(); };
  const choose = (date: Date) => {
    const day = isoDay(date);
    if (!dayAllowed(day)) return;
    const next = type === "datetime-local" ? `${day}T${time[0]}:${time[1]}` : day;
    if ((min && next < String(min)) || (max && next > String(max))) return;
    emit(next);
    if (type === "date") close();
  };
  const reveal = () => { if (!disabled) { setActive(localDay(currentValue)); setOpen(true); } };

  useLayoutEffect(() => {
    if (!open) return;
    const place = () => {
      const rect = trigger.current?.getBoundingClientRect();
      if (!rect) return;
      const width = Math.min(320, window.innerWidth - 16);
      const height = popup.current?.scrollHeight || 390;
      const below = window.innerHeight - rect.bottom - 8;
      const above = rect.top - 8;
      const useAbove = below < height + 6 && above > below;
      const maxHeight = Math.max(0, Math.min(window.innerHeight - 16, useAbove ? above - 6 : below - 6));
      const actualHeight = Math.min(height, maxHeight);
      setPosition({ left: Math.max(8, Math.min(rect.left, window.innerWidth - width - 8)), top: useAbove ? Math.max(8, rect.top - actualHeight - 6) : Math.max(8, rect.bottom + 6), width, maxHeight });
    };
    const outside = (event: PointerEvent) => {
      if (!trigger.current?.contains(event.target as Node) && !popup.current?.contains(event.target as Node) && !input.current?.contains(event.target as Node)) setOpen(false);
    };
    place();
    window.addEventListener("resize", place);
    window.addEventListener("scroll", place, true);
    document.addEventListener("pointerdown", outside);
    return () => { window.removeEventListener("resize", place); window.removeEventListener("scroll", place, true); document.removeEventListener("pointerdown", outside); };
  }, [open, type]);

  // Move focus into the calendar when it opens, so the arrow keys and Escape work at once.
  useLayoutEffect(() => {
    if (open) popup.current?.querySelector<HTMLButtonElement>('[role="grid"] button[tabindex="0"]')?.focus({ preventScroll: true });
  }, [open]);

  const first = new Date(active.getFullYear(), active.getMonth(), 1);
  const offset = (first.getDay() + 6) % 7;
  const days = Array.from({ length: 42 }, (_, i) => new Date(first.getFullYear(), first.getMonth(), i - offset + 1));
  const changeMonth = (month: number, year = active.getFullYear()) => {
    setActive(new Date(year, month, Math.min(active.getDate(), new Date(year, month + 1, 0).getDate())));
  };
  return (
    <div className="s2l-date-field-wrap">
      <input
        {...props} id={id} ref={(node) => { input.current = node; if (typeof ref === "function") ref(node); else if (ref) ref.current = node; }}
        type={type} value={value} defaultValue={value === undefined ? defaultValue : undefined} min={min} max={max} disabled={disabled}
        className="s2l-date-native" tabIndex={-1}
        onFocus={(event) => { onFocus?.(event); trigger.current?.focus(); reveal(); }} onBlur={onBlur}
        onChange={(event) => { if (value === undefined) setInternalValue(event.target.value); onChange?.(event); }}
      />
      <button ref={trigger} type="button" disabled={disabled} className={cn("s2l-date-trigger", className)}
        aria-label={props["aria-label"] || (id ? undefined : placeholder)} aria-describedby={props["aria-describedby"]} aria-invalid={props["aria-invalid"]}
        aria-haspopup="dialog" aria-expanded={open} aria-controls={open ? popupId : undefined}
        onClick={() => open ? setOpen(false) : reveal()}>
        <span className={!currentValue ? "s2l-date-placeholder" : undefined}>{currentValue ? (type === "date" ? formatDateDdMmYyyy(currentValue) : formatDateTimeDdMmYyyy(currentValue)) : placeholder}</span>
        <CalendarDays size={17} aria-hidden="true" />
      </button>
      {echo && <p className="cozy-form-hint s2l-date-echo">{echo}</p>}
      {open && createPortal(
        <div ref={popup} id={popupId} role="dialog" aria-label="Chọn ngày" className="s2l-date-popup" style={position}
          onKeyDown={(event) => {
            if (event.key === "Escape") { event.preventDefault(); close(); }
          }}>
          <div className="s2l-date-header">
            <button type="button" aria-label="Tháng trước" onClick={() => changeMonth(active.getMonth() - 1)}><ChevronLeft size={18} /></button>
            <span className="s2l-date-title">Tháng {active.getMonth() + 1}, {active.getFullYear()}</span>
            <button type="button" aria-label="Tháng sau" onClick={() => changeMonth(active.getMonth() + 1)}><ChevronRight size={18} /></button>
          </div>
          <div className="s2l-date-navigation">
            <select aria-label="Tháng" value={active.getMonth()} onChange={(event) => changeMonth(Number(event.target.value))}>
              {Array.from({ length: 12 }, (_, i) => <option key={i} value={i}>Tháng {i + 1}</option>)}
            </select>
            <input aria-label="Năm" type="number" min="1" max="9999" value={active.getFullYear()} onChange={(event) => { const year = Number(event.target.value); if (year >= 1 && year <= 9999) changeMonth(active.getMonth(), year); }} />
          </div>
          <div role="grid" aria-label="Lịch" className="s2l-date-grid" onKeyDown={(event) => {
            const delta: Record<string, number> = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 };
            if (delta[event.key]) { event.preventDefault(); const next = new Date(active.getFullYear(), active.getMonth(), active.getDate() + delta[event.key]); setActive(next); requestAnimationFrame(() => document.getElementById(`${popupId}-${isoDay(next)}`)?.focus()); }
          }}>
            <div role="row" className="s2l-date-row">{["T2", "T3", "T4", "T5", "T6", "T7", "CN"].map((day) => <span role="columnheader" key={day}>{day}</span>)}</div>
            {Array.from({ length: 6 }, (_, week) => <div role="row" className="s2l-date-row" key={week}>{days.slice(week * 7, week * 7 + 7).map((day) => {
              const key = isoDay(day);
              return <div role="gridcell" aria-selected={key === currentValue.slice(0, 10)} key={key}><button id={`${popupId}-${key}`} type="button" aria-label={formatDateDdMmYyyy(key)} disabled={!dayAllowed(key)} tabIndex={key === isoDay(active) ? 0 : -1} className={cn(day.getMonth() !== active.getMonth() && "is-muted", key === currentValue.slice(0, 10) && "is-selected")} onFocus={() => setActive(day)} onClick={() => choose(day)}>{day.getDate()}</button></div>;
            })}</div>)}
          </div>
          {type === "datetime-local" && <div className="s2l-date-time">
            <label>Giờ <select value={time[0]} onChange={(event) => emit(`${isoDay(active)}T${event.target.value}:${time[1]}`)}>{Array.from({ length: 24 }, (_, i) => <option key={i}>{pad(i)}</option>)}</select></label>
            <label>Phút <select value={time[1]} onChange={(event) => emit(`${isoDay(active)}T${time[0]}:${event.target.value}`)}>{Array.from({ length: 60 }, (_, i) => <option key={i}>{pad(i)}</option>)}</select></label>
          </div>}
          <div className="s2l-date-actions"><button type="button" onClick={() => { const today = new Date(); setActive(today); choose(today); }}>Hôm nay</button><button type="button" onClick={() => { emit(""); close(); }}>Xoá</button></div>
        </div>, document.body,
      )}
    </div>
  );
});
DateField.displayName = "DateField";
