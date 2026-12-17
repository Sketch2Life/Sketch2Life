import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { GuideStudio } from "../GuideStudio";
import { guideApi, type GuideWorkspace } from "../guideApi";
import { changedParts, tourOrder } from "../guideEditorLogic";
import { zoomTransform } from "../guideChildLogic";

const mark = { label: "Tai", note: "Tai nghe rất tốt.", x: 0.1, y: 0.1, w: 0.2, h: 0.2 };
const step = (i: number) => ({
  step_index: i, term_vi: `Bộ phận ${i}`, callout_vi: `Chú thích ${i}`,
  knowledge: { core_vi: "Lời chính.", more_vi: "Lời thêm.", challenge_vi: "Bé thấy gì?" },
  photo: { photo_id: "ill_rabbit", aspect: 1, focus: null, marks: [mark], origin: "illustration" }, videos: [], tour: [],
});
const learning = { subject_id: "rabbit", steps: [step(1), step(2)] };
const meta = { guide_id: "g_1", subject_id: "rabbit", name: "Thỏ của tôi", owner: "u", based_on: "system" as const, status: "DRAFT" as const, created_at: "", updated_at: "", review: {} };
const work = (checks: GuideWorkspace["checks"] = []): GuideWorkspace => ({
  builtin: learning, preview: learning, missing_audio: [], checks,
  guide: { ...meta, schema_version: "sketch2life.guide-customization.v1", status: "DRAFT", uploads: {}, steps: [] },
});

beforeEach(() => {
  vi.spyOn(guideApi, "subjects").mockResolvedValue([{ subject_id: "rabbit", step_count: 2, has_draft: false, is_published: false, my_guides: 1, in_review: 0 }]);
  vi.spyOn(guideApi, "guides").mockResolvedValue([meta]);
  vi.spyOn(guideApi, "library").mockResolvedValue([]);
  vi.spyOn(guideApi, "topics").mockResolvedValue([{ topic_id: "animals", name_vi: "Động vật", builtin: true }]);
  vi.spyOn(guideApi, "newSubjects").mockResolvedValue([]);
  vi.spyOn(guideApi, "photoUrl").mockResolvedValue("blob:p");
  vi.stubGlobal("URL", Object.assign(URL, { revokeObjectURL: vi.fn() }));
});
afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

it("lists my guides and opens one with the editor and the live preview side by side", async () => {
  vi.spyOn(guideApi, "guide").mockResolvedValue(work());
  render(<GuideStudio role="teacher" />);
  fireEvent.click(await screen.findByRole("button", { name: /Của tôi \(1\)/ }));
  fireEvent.click(await screen.findByRole("button", { name: "Mở bản của tôi: Thỏ của tôi" }));
  expect(await screen.findByRole("region", { name: "Bé sẽ thấy" })).toBeTruthy();
  expect(screen.getByRole("button", { name: "Phát" })).toBeTruthy();
  expect((screen.getByRole("button", { name: "Gửi duyệt" }) as HTMLButtonElement).disabled).toBe(true);
});

it("shows a gallery card for each subject that draws itself on hover and opens the details", async () => {
  const lineart = vi.spyOn(guideApi, "lineart").mockResolvedValue([[{ shape: "polyline", points: [[10, 10], [20, 10], [20, 20]] }]]);
  vi.spyOn(guideApi, "system").mockResolvedValue({
    builtin: learning, preview: learning, missing_audio: [], checks: [], is_published: false,
    draft: { schema_version: "sketch2life.guide-customization.v1", subject_id: "rabbit", status: "DRAFT", uploads: {}, steps: [] },
  } as never);
  const create = vi.spyOn(guideApi, "createGuide").mockResolvedValue({ guide: meta } as never);
  vi.spyOn(guideApi, "guide").mockResolvedValue(work());
  const { container } = render(<GuideStudio role="teacher" />);
  const card = await screen.findByRole("button", { name: "Xem Thỏ" });
  await waitFor(() => expect(container.querySelector("img.gg-photo")?.getAttribute("src")).toBe("/guide-covers/rabbit.jpg"));
  expect(container.querySelector(".gg-line.is-new")).toBeNull();
  fireEvent.mouseEnter(card.closest("li")!);
  await waitFor(() => expect(container.querySelector(".gg-line.is-new")).toBeTruthy());
  expect(lineart).toHaveBeenCalledWith("rabbit");
  fireEvent.click(card);
  fireEvent.click(await screen.findByRole("button", { name: "Lưu về bản của tôi" }));
  await waitFor(() => expect(create).toHaveBeenCalledWith("rabbit", "Thỏ của tôi", true));
  expect(await screen.findByRole("region", { name: "Bé sẽ thấy" })).toBeTruthy();
});

it("filters the gallery to my guides and by what is typed", async () => {
  render(<GuideStudio role="teacher" />);
  await screen.findByRole("button", { name: "Xem Thỏ" });
  fireEvent.click(screen.getByRole("button", { name: /Của tôi \(1\)/ }));
  expect(screen.queryByRole("button", { name: "Xem Thỏ" })).toBeNull();
  expect(screen.getByRole("button", { name: "Mở bản của tôi: Thỏ của tôi" })).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Thư viện" }));
  fireEvent.change(screen.getByLabelText("Tìm hướng dẫn vẽ"), { target: { value: "xe buýt" } });
  expect(screen.queryByRole("button", { name: "Xem Thỏ" })).toBeNull();
  expect(screen.getByRole("status").textContent).toContain("Không có hướng dẫn phù hợp");
});

it("shows the rule checks beside the editor and blocks sending when one is an error", async () => {
  vi.spyOn(guideApi, "guide").mockResolvedValue(work([{ code: "REVIEW_CONTACT_IN_TEXT", level: "error", message_vi: "Có liên kết.", step_index: 1 }]));
  render(<GuideStudio role="teacher" />);
  fireEvent.click(await screen.findByRole("button", { name: /Của tôi \(1\)/ }));
  fireEvent.click(await screen.findByRole("button", { name: "Mở bản của tôi: Thỏ của tôi" }));
  expect(await screen.findByText(/Có liên kết\./)).toBeTruthy();
  expect((screen.getByRole("button", { name: "Gửi duyệt" }) as HTMLButtonElement).disabled).toBe(true);
});

it("lets an admin reject only with a reason", async () => {
  vi.spyOn(guideApi, "guides").mockResolvedValue([{ ...meta, status: "IN_REVIEW", review: { submitted_at: "2026-12-16T01:00:00Z" } }]);
  vi.spyOn(guideApi, "guide").mockResolvedValue(work());
  const reject = vi.spyOn(guideApi, "reject").mockResolvedValue(meta);
  render(<GuideStudio role="admin" />);
  fireEvent.click(await screen.findByRole("button", { name: /Chờ duyệt \(1\)/ }));
  fireEvent.click(await screen.findByRole("button", { name: "Xem và duyệt Thỏ của tôi" }));
  const send = await screen.findByRole("button", { name: "Trả lại" }) as HTMLButtonElement;
  expect(send.disabled).toBe(true);
  fireEvent.change(screen.getByLabelText(/Lý do trả lại/), { target: { value: "Câu dài quá." } });
  fireEvent.click(send);
  await waitFor(() => expect(reject).toHaveBeenCalledWith("g_1", "Câu dài quá."));
});

it("reads what changed and the order the child is told things", () => {
  const doc = { schema_version: "sketch2life.guide-customization.v1" as const, subject_id: "rabbit", status: "DRAFT" as const, uploads: {},
    steps: [{ step_index: 2, texts: { term_vi: "Tai" }, videos: [{ url: "x", label_vi: "v", start: 0, end: 5 }] }] };
  expect(changedParts(doc)).toEqual([{ step: 2, parts: ["chữ", "video"] }]);
  expect(tourOrder({ x: 0, y: 0, w: 0.5, h: 0.5 }, [{ label: "Mắt" }]).map((p) => p.kind)).toEqual(["zoom", "stop"]);
  expect(zoomTransform({ x: 0.25, y: 0.25, w: 0.5, h: 0.5 })).toContain("scale(2)");
});

it("shows what others shared in the library and saves a copy to my guides", async () => {
  const shared = { ...meta, guide_id: "g_aaaaaaaaaaaa", name: "Thỏ của cô Ba", visibility: "TEACHERS" as const, is_mine: false };
  vi.spyOn(guideApi, "library").mockResolvedValue([shared]);
  const open = vi.spyOn(guideApi, "libraryGuide").mockResolvedValue(work());
  const copy = vi.spyOn(guideApi, "copyFromLibrary").mockResolvedValue({ guide: meta } as never);
  vi.spyOn(guideApi, "guide").mockResolvedValue(work());
  render(<GuideStudio role="teacher" />);
  fireEvent.click(await screen.findByRole("button", { name: "Thư viện" }));
  fireEvent.click(await screen.findByRole("button", { name: "Xem mẫu Thỏ của cô Ba" }));
  await waitFor(() => expect(open).toHaveBeenCalledWith("g_aaaaaaaaaaaa"));
  fireEvent.click(await screen.findByRole("button", { name: /Lưu về bản của tôi/ }));
  await waitFor(() => expect(copy).toHaveBeenCalledWith(meta.guide_id, expect.any(String)));
});

it("makes a new subject from a picture in a dialog, then shares a guide of mine with the school", async () => {
  const made = { subject_id: "u_0123456789", name_vi: "Con rùa", topic_id: "animals", scope: "PLATFORM" as const, organization_id: null, status: "DRAFT" as const, picture_id: "up_abc", created_at: "x", updated_at: "x", strokes: [[[[10, 10], [20, 20]]], [[[30, 30], [40, 40]]]] as [number, number][][][], texts: [{ label_vi: "Phần 1", instruction_vi: "Vẽ phần thứ 1 theo nét đỏ." }, { label_vi: "Phần 2", instruction_vi: "Vẽ phần thứ 2 theo nét đỏ." }], texts_done: false };
  const create = vi.spyOn(guideApi, "createNewSubject").mockResolvedValue(made);
  vi.spyOn(guideApi, "newSubject").mockResolvedValue(made);
  vi.spyOn(guideApi, "photoUrl").mockResolvedValue("blob:p");
  vi.spyOn(guideApi, "guide").mockResolvedValue(work());
  const share = vi.spyOn(guideApi, "setVisibility").mockResolvedValue({ ...meta, visibility: "SCHOOL" });
  render(<GuideStudio role="admin" />);
  expect(screen.queryByRole("button", { name: "Tạo mới" })).toBeNull(); // only in "Của tôi"
  fireEvent.click(await screen.findByRole("button", { name: /Của tôi/ }));
  fireEvent.click(await screen.findByRole("button", { name: "Tạo mới" }));
  const create_ = await screen.findByRole("button", { name: "Tạo và cắt nét" });
  expect((create_ as HTMLButtonElement).disabled).toBe(true); // name and picture are needed
  fireEvent.change(screen.getByPlaceholderText("Ví dụ: con rùa"), { target: { value: "Con rùa" } });
  fireEvent.change(screen.getByLabelText("Chủ đề"), { target: { value: "Động vật" } });
  const file = new File(["x"], "rua.png", { type: "image/png" });
  vi.stubGlobal("URL", Object.assign(URL, { createObjectURL: vi.fn(() => "blob:new"), revokeObjectURL: vi.fn() }));
  fireEvent.change(screen.getByLabelText("Chọn ảnh nét vẽ"), { target: { files: [file] } });
  await waitFor(() => expect((create_ as HTMLButtonElement).disabled).toBe(false));
  fireEvent.click(create_);
  await waitFor(() => expect(create).toHaveBeenCalledWith({ file, name_vi: "Con rùa", topic_id: "animals", scope: "PLATFORM" }));
  expect(await screen.findByRole("img", { name: /Các nét của 2 bước đầu/ })).toBeTruthy();
  expect(screen.getByText(/cắt thành 2 bước vẽ/)).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Danh sách" }));
  fireEvent.click(await screen.findByRole("button", { name: /Của tôi/ }));
  fireEvent.click(await screen.findByRole("button", { name: /Thỏ của tôi/ }));
  fireEvent.change(await screen.findByLabelText("Ai xem được bài này"), { target: { value: "SCHOOL" } });
  await waitFor(() => expect(share).toHaveBeenCalledWith(meta.guide_id, "SCHOOL"));
});

it("lets a teacher choose school or platform for a new subject, and an admin manage topics", async () => {
  const topics = vi.spyOn(guideApi, "topics").mockResolvedValue([{ topic_id: "animals", name_vi: "Động vật", builtin: true }, { topic_id: "t_1", name_vi: "Thực vật", builtin: false }]);
  const add = vi.spyOn(guideApi, "addTopic").mockResolvedValue({ topic_id: "t_2", name_vi: "Đồ vật", builtin: false });
  const remove = vi.spyOn(guideApi, "removeTopic").mockResolvedValue();
  vi.stubGlobal("confirm", () => true);
  const { unmount } = render(<GuideStudio role="teacher" />);
  fireEvent.click(await screen.findByRole("button", { name: /Của tôi/ }));
  fireEvent.click(await screen.findByRole("button", { name: "Tạo mới" }));
  expect(await screen.findByLabelText(/Trường của tôi/)).toBeTruthy();
  expect(screen.getByLabelText(/Cả nền tảng/)).toBeTruthy();
    unmount();
  render(<GuideStudio role="admin" />);
  fireEvent.click(await screen.findByRole("button", { name: "Chủ đề" }));
  expect(await screen.findByText("Có sẵn")).toBeTruthy();
  fireEvent.change(screen.getByLabelText("Tên chủ đề mới"), { target: { value: "Đồ vật" } });
  fireEvent.click(screen.getByRole("button", { name: "Thêm" }));
  await waitFor(() => expect(add).toHaveBeenCalledWith("Đồ vật"));
  fireEvent.click(await screen.findByRole("button", { name: "Xóa Thực vật" }));
  await waitFor(() => expect(remove).toHaveBeenCalledWith("t_1"));
  expect(topics).toHaveBeenCalled();
});


it("saves a library card to my guides straight from the card without opening it", async () => {
  const create = vi.spyOn(guideApi, "createGuide").mockResolvedValue({ guide: meta } as never);
  vi.spyOn(guideApi, "guide").mockResolvedValue(work());
  render(<GuideStudio role="teacher" />);
  fireEvent.click(await screen.findByRole("button", { name: "Lưu về của tôi: Thỏ" }));
  await waitFor(() => expect(create).toHaveBeenCalledWith("rabbit", "Thỏ của tôi", true));
});


it("writes the step texts of a new subject, then sends it to be reviewed", async () => {
  const made = { subject_id: "u_0123456789", name_vi: "Con rùa", topic_id: null, topic_name: "Bò sát", scope: "PLATFORM" as const, organization_id: null, status: "DRAFT" as const, picture_id: "up_abc", created_at: "x", updated_at: "x", strokes: [[[[10, 10], [20, 20]]], [[[30, 30], [40, 40]]]] as [number, number][][][], texts: [{ label_vi: "Phần 1", instruction_vi: "a" }, { label_vi: "Phần 2", instruction_vi: "b" }], texts_done: false };
  vi.spyOn(guideApi, "newSubjects").mockResolvedValue([{ ...made, step_count: 2, is_mine: true }]);
  vi.spyOn(guideApi, "newSubject").mockResolvedValue(made);
  vi.spyOn(guideApi, "photoUrl").mockResolvedValue("blob:p");
  const write = vi.spyOn(guideApi, "writeTexts").mockResolvedValue({ ...made, texts_done: true, texts: [{ label_vi: "Đầu", instruction_vi: "a" }, { label_vi: "Phần 2", instruction_vi: "b" }] });
  const submit = vi.spyOn(guideApi, "submitNewSubject").mockResolvedValue({ ...made, texts_done: true, status: "IN_REVIEW" });
  render(<GuideStudio role="teacher" />);
  fireEvent.click(await screen.findByRole("button", { name: /Của tôi/ }));
  fireEvent.click(await screen.findByRole("button", { name: /Mở chủ thể mới: Con rùa/ }));
  expect((await screen.findAllByText(/Bò sát/)).length).toBeGreaterThan(0); // the typed topic waits for approval
  expect((screen.getByRole("button", { name: "Gửi duyệt" }) as HTMLButtonElement).disabled).toBe(true); // texts are not saved yet
  fireEvent.change(await screen.findByLabelText("Tên phần bước 1"), { target: { value: "Đầu" } });
  fireEvent.click(screen.getByRole("button", { name: "Lưu chữ" }));
  await waitFor(() => expect(write).toHaveBeenCalledWith("u_0123456789", [{ label_vi: "Đầu", instruction_vi: "a" }, { label_vi: "Phần 2", instruction_vi: "b" }]));
  await waitFor(() => expect((screen.getByRole("button", { name: "Gửi duyệt" }) as HTMLButtonElement).disabled).toBe(false));
  fireEvent.click(screen.getByRole("button", { name: "Gửi duyệt" }));
  await waitFor(() => expect(submit).toHaveBeenCalledWith("u_0123456789"));
});

it("lets a reviewer approve a new subject and needs a reason to refuse one", async () => {
  const { GuideSubjectReview } = await import("../GuideSubjectReview");
  const item = { subject_id: "u_0123456789", name_vi: "Con rùa", topic_id: null, topic_name: "Bò sát", scope: "SCHOOL" as const, organization_id: "s1", status: "IN_REVIEW" as const, picture_id: "up_abc", created_at: "x", updated_at: "x", strokes: [[[[10, 10], [20, 20]]]] as [number, number][][][], texts: [{ label_vi: "Mai", instruction_vi: "Vẽ mai rùa." }], texts_done: true };
  const queue = vi.spyOn(guideApi, "subjectQueue").mockResolvedValue([item]);
  const approve = vi.spyOn(guideApi, "approveNewSubject").mockResolvedValue({ ...item, status: "APPROVED" });
  const reject = vi.spyOn(guideApi, "rejectNewSubject").mockResolvedValue({ ...item, status: "REJECTED" });
  render(<GuideSubjectReview />);
  expect(await screen.findByText(/Chủ đề mới “Bò sát” sẽ được tạo khi duyệt/)).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Từ chối" }));
  expect(reject).not.toHaveBeenCalled(); // no reason yet
  fireEvent.change(screen.getByLabelText("Lý do từ chối Con rùa"), { target: { value: "Chưa rõ nét" } });
  fireEvent.click(screen.getByRole("button", { name: "Từ chối" }));
  await waitFor(() => expect(reject).toHaveBeenCalledWith("u_0123456789", "Chưa rõ nét"));
  fireEvent.click(screen.getByRole("button", { name: "Duyệt" }));
  await waitFor(() => expect(approve).toHaveBeenCalledWith("u_0123456789"));
  expect(queue).toHaveBeenCalled();
});


it("shares a guide of mine with parents, which sends it to an admin to approve", async () => {
  vi.spyOn(guideApi, "guide").mockResolvedValue(work());
  const share = vi.spyOn(guideApi, "setVisibility").mockResolvedValue({ ...meta, visibility: "PARENTS", status: "IN_REVIEW" });
  render(<GuideStudio role="teacher" />);
  fireEvent.click(await screen.findByRole("button", { name: /Của tôi/ }));
  fireEvent.click(await screen.findByRole("button", { name: /Thỏ của tôi/ }));
  const select = await screen.findByLabelText("Ai xem được bài này");
  expect(screen.getByRole("option", { name: /Phụ huynh \(admin duyệt\)/ })).toBeTruthy();
  fireEvent.change(select, { target: { value: "PARENTS" } });
  await waitFor(() => expect(share).toHaveBeenCalledWith(meta.guide_id, "PARENTS"));
  expect(await screen.findByText(/Đã gửi admin duyệt/)).toBeTruthy();
});
