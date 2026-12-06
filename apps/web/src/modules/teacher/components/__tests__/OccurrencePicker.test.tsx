import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { backendApi } from "../../../../shared/api/backendApi";
import { teacherOccurrenceApi, type Occurrence } from "../../../../shared/api/teacherOccurrenceApi";
import { OccurrencePicker, nearestOccurrence } from "../OccurrencePicker";

afterEach(() => { cleanup(); vi.restoreAllMocks(); window.sketch2lifeConfig = undefined; });

const occurrence = (id: string, date: string | null, title = id): Occurrence => ({
  contract: "LessonOccurrenceV1", occurrence_id: id, class_id: "class-1", title, scheduled_date: date, state: "APPROVED", revision: 1,
  responsible_teacher_ref: "t", lesson_version_ref: null, lesson_version_no: null, approved_plan: null,
  sample_video: { slot_state: "AVAILABLE", claimed_at: null, run_ref: null }, created_at: "2026-01-01T00:00:00Z",
});

function Where() { const location = useLocation(); return <output data-testid="where">{location.pathname + location.search}</output>; }
function setup(items: Occurrence[]) {
  window.sketch2lifeConfig = { apiBaseUrl: "https://api.example.test", organizationId: "org-1" };
  vi.spyOn(backendApi, "assignments").mockResolvedValue({ assignments: [{ role: "teacher", class_id: "class-1", active: true }] } as never);
  vi.spyOn(backendApi, "classes").mockResolvedValue({ items: [{ class_id: "class-1", display_name: "Lớp Lá 1" }] } as never);
  const list = vi.spyOn(teacherOccurrenceApi, "list").mockResolvedValue({ contract: "LessonOccurrencePageV1", items, next_cursor: null });
  render(<MemoryRouter initialEntries={["/teacher/t02-presentation"]}><Routes><Route path="*" element={<><OccurrencePicker /><Where /></>} /></Routes></MemoryRouter>);
  return { list };
}

describe("nearestOccurrence", () => {
  const now = Date.parse("2026-12-07T00:00:00Z");
  it("prefers the session nearest to today and ignores undated ones", () => {
    expect(nearestOccurrence([occurrence("old", "2026-01-01"), occurrence("near", "2026-12-08"), occurrence("none", null)], now)?.occurrence_id).toBe("near");
  });
  it("returns nothing for an empty list", () => { expect(nearestOccurrence([], now)).toBeUndefined(); });
});

describe("OccurrencePicker", () => {
  it("auto-selects the nearest session and opens it through the occurrence query", async () => {
    const { list } = setup([occurrence("occ-far", "2020-01-01", "Cũ"), occurrence("occ-near", new Date().toISOString().slice(0, 10), "Hôm nay")]);
    await waitFor(() => expect(list).toHaveBeenCalledWith("class-1", {}));
    const button = screen.getByRole("button", { name: "Tiếp tục" }) as HTMLButtonElement;
    await waitFor(() => expect(button.disabled).toBe(false));
    expect(screen.getByRole("combobox", { name: "Buổi dạy" }).textContent).toContain("Hôm nay");
    fireEvent.click(button);
    expect(screen.getByTestId("where").textContent).toBe("/teacher/t02-presentation?occurrence=occ-near");
  });

  it("picks the only session and disables continuing when a class has none", async () => {
    setup([occurrence("occ-only", "2026-12-01", "Duy nhất")]);
    await waitFor(() => expect((screen.getByRole("button", { name: "Tiếp tục" }) as HTMLButtonElement).disabled).toBe(false));
    expect(screen.queryByText("Buổi dạy gần nhất được chọn tự động.")).toBeNull();
  });

  it("explains an empty class", async () => {
    setup([]);
    expect(await screen.findByText("Chưa có buổi dạy trong lớp này.")).toBeTruthy();
    expect((screen.getByRole("button", { name: "Tiếp tục" }) as HTMLButtonElement).disabled).toBe(true);
  });
});
