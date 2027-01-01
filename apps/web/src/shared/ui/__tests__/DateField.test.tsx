import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { DateField, FormField, formatDateDdMmYyyy, formatDateTimeDdMmYyyy } from "..";

afterEach(() => cleanup());

describe("shared DateField", () => {
  it("keeps the labelled native input and shows a Vietnamese trigger", () => {
    const onChange = vi.fn((event) => event.target.value);
    render(<FormField label="Ngày dự kiến" htmlFor="test-date"><DateField id="test-date" value="" onChange={onChange} /></FormField>);
    const input = screen.getByLabelText("Ngày dự kiến") as HTMLInputElement;
    expect(input.type).toBe("date");
    expect(screen.getByText("Chọn ngày (ngày/tháng/năm)")).toBeTruthy();
    fireEvent.change(input, { target: { value: "2027-01-02" } });
    expect(onChange.mock.results[0].value).toBe("2027-01-02");
  });

  it("selects a date, navigates with keys and respects bounds", () => {
    const onChange = vi.fn((event) => event.target.value);
    render(<DateField aria-label="Ngày" value="2027-01-15" min="2027-01-10" max="2027-01-20" onChange={onChange} />);
    const trigger = screen.getByRole("button", { name: "Ngày" });
    fireEvent.click(trigger);
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText("Tháng 1, 2027")).toBeTruthy();
    expect((within(dialog).getByRole("button", { name: "09/01/2027" }) as HTMLButtonElement).disabled).toBe(true);
    const day = within(dialog).getByRole("button", { name: "15/01/2027" });
    fireEvent.keyDown(day, { key: "ArrowRight" });
    fireEvent.click(within(dialog).getByRole("button", { name: "16/01/2027" }));
    expect(onChange.mock.results[0].value).toBe("2027-01-16");
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(document.activeElement).toBe(trigger);
  });

  it("supports datetime selection, clear and Escape", () => {
    const onChange = vi.fn((event) => event.target.value);
    render(<DateField aria-label="Hết hạn" type="datetime-local" defaultValue="2027-01-15T14:30" onChange={onChange} />);
    const trigger = screen.getByRole("button", { name: "Hết hạn" });
    expect(screen.getByText("15/01/2027 14:30")).toBeTruthy();
    fireEvent.click(trigger);
    fireEvent.change(screen.getByLabelText("Giờ"), { target: { value: "09" } });
    expect(onChange.mock.results[0].value).toBe("2027-01-15T09:30");
    fireEvent.keyDown(screen.getByRole("dialog"), { key: "Escape" });
    expect(document.activeElement).toBe(trigger);
    fireEvent.click(trigger);
    fireEvent.click(screen.getByText("Xoá"));
    expect(onChange.mock.results[1].value).toBe("");
  });

  it("formats ISO dates without timezone drift", () => {
    expect(formatDateDdMmYyyy("2026-11-05")).toBe("05/11/2026");
    expect(formatDateTimeDdMmYyyy("2026-11-05T08:05")).toBe("05/11/2026 08:05");
  });
});

it("moves focus into the calendar and gives it back on Escape", () => {
  render(<DateField id="focus-date" aria-label="Ngày" value="2026-11-26" onChange={() => undefined} />);
  const trigger = screen.getByRole("button", { name: "Ngày" });
  fireEvent.click(trigger);
  expect(document.activeElement?.getAttribute("aria-label")).toBe("26/11/2026");
  fireEvent.keyDown(document.activeElement as Element, { key: "Escape" });
  expect(screen.queryByRole("dialog")).toBeNull();
  expect(document.activeElement).toBe(trigger);
});
