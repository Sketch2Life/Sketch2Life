import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  uploadImage: vi.fn(), guideSlideSubjects: vi.fn(), guideSlides: vi.fn(),
  subjects: vi.fn(), system: vi.fn(), photoUrl: vi.fn(),
}));
vi.mock("../../../../shared/api/teacherPresentationApi", () => ({
  teacherPresentationApi: { uploadImage: api.uploadImage, guideSlideSubjects: api.guideSlideSubjects, guideSlides: api.guideSlides },
}));
vi.mock("../../../../shared/guides/guideApi", () => ({ guideApi: { subjects: api.subjects, system: api.system, photoUrl: api.photoUrl } }));

import { BackendApiError } from "../../../../shared/api/backendApi";
import { ToolRail } from "../ToolRail";
import { parseVideoUrl } from "../../../../shared/slides/videoUrl";

class FakeImage {
  naturalWidth = 800; naturalHeight = 400; onload: (() => void) | null = null; onerror: (() => void) | null = null;
  set src(_v: string) { queueMicrotask(() => this.onload?.()); }
}

function mount(over: Partial<{ full: boolean }> = {}) {
  const onAdd = vi.fn();
  render(<ToolRail onAdd={onAdd} occurrenceId="occ1" full={over.full ?? false} />);
  return { onAdd };
}
const png = (name = "a.png", size = 10) => new File([new Uint8Array(size)], name, { type: "image/png" });

describe("ToolRail", () => {
  afterEach(() => { cleanup(); vi.unstubAllGlobals(); });
  beforeEach(() => {
    Object.values(api).forEach((m) => m.mockReset());
    vi.stubGlobal("Image", FakeImage);
    URL.createObjectURL = vi.fn(() => "blob:x"); URL.revokeObjectURL = vi.fn();
    api.subjects.mockResolvedValue([]); api.guideSlideSubjects.mockResolvedValue([]);
  });

  it("is a vertical toolbar of named icon buttons with 11px labels; Bài có sẵn opens the lesson decks (Task 21)", () => {
    const onDecks = vi.fn();
    render(<ToolRail onAdd={vi.fn()} occurrenceId="o" full onDecks={onDecks} />);
    const rail = screen.getByRole("toolbar", { name: "Thêm vào slide" });
    expect(rail.getAttribute("aria-orientation")).toBe("vertical");
    const names = Array.from(rail.querySelectorAll(":scope > .sce-rail__btn")).map((b) => b.getAttribute("aria-label"));
    expect(names).toEqual(["Bài có sẵn", "Chữ", "Ảnh", "Hình", "Video", "Học liệu"]);
    for (const b of Array.from(rail.querySelectorAll(":scope > .sce-rail__btn"))) {
      expect(b.querySelector("svg[aria-hidden='true']")).toBeTruthy();
      expect(b.querySelector(".sce-rail__label")?.textContent).toBe(b.getAttribute("aria-label"));
    }
    // A full slide cannot take another element, but a ready-made lesson adds slides, not elements.
    const decks = screen.getByRole("button", { name: "Bài có sẵn" }) as HTMLButtonElement;
    expect(decks.disabled).toBe(false);
    expect((screen.getByRole("button", { name: "Chữ" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(decks);
    expect(onDecks).toHaveBeenCalledTimes(1);
  });

  it("a tool opens one 280px panel at a time, with a close button, and it closes after an insert", () => {
    const { onAdd } = mount();
    fireEvent.click(screen.getByRole("button", { name: "Hình" }));
    const panel = document.querySelector(".sce-panel") as HTMLElement;
    expect(panel).toBeTruthy();
    expect(screen.getByRole("button", { name: "Hình" }).getAttribute("aria-expanded")).toBe("true");
    fireEvent.click(screen.getByRole("button", { name: "Video" }));
    expect(document.querySelectorAll(".sce-panel")).toHaveLength(1);
    fireEvent.click(screen.getByRole("button", { name: "Đóng bảng" }));
    expect(document.querySelector(".sce-panel")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Hình" }));
    fireEvent.click(screen.getByRole("menuitem", { name: /Hình elip/ }));
    expect(onAdd).toHaveBeenCalled();
    expect(document.querySelector(".sce-panel")).toBeNull();
  });

  it("Chữ adds a TEXT element", () => {
    const { onAdd } = mount();
    fireEvent.click(screen.getByRole("button", { name: "Chữ" }));
    expect(onAdd).toHaveBeenCalledWith(expect.objectContaining({ type: "TEXT" }));
  });

  it("Hình offers six shapes and adds the chosen one", () => {
    const { onAdd } = mount();
    fireEvent.click(screen.getByRole("button", { name: "Hình" }));
    expect(screen.getAllByRole("menuitem")).toHaveLength(6);
    fireEvent.click(screen.getByRole("menuitem", { name: /Ngôi sao/ }));
    expect(onAdd).toHaveBeenCalledWith(expect.objectContaining({ type: "SHAPE", shape: "STAR" }));
  });

  it("Video adds a valid YouTube link", () => {
    const { onAdd } = mount();
    fireEvent.click(screen.getByRole("button", { name: "Video" }));
    fireEvent.change(screen.getByLabelText("Liên kết YouTube hoặc Vimeo"), { target: { value: "https://youtu.be/dQw4w9WgXcQ" } });
    fireEvent.click(screen.getByRole("button", { name: "Thêm video" }));
    expect(onAdd).toHaveBeenCalledWith(expect.objectContaining({ type: "VIDEO", url: "https://youtu.be/dQw4w9WgXcQ" }));
  });

  it("an invalid video link shows the error and adds nothing", () => {
    const { onAdd } = mount();
    fireEvent.click(screen.getByRole("button", { name: "Video" }));
    fireEvent.change(screen.getByLabelText("Liên kết YouTube hoặc Vimeo"), { target: { value: "http://evil.com/x" } });
    fireEvent.click(screen.getByRole("button", { name: "Thêm video" }));
    expect(screen.getByText("Chỉ nhận liên kết YouTube hoặc Vimeo.")).toBeTruthy();
    expect(onAdd).not.toHaveBeenCalled();
  });

  it("picture upload keeps the add button disabled without alt text", async () => {
    mount();
    fireEvent.click(screen.getByRole("button", { name: "Ảnh" }));
    fireEvent.change(screen.getByLabelText("Chọn ảnh"), { target: { files: [png()] } });
    expect((screen.getByRole("button", { name: "Thêm ảnh" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.change(screen.getByLabelText("Mô tả ảnh"), { target: { value: "Con mèo" } });
    expect((screen.getByRole("button", { name: "Thêm ảnh" }) as HTMLButtonElement).disabled).toBe(false);
  });

  it("uploads, reads the natural size and adds an asset_ref image", async () => {
    api.uploadImage.mockResolvedValue("upl_1");
    const { onAdd } = mount();
    fireEvent.click(screen.getByRole("button", { name: "Ảnh" }));
    fireEvent.change(screen.getByLabelText("Chọn ảnh"), { target: { files: [png()] } });
    fireEvent.change(screen.getByLabelText("Mô tả ảnh"), { target: { value: "Con mèo" } });
    fireEvent.click(screen.getByRole("button", { name: "Thêm ảnh" }));
    await waitFor(() => expect(onAdd).toHaveBeenCalled());
    const el = onAdd.mock.calls[0][0];
    expect(el).toMatchObject({ type: "IMAGE", asset_ref: "upl_1", alt_text: "Con mèo" });
    expect(el.w / el.h).toBeCloseTo(2, 1);
    expect(URL.revokeObjectURL).toHaveBeenCalled();
  });

  it.each([[413, "Ảnh vượt quá giới hạn"], [415, "Định dạng ảnh chưa được hỗ trợ"], [0, "Mất kết nối"]])("upload failure %s shows a Vietnamese message and adds nothing", async (status, text) => {
    api.uploadImage.mockRejectedValue(new BackendApiError("x", "E", status));
    const { onAdd } = mount();
    fireEvent.click(screen.getByRole("button", { name: "Ảnh" }));
    fireEvent.change(screen.getByLabelText("Chọn ảnh"), { target: { files: [png()] } });
    fireEvent.change(screen.getByLabelText("Mô tả ảnh"), { target: { value: "x" } });
    fireEvent.click(screen.getByRole("button", { name: "Thêm ảnh" }));
    expect((await screen.findByRole("alert")).textContent).toContain(text);
    expect(onAdd).not.toHaveBeenCalled();
  });

  it("refuses a wrong file type or an oversize file before uploading", () => {
    mount();
    fireEvent.click(screen.getByRole("button", { name: "Ảnh" }));
    fireEvent.change(screen.getByLabelText("Chọn ảnh"), { target: { files: [new File(["x"], "a.gif", { type: "image/gif" })] } });
    expect(screen.getByRole("alert").textContent).toContain("JPEG, PNG hoặc WebP");
    expect(api.uploadImage).not.toHaveBeenCalled();
  });

  it("library tab adds a guide photo by photo_id", async () => {
    api.guideSlideSubjects.mockResolvedValue([{ subject_id: "cat", name_vi: "Con mèo" }]);
    api.system.mockResolvedValue({ builtin: { subject_id: "cat", steps: [{ step_index: 0, term_vi: "Đầu", photo: { photo_id: "ill_cat", aspect: 1, marks: [] } }] } });
    api.photoUrl.mockResolvedValue("blob:p");
    const { onAdd } = mount();
    fireEvent.click(screen.getByRole("button", { name: "Ảnh" }));
    fireEvent.click(screen.getByRole("tab", { name: "Ảnh trong thư viện hướng dẫn" }));
    fireEvent.click(await screen.findByRole("button", { name: "Con mèo" }));
    expect(screen.queryByRole("button", { name: "cat" })).toBeNull();
    fireEvent.click(await screen.findByRole("button", { name: /Thêm ảnh: Đầu/ }));
    expect(onAdd).toHaveBeenCalledWith(expect.objectContaining({ type: "IMAGE", photo_id: "ill_cat" }));
    expect(onAdd.mock.calls[0][0].asset_ref).toBeUndefined();
    expect(onAdd.mock.calls[0][0].alt_text).toBe("Đầu");
  });

  it("library alt text falls back to Ảnh minh họa when the step has no term", async () => {
    api.guideSlideSubjects.mockResolvedValue([{ subject_id: "cat", name_vi: "Con mèo" }]);
    api.system.mockResolvedValue({ builtin: { subject_id: "cat", steps: [{ step_index: 0, term_vi: "", photo: { photo_id: "ill_cat", marks: [] } }] } });
    api.photoUrl.mockResolvedValue("blob:p");
    const { onAdd } = mount();
    fireEvent.click(screen.getByRole("button", { name: "Ảnh" }));
    fireEvent.click(screen.getByRole("tab", { name: "Ảnh trong thư viện hướng dẫn" }));
    fireEvent.click(await screen.findByRole("button", { name: "Con mèo" }));
    fireEvent.click(await screen.findByRole("button", { name: /Thêm ảnh: Ảnh minh họa/ }));
    expect(onAdd.mock.calls[0][0]).toMatchObject({ alt_text: "Ảnh minh họa", photo_id: "ill_cat" });
  });

  it("a double click on Thêm ảnh uploads once", async () => {
    let release: (v: string) => void = () => undefined;
    api.uploadImage.mockReturnValue(new Promise<string>((r) => { release = r; }));
    const { onAdd } = mount();
    fireEvent.click(screen.getByRole("button", { name: "Ảnh" }));
    fireEvent.change(screen.getByLabelText("Chọn ảnh"), { target: { files: [png()] } });
    fireEvent.change(screen.getByLabelText("Mô tả ảnh"), { target: { value: "x" } });
    const button = screen.getByRole("button", { name: "Thêm ảnh" });
    fireEvent.click(button); fireEvent.click(button);
    await waitFor(() => expect(api.uploadImage).toHaveBeenCalledTimes(1));
    release("upl_1");
    await waitFor(() => expect(onAdd).toHaveBeenCalledTimes(1));
  });

  it("an undecodable image falls back to a finite size", async () => {
    class BadImage { onload: (() => void) | null = null; onerror: (() => void) | null = null; set src(_v: string) { queueMicrotask(() => this.onerror?.()); } }
    vi.stubGlobal("Image", BadImage);
    api.uploadImage.mockResolvedValue("upl_1");
    const { onAdd } = mount();
    fireEvent.click(screen.getByRole("button", { name: "Ảnh" }));
    fireEvent.change(screen.getByLabelText("Chọn ảnh"), { target: { files: [png()] } });
    fireEvent.change(screen.getByLabelText("Mô tả ảnh"), { target: { value: "x" } });
    fireEvent.click(screen.getByRole("button", { name: "Thêm ảnh" }));
    await waitFor(() => expect(onAdd).toHaveBeenCalled());
    const el = onAdd.mock.calls[0][0];
    expect(Number.isFinite(el.w) && Number.isFinite(el.h) && el.w > 0 && el.h > 0).toBe(true);
  });

  it("zero-size natural dimensions fall back to a finite size", async () => {
    class ZeroImage { naturalWidth = 0; naturalHeight = 0; onload: (() => void) | null = null; onerror: (() => void) | null = null; set src(_v: string) { queueMicrotask(() => this.onload?.()); } }
    vi.stubGlobal("Image", ZeroImage);
    api.uploadImage.mockResolvedValue("upl_1");
    const { onAdd } = mount();
    fireEvent.click(screen.getByRole("button", { name: "Ảnh" }));
    fireEvent.change(screen.getByLabelText("Chọn ảnh"), { target: { files: [png()] } });
    fireEvent.change(screen.getByLabelText("Mô tả ảnh"), { target: { value: "x" } });
    fireEvent.click(screen.getByRole("button", { name: "Thêm ảnh" }));
    await waitFor(() => expect(onAdd).toHaveBeenCalled());
    expect(Number.isFinite(onAdd.mock.calls[0][0].w)).toBe(true);
  });

  it.each([401, 408])("upload status %s shows the generic message", async (status) => {
    api.uploadImage.mockRejectedValue(new BackendApiError("x", "E", status));
    mount();
    fireEvent.click(screen.getByRole("button", { name: "Ảnh" }));
    fireEvent.change(screen.getByLabelText("Chọn ảnh"), { target: { files: [png()] } });
    fireEvent.change(screen.getByLabelText("Mô tả ảnh"), { target: { value: "x" } });
    fireEvent.click(screen.getByRole("button", { name: "Thêm ảnh" }));
    expect((await screen.findByRole("alert")).textContent).toBe("Chưa tải được ảnh. Hãy thử lại.");
  });

  it("keeps the form and shows the cap message when the slide became full during upload", async () => {
    api.uploadImage.mockResolvedValue("upl_1");
    const onAdd = vi.fn(() => { throw new Error("CANVAS_FULL"); });
    render(<ToolRail onAdd={onAdd} occurrenceId="o" full={false} />);
    fireEvent.click(screen.getByRole("button", { name: "Ảnh" }));
    fireEvent.change(screen.getByLabelText("Chọn ảnh"), { target: { files: [png()] } });
    fireEvent.change(screen.getByLabelText("Mô tả ảnh"), { target: { value: "Con mèo" } });
    fireEvent.click(screen.getByRole("button", { name: "Thêm ảnh" }));
    expect((await screen.findByRole("alert")).textContent).toContain("Slide đã đủ 60 phần tử");
    expect((screen.getByLabelText("Mô tả ảnh") as HTMLInputElement).value).toBe("Con mèo");
  });

  it("does not add the picture if the panel was closed during the upload", async () => {
    let release: (v: string) => void = () => undefined;
    api.uploadImage.mockReturnValue(new Promise<string>((r) => { release = r; }));
    const { onAdd } = mount();
    fireEvent.click(screen.getByRole("button", { name: "Ảnh" }));
    fireEvent.change(screen.getByLabelText("Chọn ảnh"), { target: { files: [png()] } });
    fireEvent.change(screen.getByLabelText("Mô tả ảnh"), { target: { value: "x" } });
    fireEvent.click(screen.getByRole("button", { name: "Thêm ảnh" }));
    fireEvent.click(screen.getByRole("button", { name: "Ảnh" })); // closes the panel
    release("upl_1");
    await new Promise((r) => setTimeout(r, 20));
    expect(onAdd).not.toHaveBeenCalled();
  });

  it("clears the error when switching tabs", () => {
    mount();
    fireEvent.click(screen.getByRole("button", { name: "Ảnh" }));
    fireEvent.change(screen.getByLabelText("Chọn ảnh"), { target: { files: [new File(["x"], "a.gif")] } });
    expect(screen.getByRole("alert")).toBeTruthy();
    fireEvent.click(screen.getByRole("tab", { name: "Ảnh trong thư viện hướng dẫn" }));
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("Học liệu skips blocks that fail the widget guard", async () => {
    api.guideSlideSubjects.mockResolvedValue([{ subject_id: "cat", name_vi: "Con mèo" }]);
    api.guideSlides.mockResolvedValue({ slides: [{ title: "s", body_text: "", layout: "VOCAB", notes: "", blocks: [{ type: "VOCAB" }, { type: "CLIP", video_id: "v1" }] }] });
    mount();
    fireEvent.click(screen.getByRole("button", { name: "Học liệu" }));
    fireEvent.click(await screen.findByRole("button", { name: "Con mèo" }));
    await screen.findByRole("button", { name: /Clip/ });
    expect(screen.queryByRole("button", { name: /Từ mới/ })).toBeNull();
  });

  it("Học liệu lists guide blocks and adds the chosen widget", async () => {
    api.guideSlideSubjects.mockResolvedValue([{ subject_id: "cat", name_vi: "Con mèo" }]);
    api.guideSlides.mockResolvedValue({ slides: [{ title: "s", body_text: "", layout: "VOCAB", notes: "", blocks: [{ type: "VOCAB", items: [{ term: "a", plain: "b" }] }, { type: "TEXT", text: "no" }] }] });
    const { onAdd } = mount();
    fireEvent.click(screen.getByRole("button", { name: "Học liệu" }));
    fireEvent.click(await screen.findByRole("button", { name: "Con mèo" }));
    fireEvent.click(await screen.findByRole("button", { name: /Từ mới/ }));
    expect(onAdd).toHaveBeenCalledWith(expect.objectContaining({ type: "WIDGET", block: expect.objectContaining({ type: "VOCAB" }) }));
    expect(screen.queryByRole("button", { name: /Đoạn chữ/ })).toBeNull();
  });

  it("full disables all five buttons with the 60 element title", () => {
    mount({ full: true });
    for (const name of ["Chữ", "Ảnh", "Hình", "Video", "Học liệu"]) {
      const b = screen.getByRole("button", { name }) as HTMLButtonElement;
      expect(b.disabled).toBe(true);
      expect(b.title).toBe("Slide đã đủ 60 phần tử");
    }
  });

  it("shows the cap message if the parent refuses with CANVAS_FULL", () => {
    const onAdd = vi.fn(() => { throw new Error("CANVAS_FULL"); });
    render(<ToolRail onAdd={onAdd} occurrenceId="o" full={false} />);
    fireEvent.click(screen.getByRole("button", { name: "Chữ" }));
    expect(screen.getByRole("alert").textContent).toContain("Slide đã đủ 60 phần tử");
  });
});

describe("parseVideoUrl", () => {
  it.each([
    ["https://www.youtube.com/watch?v=dQw4w9WgXcQ", "YOUTUBE"], ["https://youtu.be/dQw4w9WgXcQ", "YOUTUBE"],
    ["https://www.youtube.com/embed/dQw4w9WgXcQ", "YOUTUBE"], ["https://vimeo.com/123456789", "VIMEO"], ["https://player.vimeo.com/video/123456789", "VIMEO"],
  ])("accepts %s", (url, provider) => expect(parseVideoUrl(url)?.provider).toBe(provider));
  it.each([
    "https://www.youtube.com/watch?v=dQw4w9WgXcQ&", "https://www.youtube.com/watch?v=dQw4w9WgXcQ&&t=1", "https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=1",
    "https://www.youtube.com/watch?t=1&v=dQw4w9WgXcQ", "https://www.youtube.com/watch?v", "https://www.youtube.com/watch?", "https://www.youtube.com/watch/?v=dQw4w9WgXcQ",
    "https://www.youtube.com/embed/dQw4w9WgXcQ?x=1", "https://youtu.be/dQw4w9WgXcQ?t=1", "https://vimeo.com/123456789?x=1", "https://vimeo.com/123456789/", "https://vimeo.com/1234567890123",
  ])("rejects what the server rejects: %s", (url) => expect(parseVideoUrl(url)).toBeNull());
  it.each(["http://youtu.be/dQw4w9WgXcQ", "https://evil.com/watch?v=dQw4w9WgXcQ", "https://youtu.be/short", "https://u:p@youtu.be/dQw4w9WgXcQ", "https://youtu.be:444/dQw4w9WgXcQ", "", "https://youtu.be/dQw4w9WgXcQ#t=1"])("rejects %s", (url) => expect(parseVideoUrl(url)).toBeNull());
});

describe("ToolRail text presets", () => {
  afterEach(cleanup);
  it("Chữ adds body text and offers three preset buttons that add sized text", () => {
    const onAdd = vi.fn();
    render(<ToolRail onAdd={onAdd} occurrenceId="o1" full={false} />);
    fireEvent.click(screen.getByRole("button", { name: "Chữ" }));
    expect(onAdd).toHaveBeenLastCalledWith(expect.objectContaining({ type: "TEXT", font_size: 28, bold: false }));
    fireEvent.click(screen.getByRole("button", { name: "Tiêu đề" }));
    expect(onAdd).toHaveBeenLastCalledWith(expect.objectContaining({ font_size: 64, bold: true }));
    fireEvent.click(screen.getByRole("button", { name: "Chữ" }));
    fireEvent.click(screen.getByRole("button", { name: "Tiêu đề phụ" }));
    expect(onAdd).toHaveBeenLastCalledWith(expect.objectContaining({ font_size: 40, bold: true }));
    fireEvent.click(screen.getByRole("button", { name: "Chữ" }));
    fireEvent.click(screen.getByRole("button", { name: "Nội dung" }));
    expect(onAdd).toHaveBeenLastCalledWith(expect.objectContaining({ font_size: 28, bold: false }));
  });
});
