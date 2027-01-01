import { useLayoutEffect, useRef } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import type { Occurrence } from "../../../shared/api/teacherOccurrenceApi";
import { formatDateDdMmYyyy } from "../../../shared/ui";
import { cn } from "../../../shared/ui/cn";
import "./OccurrenceCalendar.css";

const weekdays = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"];
const offsets: Record<string, number> = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 };
const pad = (value: number) => String(value).padStart(2, "0");
const isoDay = (day: Date) => `${day.getFullYear()}-${pad(day.getMonth() + 1)}-${pad(day.getDate())}`;
export const todayDay = () => isoDay(new Date());

type Props = {
  selectedDay: string;
  onSelectDay: (day: string) => void;
  occurrences: Occurrence[];
};

export function OccurrenceCalendar({ selectedDay, onSelectDay, occurrences }: Props) {
  const activeButton = useRef<HTMLButtonElement>(null);
  const moveFocus = useRef(false);
  useLayoutEffect(() => {
    if (moveFocus.current) activeButton.current?.focus();
    moveFocus.current = false;
  }, [selectedDay]);

  const counts = new Map<string, number>();
  for (const { scheduled_date } of occurrences) {
    if (scheduled_date) counts.set(scheduled_date, (counts.get(scheduled_date) ?? 0) + 1);
  }

  // Like DateField, build the Monday-first grid from local calendar parts.
  const today = todayDay();
  const [year, month, day] = selectedDay.split("-").map(Number);
  const first = new Date(year, month - 1, 1);
  const offset = (first.getDay() + 6) % 7;
  const days = Array.from({ length: 42 }, (_, index) => new Date(year, month - 1, index - offset + 1));
  const changeMonth = (step: number) => {
    const lastDay = new Date(year, month + step, 0).getDate();
    onSelectDay(isoDay(new Date(year, month - 1 + step, Math.min(day, lastDay))));
  };

  return (
    <div className="teacher-calendar">
      <div className="teacher-calendar-header">
        <button type="button" aria-label="Tháng trước" onClick={() => changeMonth(-1)}><ChevronLeft size={18} /></button>
        <strong aria-live="polite">Tháng {month}, {year}</strong>
        <button type="button" aria-label="Tháng sau" onClick={() => changeMonth(1)}><ChevronRight size={18} /></button>
        <button type="button" onClick={() => onSelectDay(todayDay())}>Hôm nay</button>
      </div>
      <div role="grid" aria-label="Lịch buổi dạy" onKeyDown={(event) => {
        const delta = offsets[event.key];
        if (!delta) return;
        event.preventDefault();
        moveFocus.current = true;
        onSelectDay(isoDay(new Date(year, month - 1, day + delta)));
      }}>
        <div role="row" className="teacher-calendar-row">
          {weekdays.map((label) => <span role="columnheader" key={label}>{label}</span>)}
        </div>
        {Array.from({ length: 6 }, (_, week) => (
          <div role="row" className="teacher-calendar-row" key={week}>
            {days.slice(week * 7, week * 7 + 7).map((date) => {
              const value = isoDay(date);
              const selected = value === selectedDay;
              const count = counts.get(value) ?? 0;
              return (
                <div role="gridcell" aria-selected={selected} key={value}>
                  <button
                    type="button"
                    ref={selected ? activeButton : undefined}
                    tabIndex={selected ? 0 : -1}
                    aria-label={`${formatDateDdMmYyyy(value)} · ${count} buổi`}
                    aria-current={value === today ? "date" : undefined}
                    className={cn(date.getMonth() !== month - 1 && "is-muted", selected && "is-selected")}
                    onClick={() => {
                      moveFocus.current = !selected;
                      onSelectDay(value);
                    }}
                  >
                    {date.getDate()}
                    <span className="teacher-calendar-dots" aria-hidden="true">
                      {Array.from({ length: Math.min(3, count) }, (_, index) => <i key={index} />)}
                    </span>
                  </button>
                </div>
              );
            })}
          </div>
        ))}
      </div>
    </div>
  );
}
