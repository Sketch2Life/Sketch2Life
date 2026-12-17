import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type {
  SvgCatalogAssetResponseV1,
  SvgGuideRevisionReceiptV1,
} from "../../../../shared/api/teacherSvgCatalogApi";
import { TeacherSvgCatalogPage } from "../TeacherSvgCatalogPage";

const api = vi.hoisted(() => ({
  listSvgCatalogAssets: vi.fn(),
  createSvgCatalogAsset: vi.fn(),
  listSvgGuideRevisions: vi.fn(),
  createSvgGuideRevision: vi.fn(),
  getSvgCatalogAsset: vi.fn(),
  submitSvgCatalogAsset: vi.fn(),
}));

vi.mock("../../../../shared/api/teacherSvgCatalogApi", () => api);
const asset: SvgCatalogAssetResponseV1 = {
  contract: "SvgCatalogAssetResponseV1",
  catalog_entry_id: "asset-1",
  source_asset_ref: "source/asset-1",
  source_asset_version: 1,
  canonical_asset_ref: "canonical/asset-1",
  canonical_asset_version: 1,
  source_sha256: "a".repeat(64),
  canonical_sha256: "b".repeat(64),
  topic_key: "animals",
  title_vi: "Con mèo",
  alt_text_vi: "Một con mèo",
  source_uri: "https://example.test/cat.svg",
  license_id: "CC0",
  license_uri: "https://example.test/license",
  visibility_scope: "ORGANIZATION",
  organization_id: "org-1",
  source_label: "Trường Mầm Non A",
  created_by: "teacher-author",
  owned_by_viewer: true,
  readiness: "STROKE_READY",
  readiness_reasons: [],
  structural_facts: {},
  review_state: "APPROVED",
  document: {
    schema_version: "SvgDocumentV1",
    view_box: "0 0 100 100",
    paths: ["p1", "p2", "p3", "p4"].map((path_id) => ({ path_id, d: "M 0 0 L 10 10", fill: "none", stroke: "#333", stroke_width: 2 })),
  },
};

const guideRevision: SvgGuideRevisionReceiptV1 = {
  contract: "SvgGuideRevisionReceiptV1",
  guide_revision_id: "guide-rev-1",
  guide_ref: "guide/1",
  guide_revision: 1,
  source_sha256: asset.source_sha256,
  guide_sha256: "c".repeat(64),
  guide: {
    schema_version: "SketchStrokeGuideV3",
    guide_id: "cat-guide",
    title_vi: "Vẽ con mèo",
    source_asset_ref: asset.source_asset_ref,
    source_asset_version: asset.source_asset_version,
    source_sha256: asset.source_sha256,
    parts: [{ part_id: "body", label_vi: "Thân", path_ids: ["p1", "p2", "p3", "p4"], depends_on: [] }],
    stages: ["p1", "p2", "p3", "p4"].map((path_id, index) => ({
      step_index: index + 1,
      instruction_vi: "Bước " + (index + 1),
      part_ids: ["body"],
      new_path_ids: [path_id],
      animation_order: [path_id],
    })),
  },
  authored_by: "teacher-author",
  visibility_scope: "ORGANIZATION",
  organization_id: "org-1",
  review_state: "APPROVED",
};

beforeEach(() => {
  window.history.replaceState(null, "", "/?tab=shapes"); // the old list is reached only through this link now
  window.sketch2lifeConfig = { apiBaseUrl: "https://api.example.test", organizationId: "org-1" };
  api.listSvgCatalogAssets.mockResolvedValue({ items: [{ ...asset, document: null }], total: 1 });
  api.getSvgCatalogAsset.mockResolvedValue(asset);
  api.submitSvgCatalogAsset.mockReset();
  api.listSvgGuideRevisions.mockResolvedValue({ items: [guideRevision] });
  api.createSvgCatalogAsset.mockReset();
  api.createSvgGuideRevision.mockReset();
});

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
  window.sketch2lifeConfig = undefined;
});

async function openDetail() {
  fireEvent.click(await screen.findByRole("button", { name: "Con mèo" }));
  await screen.findByRole("heading", { name: "Con mèo", level: 2 });
}

describe("TeacherSvgCatalogPage", () => {
  it("loads the organization catalog, presents an approved guide, and makes no AI call", async () => {
    const { container } = render(<TeacherSvgCatalogPage />);
    expect(container.querySelector("main")).toBeNull();
    expect(container.querySelector(".s2l-page.teacher-workspace")?.tagName).toBe("DIV");
    expect(await screen.findByRole("heading", { name: "Danh mục hình vẽ" })).toBeTruthy();
    expect(screen.queryByRole("tab")).toBeNull(); // the drawing guides replace the old drawing list
    expect(screen.queryByText("Thư viện tổ chức")).toBeNull();
    expect(screen.getByText("Bản nháp AI chưa khả dụng.").closest(".s2l-page-heading-action")).toBeNull();
    expect(screen.queryByRole("dialog", { name: "Thêm SVG cho tổ chức" })).toBeNull();
    expect(screen.getByRole("button", { name: "Thêm SVG cho tổ chức" })).toBeTruthy();
    expect(api.getSvgCatalogAsset).toHaveBeenCalledTimes(0);
    await openDetail();
    expect(screen.queryByRole("table")).toBeNull();
    expect(await screen.findByText("Phiên bản 1 · 4 bước")).toBeTruthy();
    expect(screen.getByText("Bản nháp AI chưa khả dụng.")).toBeTruthy();
    expect(api.listSvgCatalogAssets).toHaveBeenCalledWith("org-1", { limit: 20, offset: 0 });
    expect(api.listSvgGuideRevisions).toHaveBeenCalledWith("org-1", "asset-1", expect.objectContaining({ limit: 50 }));
    expect(api.createSvgGuideRevision).not.toHaveBeenCalled();
    expect(api.submitSvgCatalogAsset).not.toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: /^(Duyệt|Từ chối)/ })).toBeNull();

    fireEvent.click(await screen.findByRole("button", { name: "Trình chiếu hướng dẫn" }));
    const player = await screen.findByRole("dialog");
    expect(player.textContent).toContain("Bước 1");
    fireEvent.click(screen.getByRole("button", { name: "Bỏ qua hướng dẫn" }));
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("shows an unavailable state for a 503 catalog dependency", async () => {
    api.listSvgCatalogAssets.mockRejectedValue({ status: 503, message: "safe unavailable" });
    render(<TeacherSvgCatalogPage />);
    expect((await screen.findByRole("alert")).textContent).toContain("Dịch vụ đang tạm thời chưa sẵn sàng.");
    expect(screen.getByText("Dịch vụ tạm thời chưa sẵn sàng. Hãy thử lại sau.")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Thử lại" })).toBeTruthy();
  });

  it("shows Vietnamese readiness reasons and replaces unknown codes with a generic note", async () => {
    const flagged = { ...asset, readiness_reasons: ["PATH_COUNT_BELOW_MIN", "UNKNOWN_READINESS_CODE"] };
    api.listSvgCatalogAssets.mockResolvedValue({ items: [flagged], total: 1 });
    api.getSvgCatalogAsset.mockResolvedValue(flagged);
    render(<TeacherSvgCatalogPage />);
    await openDetail();
    const reasonNote = await screen.findByText(/Ghi chú kiểm tra:/);
    expect(reasonNote.textContent).toContain("Hình vẽ chưa có đủ nét độc lập để biên soạn hướng dẫn.");
    expect(reasonNote.textContent).toContain("Một số điều kiện để biên soạn hướng dẫn chưa được đáp ứng.");
    expect(reasonNote.textContent).not.toContain("UNKNOWN_READINESS_CODE");
  });

  it("shows the review state in the list and on the detail card", async () => {
    const waiting = { ...asset, review_state: "PENDING_REVIEW", audience: "PUBLIC" as const, readiness: "REQUIRES_MANUAL_AUTHORING", readiness_reasons: ["EDUCATOR_REVIEW_REQUIRED"] };
    api.listSvgCatalogAssets.mockResolvedValue({ items: [waiting], total: 1 });
    api.getSvgCatalogAsset.mockResolvedValue(waiting);
    render(<TeacherSvgCatalogPage />);
    const assetRow = (await screen.findByRole("button", { name: "Con mèo" })).closest("tr");
    expect(assetRow?.textContent).toContain("Chờ duyệt");
    expect(assetRow?.textContent).toContain("Sẵn sàng sau khi duyệt");
    await openDetail();
    expect(screen.getByText("Đã gửi, đang chờ quản trị viên nội dung duyệt.")).toBeTruthy();
    expect(screen.getByText("Xin công khai cho mọi trường")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Gửi duyệt" })).toBeNull();
  });

  it.each([
    ["Chỉ trường mình", "ORGANIZATION"],
    ["Công khai cho mọi trường", "PUBLIC"],
  ])("submits an own drawing with the exact hashes and the audience %s", async (choice, audience) => {
    const draft = { ...asset, review_state: "NOT_SUBMITTED", latest_guide_sha256: guideRevision.guide_sha256 };
    api.listSvgCatalogAssets.mockResolvedValue({ items: [{ ...draft, document: null }], total: 1 });
    api.getSvgCatalogAsset.mockResolvedValue(draft);
    api.submitSvgCatalogAsset.mockResolvedValue({ ...draft, review_state: "PENDING_REVIEW", audience });
    render(<TeacherSvgCatalogPage />);
    await openDetail();
    expect((screen.getByRole("radio", { name: "Chỉ trường mình" }) as HTMLInputElement).checked).toBe(true);
    fireEvent.click(screen.getByRole("radio", { name: choice }));
    if (audience === "PUBLIC") expect(screen.getByRole("note").textContent).toContain("mọi trường đều nhìn thấy");
    fireEvent.click(screen.getByRole("button", { name: "Gửi duyệt" }));
    expect(await screen.findByText("Đã gửi, đang chờ quản trị viên nội dung duyệt.")).toBeTruthy();
    expect(api.submitSvgCatalogAsset).toHaveBeenCalledWith("org-1", "asset-1", {
      contract: "SvgSubmissionRequestV1",
      source_sha256: asset.source_sha256,
      guide_sha256: guideRevision.guide_sha256,
      audience,
    });
  });

  it("keeps a drawing created by another teacher read-only", async () => {
    const foreign = { ...asset, owned_by_viewer: false, review_state: "NOT_SUBMITTED" };
    api.listSvgCatalogAssets.mockResolvedValue({ items: [{ ...foreign, document: null }], total: 1 });
    api.getSvgCatalogAsset.mockResolvedValue(foreign);
    render(<TeacherSvgCatalogPage />);
    await openDetail();
    expect(await screen.findByRole("img", { name: "Bản xem trước: Con mèo" })).toBeTruthy();
    expect(screen.getByText("Hình do giáo viên khác tạo: bạn chỉ xem và trình chiếu.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Gửi duyệt" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Lưu phiên bản hướng dẫn" })).toBeNull();
  });

  it("shows a platform drawing as Sketch2Life, pages the list and returns from the detail", async () => {
    const shared = { ...asset, visibility_scope: "PLATFORM" as const, organization_id: null, owned_by_viewer: false, source_label: "Sketch2Life" };
    api.listSvgCatalogAssets.mockResolvedValue({ items: [{ ...shared, document: null }], total: 45 });
    api.getSvgCatalogAsset.mockResolvedValue(shared);
    render(<TeacherSvgCatalogPage />);
    expect(await screen.findByRole("cell", { name: "Sketch2Life" })).toBeTruthy();
    expect(screen.getByText("Trang 1/3 · 45 hình")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Trang sau" }));
    await waitFor(() => expect(api.listSvgCatalogAssets).toHaveBeenLastCalledWith("org-1", { limit: 20, offset: 20 }));
    await openDetail();
    expect(await screen.findByRole("img", { name: "Bản xem trước: Con mèo" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Gửi duyệt" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Lưu phiên bản hướng dẫn" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Quay lại danh sách" }));
    expect(await screen.findByRole("table")).toBeTruthy();
    expect(screen.getByText("Trang 2/3 · 45 hình")).toBeTruthy();
  });

  it("searches and filters on the server from the first page", async () => {
    render(<TeacherSvgCatalogPage />);
    await screen.findByRole("button", { name: "Con mèo" });
    fireEvent.change(screen.getByLabelText("Tìm theo tiêu đề hoặc mã chủ đề"), { target: { value: " mèo " } });
    fireEvent.click(screen.getByRole("button", { name: "Tìm kiếm" }));
    await waitFor(() => expect(api.listSvgCatalogAssets).toHaveBeenLastCalledWith("org-1", { limit: 20, offset: 0, query: "mèo" }));
    fireEvent.click(screen.getByRole("combobox", { name: "Lọc theo trạng thái duyệt" }));
    fireEvent.click(screen.getByRole("option", { name: "Đã duyệt" }));
    await waitFor(() => expect(api.listSvgCatalogAssets).toHaveBeenLastCalledWith("org-1", { limit: 20, offset: 0, query: "mèo", reviewState: "APPROVED" }));
    api.listSvgCatalogAssets.mockResolvedValue({ items: [], total: 0 });
    fireEvent.click(screen.getByRole("combobox", { name: "Lọc theo nguồn" }));
    fireEvent.click(screen.getByRole("option", { name: "Trường học" }));
    await waitFor(() => expect(api.listSvgCatalogAssets).toHaveBeenLastCalledWith("org-1", { limit: 20, offset: 0, query: "mèo", reviewState: "APPROVED", source: "ORGANIZATION" }));
    expect(await screen.findByText("Không có hình phù hợp")).toBeTruthy();
  });
});
