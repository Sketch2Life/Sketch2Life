import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { teacherPresentationApi } from "../../../../shared/api/teacherPresentationApi";
import { guideApi } from "../../../../shared/guides/guideApi";
import { ImagePicker } from "../ImagePicker";

vi.mock("../../../../shared/guides/usePhotoUrls", () => ({ usePhotoUrls: () => ({ want: vi.fn(), urlOf: () => "/a.png" }) }));
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

it("names the pictures of the drawing steps so that no two read the same", async () => {
  vi.spyOn(teacherPresentationApi, "guideSlideSubjects").mockResolvedValue([{ subject_id: "bike", name_vi: "Xe đạp" }]);
  vi.spyOn(guideApi, "system").mockResolvedValue({ builtin: { steps: [
    { step_index: 1, term_vi: "bánh sau", closeup: { photo_id: "a" }, photo: { photo_id: "b" } },
    { step_index: 2, term_vi: "bánh sau", photo: { photo_id: "c" } },
  ] } } as Awaited<ReturnType<typeof guideApi.system>>);
  render(<ImagePicker occurrenceId="occ-1" onPick={() => true} />);
  fireEvent.click(screen.getByRole("tab", { name: "Ảnh trong thư viện hướng dẫn" }));
  fireEvent.click(await screen.findByRole("button", { name: "Xe đạp" }));
  await screen.findByRole("button", { name: "Thêm ảnh: Bước 2: bánh sau" });
  expect(screen.getByRole("button", { name: "Thêm ảnh: Bước 1: bánh sau" })).toBeTruthy();
  expect(screen.getByRole("button", { name: "Thêm ảnh: Bước 1: bánh sau (ảnh 2)" })).toBeTruthy();
});
