import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { afterEach, describe, expect, it } from "vitest";
import { FormField } from "../FormField";
import { useTouchedFields } from "../useTouchedFields";

function Probe() {
  const fields = useTouchedFields();
  const [name, setName] = useState("");
  return (
    <>
      <FormField label="Tên" htmlFor="probe-name" error={fields.errorFor("name", !name.trim(), "Nhập tên.")}>
        <input id="probe-name" value={name} onBlur={() => fields.touch("name")} onChange={(event) => setName(event.target.value)} />
      </FormField>
      <button type="button" onClick={fields.reset}>reset</button>
    </>
  );
}

describe("useTouchedFields", () => {
  afterEach(cleanup);

  it("shows the field error only after the user leaves an invalid field, and clears it", () => {
    render(<Probe />);
    const input = screen.getByLabelText("Tên");
    expect(screen.queryByRole("alert")).toBeNull();

    fireEvent.blur(input);
    expect(screen.getByRole("alert").textContent).toBe("Nhập tên.");
    expect(input.getAttribute("aria-invalid")).toBe("true");

    fireEvent.change(input, { target: { value: "An" } });
    expect(screen.queryByRole("alert")).toBeNull();

    fireEvent.change(input, { target: { value: "" } });
    fireEvent.click(screen.getByRole("button", { name: "reset" }));
    expect(screen.queryByRole("alert")).toBeNull();
  });
});
