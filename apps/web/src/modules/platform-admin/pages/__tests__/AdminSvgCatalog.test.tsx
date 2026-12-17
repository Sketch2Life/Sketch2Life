import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import pageSource from "../AdminSvgCatalogPage.tsx?raw";
import panelSource from "../../components/AdminSvgPanels.tsx?raw";
import { MemoryRouter } from "react-router-dom";

const { createAssetMock, createGuideMock, decideMock, bulkMock, listMock, pendingMock, getMock, importMock, readMock } = vi.hoisted(() => ({
  listMock: vi.fn(),
  pendingMock: vi.fn(),
  getMock: vi.fn(),
  importMock: vi.fn(),
  createAssetMock: vi.fn(),
  createGuideMock: vi.fn(),
  decideMock: vi.fn(),
  bulkMock: vi.fn(),
  readMock: vi.fn(),
}));
vi.mock("../../services/adminService", async (original) => ({ ...(await original<Record<string, unknown>>()), read: readMock }));
vi.mock("../../services/svgCatalogAdminService", () => ({
  createSvgCatalogAsset: createAssetMock,
  createSvgGuideRevision: createGuideMock,
  decideSvgCatalogAsset: decideMock,
  bulkApproveSvgCatalogAssets: bulkMock,
  SVG_BULK_APPROVAL_LIMIT: 25,
  listSvgCatalogAssets: listMock,
  listPendingSvgCatalogAssets: pendingMock,
  getSvgCatalogAsset: getMock,
  importSvgSampleAssets: importMock,
  svgCatalogAdminErrorMessage: (error: { code?: string }) => error.code === "SVG_GUIDE_SOURCE_MISMATCH" ? "Hướng dẫn phải dùng đúng phiên bản và mã nguồn của SVG đã chọn." : "Thao tác chưa hoàn tất.",
  validateSvgGuideRequest: vi.fn(),
}));

import { A02PlatformOperationsPage } from "../AdminScreens";

const asset = {
  catalog_entry_id: "svg-entry-1",
  source_asset_ref: "svg-source-1",
  source_asset_version: 2,
  canonical_asset_ref: "svg-canonical-1",
  canonical_asset_version: 1,
  source_sha256: "a".repeat(64),
  canonical_sha256: "b".repeat(64),
  topic_key: "hoa-sen",
  title_vi: "Hoa sen",
  alt_text_vi: "Một bông hoa sen",
  source_uri: "https://example.test/hoa-sen.svg",
  license_id: "CC-BY-4.0",
  license_uri: "https://creativecommons.org/licenses/by/4.0/",
  visibility_scope: "PLATFORM",
  organization_id: null,
  created_by: "admin-1",
  readiness: "STROKE_READY",
  readiness_reasons: [],
  structural_facts: {},
  review_state: "PENDING_REVIEW",
  source_label: "Sketch2Life",
  latest_guide_sha256: null,
  document: {
    schema_version: "SvgDocumentV1",
    view_box: "0 0 10 10",
    paths: [{ path_id: "path-1", d: "M0 0 L10 10", fill: null, stroke: "#222222", stroke_width: 2 }],
  },
};

function session(effective: boolean) {
  return { account_id: "admin-2", items: [{ permission: "content_admin", effective }] };
}

const unfiltered = { limit: 25, offset: 0, query: "", reviewState: "", source: "" };

beforeEach(() => {
  window.history.replaceState(null, "", "/?tab=shapes"); // the old list is reached only through this link now
  readMock.mockReset().mockResolvedValue(session(true));
  listMock.mockReset().mockResolvedValue({ contract: "SvgPlatformCatalogPageV1", items: [{ ...asset, document: null }], total: 1 });
  getMock.mockReset().mockResolvedValue(asset);
  pendingMock.mockReset().mockResolvedValue([]);
  importMock.mockReset();
  createAssetMock.mockReset().mockResolvedValue(asset);
  createGuideMock.mockReset().mockResolvedValue({ guide_revision_id: "guide-revision-1", guide_revision: 1, review_state: "PENDING", guide_sha256: "c".repeat(64) });
  decideMock.mockReset().mockResolvedValue({ ...asset, review_state: "APPROVED" });
  bulkMock.mockReset().mockResolvedValue({ contract: "SvgBulkApprovalReceiptV1", approved: 1, failed: 0, results: [{ catalog_entry_id: "svg-entry-1", outcome: "APPROVED", code: null }] });
});

afterEach(() => cleanup());

function mount() {
  return render(<MemoryRouter initialEntries={["/platform/a02-platform-operations?panel=svgcatalog"]}><A02PlatformOperationsPage /></MemoryRouter>);
}

function openCreate() {
  fireEvent.click(screen.getByRole("button", { name: "Tạo hình mới" }));
}

async function openDetail() {
  fireEvent.click(await screen.findByRole("button", { name: "Hoa sen" }));
  await screen.findByRole("tablist", { name: "SVG" });
}

function startImport() {
  fireEvent.click(screen.getByRole("button", { name: "Nạp hình mẫu" }));
  fireEvent.click(screen.getByRole("button", { name: "Bắt đầu nạp" }));
}

function batch(imported: number, alreadyPresent: number, remaining: number, failures: { file_name: string; code: string }[] = []) {
  return { contract: "SvgSampleImportReceiptV1", total_recipes: 4, imported, already_present: alreadyPresent, remaining, failures };
}

describe("AdminSvgCatalogPage", () => {
  it("registers the panel with the drawing and guide tabs", () => {
    mount();
    expect(screen.getByRole("heading", { name: "Danh mục hình vẽ" })).toBeTruthy();
    expect(screen.queryByRole("tab")).toBeNull(); // the drawing guides replace the old drawing list
    expect(screen.queryByRole("heading", { name: "Tạo mục SVG" })).toBeNull();
  });

  it("shows the catalog by default and searches it", async () => {
    mount();
    expect(await screen.findByRole("button", { name: "Hoa sen" })).toBeTruthy();
    expect(screen.getByText("Tổng số: 1 mục")).toBeTruthy();
    expect(listMock).toHaveBeenCalledWith(unfiltered);
    fireEvent.change(screen.getByLabelText("Tìm theo tiêu đề hoặc mã chủ đề"), { target: { value: "sen" } });
    fireEvent.click(screen.getByRole("button", { name: "Tìm kiếm" }));
    await waitFor(() => expect(listMock).toHaveBeenLastCalledWith({ ...unfiltered, query: "sen" }));
  });

  it("shows the source label and a thumbnail read from the visible item", async () => {
    const { container } = mount();
    expect(await screen.findByRole("img", { name: "Hình thu nhỏ: Hoa sen" })).toBeTruthy();
    expect(screen.getByText("Sketch2Life", { selector: "td, td *" })).toBeTruthy();
    expect(getMock).toHaveBeenCalledTimes(1);
    expect(container.querySelector(".s2l-svg-thumb path")?.getAttribute("d")).toBe("M0 0 L10 10");
  });

  it("filters by review state and source", async () => {
    mount();
    await screen.findByRole("button", { name: "Hoa sen" });
    fireEvent.click(screen.getByRole("combobox", { name: "Lọc theo trạng thái duyệt" }));
    fireEvent.click(screen.getByRole("option", { name: "Đã từ chối" }));
    await waitFor(() => expect(listMock).toHaveBeenLastCalledWith({ ...unfiltered, reviewState: "REJECTED" }));
    fireEvent.click(await screen.findByRole("combobox", { name: "Lọc theo nguồn" }));
    fireEvent.click(screen.getByRole("option", { name: "Trường học" }));
    await waitFor(() => expect(listMock).toHaveBeenLastCalledWith({ ...unfiltered, reviewState: "REJECTED", source: "ORGANIZATION" }));
  });

  it("approves the selected items in bulk and reports every failure", async () => {
    listMock.mockResolvedValue({ contract: "SvgPlatformCatalogPageV1", total: 2, items: [{ ...asset, document: null }, { ...asset, catalog_entry_id: "svg-entry-2", title_vi: "Con mèo", document: null }] });
    bulkMock.mockResolvedValue({ contract: "SvgBulkApprovalReceiptV1", approved: 1, failed: 1, results: [{ catalog_entry_id: "svg-entry-1", outcome: "APPROVED", code: null }, { catalog_entry_id: "svg-entry-2", outcome: "FAILED", code: "INDEPENDENT_REVIEW_REQUIRED" }] });
    mount();
    fireEvent.click(await screen.findByRole("button", { name: "Chọn mục chờ duyệt trên trang" }));
    fireEvent.click(screen.getByRole("button", { name: "Duyệt 2 mục đã chọn" }));
    fireEvent.click(screen.getByRole("button", { name: "Duyệt các mục này" }));
    expect(await screen.findByText("Đã duyệt 1 mục, 1 mục chưa duyệt được.")).toBeTruthy();
    expect(screen.getByText(/Con mèo: Thao tác chưa hoàn tất/)).toBeTruthy();
    expect(bulkMock).toHaveBeenCalledTimes(1);
    expect(bulkMock.mock.calls[0][0]).toEqual([
      { catalog_entry_id: "svg-entry-1", source_sha256: asset.source_sha256, guide_sha256: null },
      { catalog_entry_id: "svg-entry-2", source_sha256: asset.source_sha256, guide_sha256: null },
    ]);
  });

  describe("approve all pending items", () => {
    const sixty = Array.from({ length: 60 }, (_, index) => ({ ...asset, catalog_entry_id: `svg-${index}`, title_vi: `Hình ${index}`, document: null }));
    const approvedReceipt = (ids: string[], failedIds: string[] = []) => ({
      contract: "SvgBulkApprovalReceiptV1",
      approved: ids.length - failedIds.length,
      failed: failedIds.length,
      results: ids.map((id) => failedIds.includes(id)
        ? { catalog_entry_id: id, outcome: "FAILED", code: "INDEPENDENT_REVIEW_REQUIRED" }
        : { catalog_entry_id: id, outcome: "APPROVED", code: null }),
    });
    const requestIds = (call: number) => (bulkMock.mock.calls[call][0] as { catalog_entry_id: string }[]).map((item) => item.catalog_entry_id);

    async function askAll() {
      fireEvent.click(await screen.findByRole("button", { name: "Duyệt tất cả mục chờ duyệt" }));
      return screen.findByRole("button", { name: "Duyệt tất cả" });
    }

    it("sends 60 pending items as 25, 25 and 10 in order and sums the receipts", async () => {
      pendingMock.mockResolvedValue(sixty);
      bulkMock.mockImplementation(async (items: { catalog_entry_id: string }[]) => {
        const ids = items.map((item) => item.catalog_entry_id);
        return approvedReceipt(ids, ids.filter((id) => id === "svg-3" || id === "svg-55"));
      });
      mount();
      const confirmButton = await askAll();
      expect(screen.getByText("Duyệt tất cả 60 mục chờ duyệt?")).toBeTruthy();
      const listCalls = listMock.mock.calls.length;
      fireEvent.click(confirmButton);
      expect(await screen.findByText("Đã duyệt 58 mục, 2 mục chưa duyệt được.")).toBeTruthy();
      expect(bulkMock).toHaveBeenCalledTimes(3);
      expect(bulkMock.mock.calls.map((call) => (call[0] as unknown[]).length)).toEqual([25, 25, 10]);
      expect(requestIds(0)[0]).toBe("svg-0");
      expect(requestIds(1)[0]).toBe("svg-25");
      expect(requestIds(2)).toEqual(sixty.slice(50).map((item) => item.catalog_entry_id));
      expect(screen.getByText(/Hình 3: Thao tác chưa hoàn tất/)).toBeTruthy();
      expect(screen.getByText(/Hình 55: Thao tác chưa hoàn tất/)).toBeTruthy();
      await waitFor(() => expect(listMock.mock.calls.length).toBeGreaterThan(listCalls));
    });

    it("stops on a request error and says how many were done", async () => {
      pendingMock.mockResolvedValue(sixty);
      bulkMock
        .mockImplementationOnce(async (items: { catalog_entry_id: string }[]) => approvedReceipt(items.map((item) => item.catalog_entry_id)))
        .mockRejectedValueOnce(new Error("Dịch vụ lưu trữ chưa sẵn sàng."));
      mount();
      fireEvent.click(await askAll());
      expect(await screen.findByText("Đã dừng sau 25/60 mục vì yêu cầu duyệt bị lỗi: Dịch vụ lưu trữ chưa sẵn sàng.")).toBeTruthy();
      expect(bulkMock).toHaveBeenCalledTimes(2);
      expect(screen.getByText("Đã duyệt 25 mục, 0 mục chưa duyệt được.")).toBeTruthy();
    });

    it("keeps the buttons disabled and shows progress while a batch is running", async () => {
      pendingMock.mockResolvedValue(sixty);
      bulkMock.mockReturnValue(new Promise(() => undefined));
      mount();
      fireEvent.click(await askAll());
      expect(await screen.findByText("Đang duyệt 0/60")).toBeTruthy();
      expect((screen.getByRole("button", { name: "Duyệt tất cả mục chờ duyệt" }) as HTMLButtonElement).disabled).toBe(true);
      expect((screen.getByRole("button", { name: "Chọn mục chờ duyệt trên trang" }) as HTMLButtonElement).disabled).toBe(true);
      fireEvent.click(screen.getByRole("button", { name: "Duyệt tất cả mục chờ duyệt" }));
      expect(pendingMock).toHaveBeenCalledTimes(1);
      expect(bulkMock).toHaveBeenCalledTimes(1);
    });

    it("keeps the source filter and reports when nothing waits for review", async () => {
      mount();
      await screen.findByRole("button", { name: "Hoa sen" });
      fireEvent.click(screen.getByRole("combobox", { name: "Lọc theo nguồn" }));
      fireEvent.click(screen.getByRole("option", { name: "Trường học" }));
      await waitFor(() => expect(listMock).toHaveBeenLastCalledWith({ ...unfiltered, source: "ORGANIZATION" }));
      fireEvent.click(await screen.findByRole("button", { name: "Duyệt tất cả mục chờ duyệt" }));
      expect(await screen.findByText("Không có mục nào chờ duyệt.")).toBeTruthy();
      expect(pendingMock).toHaveBeenCalledWith({ source: "ORGANIZATION" });
      expect(bulkMock).not.toHaveBeenCalled();
    });
  });

  it("shows the requested audience and counts public drawings before bulk approval", async () => {
    const school = { ...asset, visibility_scope: "ORGANIZATION", organization_id: "org-1", source_label: "Trường Mầm Non A", document: null };
    const items = [
      { ...school, audience: "PUBLIC" },
      { ...school, catalog_entry_id: "svg-entry-2", title_vi: "Con mèo", audience: "ORGANIZATION" },
      { ...asset, catalog_entry_id: "svg-entry-3", title_vi: "Con cá", audience: null, document: null },
    ];
    listMock.mockResolvedValue({ contract: "SvgPlatformCatalogPageV1", total: 3, items });
    mount();
    await screen.findByRole("button", { name: "Hoa sen" });
    expect(screen.getByRole("cell", { name: "Xin công khai cho mọi trường" })).toBeTruthy();
    expect(screen.getByRole("cell", { name: "Chỉ trong trường" })).toBeTruthy();
    expect(screen.getByRole("cell", { name: "Toàn nền tảng" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Chọn mục chờ duyệt trên trang" }));
    fireEvent.click(screen.getByRole("button", { name: "Duyệt 3 mục đã chọn" }));
    expect(screen.getByText(/Số hình của trường sẽ công khai cho mọi trường: 1\./)).toBeTruthy();
  });

  it("warns the admin that approving a public request shows the drawing to every school", async () => {
    getMock.mockResolvedValue({ ...asset, visibility_scope: "ORGANIZATION", organization_id: "org-1", source_label: "Trường Mầm Non A", audience: "PUBLIC" });
    mount();
    await openDetail();
    expect(screen.getByText("Xin công khai cho mọi trường")).toBeTruthy();
    expect(screen.getByText("Trường xin công khai: nếu duyệt, mọi trường sẽ nhìn thấy hình này.")).toBeTruthy();
  });

  it("lets an admin without content permission browse but not approve", async () => {
    readMock.mockResolvedValue(session(false));
    mount();
    await openDetail();
    expect(screen.getByText(/chưa có quyền duyệt nội dung/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Duyệt" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Từ chối" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Quay lại danh sách" }));
    await screen.findByRole("button", { name: "Hoa sen" });
    expect(screen.queryByRole("checkbox")).toBeNull();
    expect(screen.queryByRole("button", { name: /mục đã chọn/ })).toBeNull();
  });

  it("approves one item with the exact hashes and requires a reason to reject", async () => {
    getMock.mockResolvedValue({ ...asset, latest_guide_sha256: "c".repeat(64) });
    const { container } = mount();
    await openDetail();
    expect(getMock).toHaveBeenCalledWith("svg-entry-1");
    expect(container.querySelector(".pa-svg-preview path")?.getAttribute("d")).toBe("M0 0 L10 10");
    fireEvent.click(await screen.findByRole("button", { name: "Từ chối" }));
    expect(await screen.findByText("Cần nêu lý do khi từ chối.")).toBeTruthy();
    expect(decideMock).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Duyệt" }));
    expect(await screen.findByText("Đã duyệt mục SVG.")).toBeTruthy();
    expect(decideMock).toHaveBeenCalledWith("svg-entry-1", { contract: "SvgReviewDecisionRequestV1", source_sha256: asset.source_sha256, guide_sha256: "c".repeat(64), decision: "APPROVE" });
    fireEvent.change(screen.getByLabelText("Lý do từ chối"), { target: { value: "Hình khó nhìn" } });
    fireEvent.click(screen.getByRole("button", { name: "Từ chối" }));
    await waitFor(() => expect(decideMock).toHaveBeenLastCalledWith("svg-entry-1", expect.objectContaining({ decision: "REJECT", reason: "Hình khó nhìn" })));
  });

  it("offers no guide authoring on a school drawing", async () => {
    getMock.mockResolvedValue({ ...asset, visibility_scope: "ORGANIZATION", organization_id: "org-1", source_label: "Trường Mầm Non A" });
    mount();
    await openDetail();
    expect(screen.getAllByRole("tab")).toHaveLength(1);
    expect(screen.queryByLabelText("Nội dung hướng dẫn JSON")).toBeNull();
    expect(screen.getByText("Trường Mầm Non A")).toBeTruthy();
  });

  it("imports samples batch by batch until none remain", async () => {
    importMock.mockResolvedValueOnce(batch(2, 0, 2)).mockResolvedValueOnce(batch(2, 2, 0));
    mount();
    startImport();
    expect(await screen.findByText("Đã nạp 4/4")).toBeTruthy();
    expect(importMock).toHaveBeenCalledTimes(2);
    expect(importMock).toHaveBeenCalledWith(10);
    expect(screen.getByText(/Đã nạp đủ SVG mẫu/)).toBeTruthy();
    await waitFor(() => expect(listMock.mock.calls.length).toBeGreaterThan(1));
  });

  it("stops the sample import when a batch adds nothing and lists failures", async () => {
    importMock.mockResolvedValue(batch(0, 3, 1, [{ file_name: "cat.json", code: "SVG_SOURCE_INVALID" }]));
    mount();
    startImport();
    expect(await screen.findByText("cat.json")).toBeTruthy();
    expect(screen.getByText(/còn 1 bản vẽ mẫu chưa nạp được/)).toBeTruthy();
    expect(importMock).toHaveBeenCalledTimes(1);
  });

  it("keeps the sample import button disabled while a batch is running", () => {
    importMock.mockReturnValue(new Promise(() => undefined));
    mount();
    startImport();
    expect((screen.getByRole("button", { name: "Đang nạp…" }) as HTMLButtonElement).disabled).toBe(true);
    expect(importMock).toHaveBeenCalledTimes(1);
  });

  it("shows the error when the sample import fails", async () => {
    importMock.mockRejectedValue(new Error("Kho lưu trữ tệp chưa được cấu hình."));
    mount();
    startImport();
    expect(await screen.findByText("Kho lưu trữ tệp chưa được cấu hình.")).toBeTruthy();
  });

  it("rejects a guide bound to another source before calling the backend", async () => {
    mount();
    await openDetail();
    fireEvent.click(screen.getAllByRole("tab")[1]);
    fireEvent.change(screen.getByLabelText("Nội dung hướng dẫn JSON"), { target: { value: JSON.stringify({ source_asset_ref: "other", source_asset_version: 1, source_sha256: "d".repeat(64) }) } });
    fireEvent.click(screen.getByRole("button", { name: "Tạo phiên bản hướng dẫn" }));
    expect(await screen.findByText("Hướng dẫn phải dùng đúng phiên bản và mã nguồn của SVG đã chọn.")).toBeTruthy();
    expect(createGuideMock).not.toHaveBeenCalled();
  });

  it("sets a browser-valid topic key pattern", () => {
    mount();
    openCreate();
    expect(screen.getByLabelText("Mã chủ đề").getAttribute("pattern")).toBe("[a-z0-9\\-]+");
  });

  it("creates an asset and renders the returned document as safe SVG paths", async () => {
    const { container } = mount();
    openCreate();
    fireEvent.change(screen.getByLabelText("Tiêu đề tiếng Việt"), { target: { value: "Hoa sen" } });
    fireEvent.change(screen.getByLabelText("Mã chủ đề"), { target: { value: "hoa-sen" } });
    fireEvent.change(screen.getByLabelText("Văn bản thay thế"), { target: { value: "Một bông hoa sen" } });
    fireEvent.change(screen.getByLabelText("Mã giấy phép"), { target: { value: "CC-BY-4.0" } });
    fireEvent.change(screen.getByLabelText("Đường dẫn nguồn HTTPS"), { target: { value: asset.source_uri } });
    fireEvent.change(screen.getByLabelText("Đường dẫn giấy phép HTTPS"), { target: { value: asset.license_uri } });
    fireEvent.change(screen.getByLabelText("Mã SVG nguồn"), { target: { value: "<svg/>" } });
    fireEvent.click(screen.getByRole("button", { name: "Tạo mục SVG" }));

    await waitFor(() => expect(createAssetMock).toHaveBeenCalledWith(expect.objectContaining({ contract: "SvgCatalogAssetCreateRequestV1", source_svg: "<svg/>" })));
    expect(await screen.findByText("svg-entry-1")).toBeTruthy();
    expect(container.querySelector("svg path")?.getAttribute("d")).toBe("M0 0 L10 10");
    expect(container.querySelector("img, iframe, script")).toBeNull();
    const listCalls = listMock.mock.calls.length;
    fireEvent.click(screen.getByRole("button", { name: "Quay lại danh sách" }));
    await waitFor(() => expect(listMock.mock.calls.length).toBeGreaterThan(listCalls));
  });

  it("submits a source-bound guide", async () => {
    mount();
    await openDetail();
    fireEvent.click(screen.getAllByRole("tab")[1]);
    const guide = {
      schema_version: "SketchStrokeGuideV3",
      guide_id: "guide-1",
      title_vi: "Vẽ hoa sen",
      source_asset_ref: asset.source_asset_ref,
      source_asset_version: asset.source_asset_version,
      source_sha256: asset.source_sha256,
      parts: [{ part_id: "p1", label_vi: "Cánh hoa", path_ids: ["path-1"], depends_on: [] }],
      stages: [1, 2, 3, 4].map((step_index) => ({ step_index, instruction_vi: "Vẽ cánh hoa", part_ids: ["p1"], new_path_ids: ["path-1"], animation_order: ["path-1"] })),
    };
    fireEvent.change(screen.getByLabelText("Nội dung hướng dẫn JSON"), { target: { value: JSON.stringify(guide) } });
    fireEvent.click(screen.getByRole("button", { name: "Tạo phiên bản hướng dẫn" }));
    await waitFor(() => expect(createGuideMock).toHaveBeenCalledWith("svg-entry-1", { contract: "CreateSvgGuideRevisionRequestV1", guide }));
  });

  it("locks asset, guide, and decision submissions synchronously", async () => {
    createAssetMock.mockReturnValueOnce(new Promise(() => undefined));
    createGuideMock.mockReturnValueOnce(new Promise(() => undefined));
    decideMock.mockReturnValueOnce(new Promise(() => undefined));
    mount();

    const formFor = (heading: string) => screen.getByRole("heading", { name: heading, hidden: true }).closest("section")!.querySelector("form")!;
    openCreate();
    fireEvent.submit(formFor("Tạo mục SVG"));
    fireEvent.submit(formFor("Tạo mục SVG"));
    expect(createAssetMock).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole("button", { name: "Quay lại danh sách" }));
    await openDetail();
    const approve = await screen.findByRole("button", { name: "Duyệt" });
    fireEvent.click(approve);
    fireEvent.click(approve);
    expect(decideMock).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getAllByRole("tab")[1]);

    fireEvent.change(screen.getByLabelText("Nội dung hướng dẫn JSON"), { target: { value: JSON.stringify({ source_asset_ref: asset.source_asset_ref, source_asset_version: asset.source_asset_version, source_sha256: asset.source_sha256 }) } });
    fireEvent.submit(formFor("Tạo phiên bản hướng dẫn"));
    fireEvent.submit(formFor("Tạo phiên bản hướng dẫn"));
    expect(createGuideMock).toHaveBeenCalledTimes(1);
  });

  it("uses inline paths and does not contain HTML injection or educator review routes", () => {
    for (const source of [pageSource, panelSource]) {
      expect(source).not.toContain("dangerouslySetInnerHTML");
      expect(source).not.toMatch(/source-reviews|educator-reviews|curation|nhà giáo dục/);
    }
  });
});
