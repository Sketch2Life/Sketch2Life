import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { SvgCatalogAssetResponseV1 } from "../../../../shared/api/teacherSvgCatalogApi";
import { selectOf } from "../../../../shared/ui/selectTestHelpers";
import { ManagerSvgCatalogPage } from "../pages/ManagerSvgCatalogPage";

const api = vi.hoisted(() => ({
  listSvgCatalogAssets: vi.fn(), getSvgCatalogAsset: vi.fn(), createSvgCatalogAsset: vi.fn(),
  listSvgGuideRevisions: vi.fn(), createSvgGuideRevision: vi.fn(), submitSvgCatalogAsset: vi.fn(),
}));
vi.mock("../../../../shared/api/teacherSvgCatalogApi", () => api);

const asset: SvgCatalogAssetResponseV1 = {
  contract: "SvgCatalogAssetResponseV1", catalog_entry_id: "asset-1", source_asset_ref: "source/1",
  source_asset_version: 1, canonical_asset_ref: "canonical/1", canonical_asset_version: 1,
  source_sha256: "a".repeat(64), canonical_sha256: "b".repeat(64), topic_key: "animals",
  title_vi: "Con mèo", alt_text_vi: "Một con mèo", source_uri: "https://example.test/cat.svg",
  license_id: "CC0", license_uri: "https://example.test/license", visibility_scope: "ORGANIZATION",
  organization_id: "org-1", source_label: "Trường Mầm Non A", created_by: "teacher-author",
  owned_by_viewer: true, readiness: "STROKE_READY", readiness_reasons: [], structural_facts: {},
  review_state: "APPROVED", document: { schema_version: "SvgDocumentV1", view_box: "0 0 100 100",
    paths: [{ path_id: "p1", d: "M 0 0 L 10 10", fill: "none", stroke: "#333", stroke_width: 2 }] },
};

beforeEach(() => {
  Object.values(api).forEach((mock) => mock.mockReset());
  window.sessionStorage.removeItem("s2l-selected-organization-id");
  window.sketch2lifeConfig = { apiBaseUrl: "https://api.example.test", organizationId: "org-1" };
  vi.stubGlobal("IntersectionObserver", class { observe() {} disconnect() {} unobserve() {} });
  api.listSvgCatalogAssets.mockResolvedValue({ items: [{ ...asset, document: null }], total: 1 });
  api.getSvgCatalogAsset.mockResolvedValue(asset);
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); window.sketch2lifeConfig = undefined; });

async function openDetail() {
  fireEvent.click(await screen.findByRole("button", { name: "Con mèo" }));
}

describe("Manager SVG catalog", () => {
  it("requests approved rows and presents a read-only table", async () => {
    render(<ManagerSvgCatalogPage />);
    const table = await screen.findByRole("table", { name: "Danh sách hình vẽ SVG đã duyệt" });
    await screen.findByRole("button", { name: "Con mèo" });
    expect(api.listSvgCatalogAssets).toHaveBeenCalledWith("org-1", { limit: 20, offset: 0, reviewState: "APPROVED", signal: expect.any(AbortSignal) });
    for (const name of ["Hình", "Tiêu đề", "Chủ đề", "Đơn vị", "Hiển thị cho"]) expect(within(table).getByRole("columnheader", { name })).toBeTruthy();
    expect(screen.getByText("1 hình")).toBeTruthy();
    expect(screen.queryByRole("navigation", { name: "Phân trang SVG" })).toBeNull();
    expect(screen.getAllByRole("button").map((button) => button.textContent)).toEqual(["Tìm kiếm", "Con mèo"]);
    for (const fn of [api.createSvgCatalogAsset, api.createSvgGuideRevision, api.submitSvgCatalogAsset, api.listSvgGuideRevisions]) expect(fn).not.toHaveBeenCalled();
  });

  it("drops unapproved rows", async () => {
    api.listSvgCatalogAssets.mockResolvedValue({ items: [asset, { ...asset, catalog_entry_id: "draft", title_vi: "Bản nháp", review_state: "DRAFT" }], total: 2 });
    render(<ManagerSvgCatalogPage />);
    await screen.findByRole("button", { name: "Con mèo" });
    expect(screen.queryByText("Bản nháp")).toBeNull();
  });

  it("pages and resets the offset on trimmed search and source changes", async () => {
    api.listSvgCatalogAssets.mockResolvedValue({ items: [asset], total: 41 });
    render(<ManagerSvgCatalogPage />);
    const previous = await screen.findByRole("button", { name: "Trang trước" });
    const next = screen.getByRole("button", { name: "Trang sau" });
    await waitFor(() => expect((previous as HTMLButtonElement).disabled).toBe(true));
    fireEvent.click(next);
    await waitFor(() => expect(api.listSvgCatalogAssets).toHaveBeenLastCalledWith("org-1", expect.objectContaining({ offset: 20 })));
    await waitFor(() => expect((next as HTMLButtonElement).disabled).toBe(false));
    fireEvent.click(next);
    await waitFor(() => expect(api.listSvgCatalogAssets).toHaveBeenLastCalledWith("org-1", expect.objectContaining({ offset: 40 })));
    await waitFor(() => expect((next as HTMLButtonElement).disabled).toBe(true));
    fireEvent.change(screen.getByLabelText("Tìm theo tiêu đề hoặc mã chủ đề"), { target: { value: "  mèo  " } });
    fireEvent.click(screen.getByRole("button", { name: "Tìm kiếm" }));
    await waitFor(() => expect(api.listSvgCatalogAssets).toHaveBeenLastCalledWith("org-1", expect.objectContaining({ offset: 0, query: "mèo" })));
    await waitFor(() => expect((next as HTMLButtonElement).disabled).toBe(false));
    fireEvent.click(next);
    await waitFor(() => expect(api.listSvgCatalogAssets).toHaveBeenLastCalledWith("org-1", expect.objectContaining({ offset: 20 })));
    fireEvent.change(selectOf(screen.getByLabelText("Lọc theo nguồn")), { target: { value: "PLATFORM" } });
    await waitFor(() => expect(api.listSvgCatalogAssets).toHaveBeenLastCalledWith("org-1", expect.objectContaining({ offset: 0, source: "PLATFORM", query: "mèo" })));
  });

  it("distinguishes empty and filtered results", async () => {
    api.listSvgCatalogAssets.mockResolvedValue({ items: [], total: 0 });
    render(<ManagerSvgCatalogPage />);
    expect(await screen.findByText("Chưa có hình vẽ nào được duyệt")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Tìm theo tiêu đề hoặc mã chủ đề"), { target: { value: "missing" } });
    fireEvent.click(screen.getByRole("button", { name: "Tìm kiếm" }));
    expect(await screen.findByText("Không có hình phù hợp")).toBeTruthy();
  });

  it.each([
    [{ status: 401 }, "Phiên đăng nhập đã hết hạn. Hãy đăng nhập lại."],
    [{ status: 403 }, "Tài khoản này chưa được phân công quản lý trường nên không xem được danh mục SVG."],
    [{ status: 503 }, "Dịch vụ tạm thời chưa sẵn sàng. Hãy thử lại sau."],
    [{ message: "Lỗi riêng" }, "Lỗi riêng"],
    [{}, "Không thể tải danh mục SVG lúc này. Hãy thử lại."],
  ])("shows list errors and retries: %s", async (error, message) => {
    api.listSvgCatalogAssets.mockRejectedValueOnce(error);
    render(<ManagerSvgCatalogPage />);
    expect(await screen.findByText(message)).toBeTruthy();
    expect(screen.queryByRole("table")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Thử lại" }));
    expect(await screen.findByRole("button", { name: "Con mèo" })).toBeTruthy();
    expect(api.listSvgCatalogAssets).toHaveBeenCalledTimes(2);
  });

  it("shows pending row metadata, approved detail, preview, links, and focus on return", async () => {
    let resolve!: (value: SvgCatalogAssetResponseV1) => void;
    api.getSvgCatalogAsset.mockReturnValue(new Promise((done) => { resolve = done; }));
    render(<ManagerSvgCatalogPage />);
    await openDetail();
    const region = screen.getByRole("region", { name: "Chi tiết hình vẽ SVG" });
    const back = within(region).getByRole("button", { name: "Quay lại danh sách" });
    expect(document.activeElement).toBe(back);
    expect(within(region).getByText("Đang tải hình vẽ…")).toBeTruthy();
    expect(within(region).getByText("Một con mèo")).toBeTruthy();
    resolve(asset);
    expect(await within(region).findByRole("img", { name: "Bản xem trước: Con mèo" })).toBeTruthy();
    expect(within(region).getByRole("heading", { name: "Con mèo" })).toBeTruthy();
    for (const text of ["Đã duyệt", "Chủ đề", "animals", "Đơn vị", "Trường Mầm Non A", "Hiển thị cho", "Chỉ trường mình", "Nguồn", "Giấy phép"]) expect(within(region).getByText(text)).toBeTruthy();
    expect(within(region).getByRole("link", { name: "Mở nguồn SVG" }).getAttribute("href")).toBe(asset.source_uri);
    expect(within(region).getByRole("link", { name: "CC0" }).getAttribute("href")).toBe(asset.license_uri);
    expect(within(region).getAllByRole("button").map((button) => button.textContent)).toEqual(["Quay lại danh sách"]);
    fireEvent.click(back);
    expect(document.activeElement).toBe(screen.getByRole("heading", { name: "Hình đã duyệt" }));
  });

  it("shows a missing drawing", async () => {
    api.getSvgCatalogAsset.mockResolvedValue({ ...asset, document: null });
    render(<ManagerSvgCatalogPage />); await openDetail();
    expect(await screen.findByText("Không có hình")).toBeTruthy();
  });

  it("refuses an unapproved single read", async () => {
    api.getSvgCatalogAsset.mockResolvedValue({ ...asset, review_state: "DRAFT" });
    render(<ManagerSvgCatalogPage />); await openDetail();
    expect(await screen.findByText("Hình này hiện chưa được duyệt nên không hiển thị ở đây.")).toBeTruthy();
    expect(screen.queryByRole("img", { name: "Bản xem trước: Con mèo" })).toBeNull();
  });

  it("retries a failed detail read", async () => {
    api.getSvgCatalogAsset.mockRejectedValueOnce({ message: "Không đọc được" }).mockResolvedValueOnce(asset);
    render(<ManagerSvgCatalogPage />); await openDetail();
    expect(await screen.findByText("Không đọc được")).toBeTruthy();
    expect(screen.getAllByRole("button").map((button) => button.textContent)).toEqual(["Quay lại danh sách", "Thử lại"]);
    fireEvent.click(screen.getByRole("button", { name: "Thử lại" }));
    expect(await screen.findByRole("img", { name: "Bản xem trước: Con mèo" })).toBeTruthy();
    expect(api.getSvgCatalogAsset).toHaveBeenCalledTimes(2);
  });

  it("does not link non-HTTPS source and licence addresses", async () => {
    api.getSvgCatalogAsset.mockResolvedValue({ ...asset, source_uri: "http://example.test/source", license_uri: "javascript:alert(1)" });
    render(<ManagerSvgCatalogPage />); await openDetail();
    expect(await screen.findByText("Chưa có liên kết hợp lệ")).toBeTruthy();
    expect(screen.getByText("CC0").closest("a")).toBeNull();
    expect(screen.queryByRole("link")).toBeNull();
  });

  it.each([
    [{ visibility_scope: "PLATFORM", audience: "PUBLIC" }, "Mọi trường"],
    [{ visibility_scope: "ORGANIZATION", audience: "PUBLIC" }, "Công khai cho mọi trường"],
    [{ visibility_scope: "ORGANIZATION", audience: "ORGANIZATION" }, "Chỉ trường mình"],
  ])("labels audience %s", async (fields, label) => {
    api.listSvgCatalogAssets.mockResolvedValue({ items: [{ ...asset, ...fields }], total: 1 });
    render(<ManagerSvgCatalogPage />);
    expect(await screen.findByText(label)).toBeTruthy();
  });
});
