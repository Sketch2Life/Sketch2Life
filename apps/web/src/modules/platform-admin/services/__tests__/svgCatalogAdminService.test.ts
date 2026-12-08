import { beforeEach, describe, expect, it, vi } from "vitest";

const { backendRequestMock } = vi.hoisted(() => ({ backendRequestMock: vi.fn() }));
vi.mock("../../../../shared/api/backendApi", () => ({ backendRequest: backendRequestMock }));

import {
  bulkApproveSvgCatalogAssets,
  createSvgCatalogAsset,
  createSvgGuideRevision,
  decideSvgCatalogAsset,
  getSvgCatalogAsset,
  importSvgSampleAssets,
  listPendingSvgCatalogAssets,
  listSvgCatalogAssets,
  validateSvgAssetRequest,
  validateSvgGuideRequest,
  validateSvgReviewDecision,
  type CreateSvgGuideRevisionRequestV1,
  type SvgCatalogAssetCreateRequestV1,
  type SvgReviewDecisionRequestV1,
} from "../svgCatalogAdminService";

const digest = "a".repeat(64);
const assetBody: SvgCatalogAssetCreateRequestV1 = {
  contract: "SvgCatalogAssetCreateRequestV1",
  title_vi: "Hoa sen",
  topic_key: "hoa-sen",
  alt_text_vi: "Một bông hoa sen",
  source_uri: "https://example.test/hoa-sen.svg",
  license_id: "CC-BY-4.0",
  license_uri: "https://creativecommons.org/licenses/by/4.0/",
  source_svg: "<svg viewBox='0 0 10 10'><path d='M0 0'/></svg>",
};
const guideBody: CreateSvgGuideRevisionRequestV1 = {
  contract: "CreateSvgGuideRevisionRequestV1",
  guide: {
    schema_version: "SketchStrokeGuideV3",
    guide_id: "guide-1",
    title_vi: "Vẽ hoa sen",
    source_asset_ref: "asset-source-1",
    source_asset_version: 2,
    source_sha256: digest,
    parts: [{ part_id: "p1", label_vi: "Cánh hoa", path_ids: ["path-1"], depends_on: [] }],
    stages: [1, 2, 3, 4].map((step_index) => ({
      step_index,
      instruction_vi: `Vẽ bước ${step_index}`,
      part_ids: ["p1"],
      new_path_ids: ["path-1"],
      animation_order: ["path-1"],
    })),
  },
};

beforeEach(() => backendRequestMock.mockReset());

describe("svgCatalogAdminService", () => {
  it("uses the SVG catalog paths and request bodies without admin command headers", async () => {
    backendRequestMock.mockResolvedValue({ ok: true });
    await createSvgCatalogAsset(assetBody);
    await createSvgGuideRevision("svg entry/1", guideBody);
    const decisionBody: SvgReviewDecisionRequestV1 = {
      contract: "SvgReviewDecisionRequestV1",
      source_sha256: digest,
      guide_sha256: null,
      decision: "APPROVE",
    };
    await decideSvgCatalogAsset("svg entry/1", decisionBody);
    const item = { catalog_entry_id: "svg-1", source_sha256: digest, guide_sha256: null };
    await bulkApproveSvgCatalogAssets([item]);

    expect(backendRequestMock.mock.calls).toEqual([
      ["/api/svg-catalog/v1/platform/assets", { method: "POST", body: JSON.stringify(assetBody) }],
      ["/api/svg-catalog/v1/platform/assets/svg%20entry%2F1/guide-revisions", { method: "POST", body: JSON.stringify(guideBody) }],
      ["/api/svg-catalog/v1/platform/assets/svg%20entry%2F1/decision", { method: "POST", body: JSON.stringify(decisionBody) }],
      ["/api/svg-catalog/v1/platform/bulk-approvals", { method: "POST", body: JSON.stringify({ contract: "SvgBulkApprovalRequestV1", items: [item] }) }],
    ]);
  });

  it("refuses an empty or oversized bulk approval before sending", async () => {
    const item = { catalog_entry_id: "svg-1", source_sha256: digest, guide_sha256: null };
    await expect(bulkApproveSvgCatalogAssets([])).rejects.toThrow();
    await expect(bulkApproveSvgCatalogAssets(Array.from({ length: 26 }, () => item))).rejects.toThrow();
    expect(backendRequestMock).not.toHaveBeenCalled();
  });

  it("validates asset limits, HTTPS provenance, guide shape, and curation rules before sending", async () => {
    expect(() => validateSvgAssetRequest({ ...assetBody, topic_key: "Hoa Sen" })).toThrow();
    expect(() => validateSvgAssetRequest({ ...assetBody, source_uri: "http://example.test/source.svg" })).toThrow();
    expect(() => validateSvgAssetRequest({ ...assetBody, title_vi: "" })).toThrow();
    expect(() => validateSvgGuideRequest({ ...guideBody, guide: { ...guideBody.guide, stages: [] } })).toThrow();
    expect(() => validateSvgGuideRequest({ ...guideBody, guide: { ...guideBody.guide, source_sha256: "bad" } })).toThrow();
    expect(() => validateSvgReviewDecision({
      contract: "SvgReviewDecisionRequestV1",
      source_sha256: digest,
      guide_sha256: null,
      decision: "REJECT",
    })).toThrow("Cần nêu lý do khi từ chối.");
    expect(backendRequestMock).not.toHaveBeenCalled();
  });

  it("reads the catalog list and one item, and imports samples with a long timeout", async () => {
    backendRequestMock.mockResolvedValue({ ok: true });
    await listSvgCatalogAssets({ limit: 25, offset: 25, query: " hoa sen " });
    await listSvgCatalogAssets({ limit: 25, offset: 0, query: "" });
    await getSvgCatalogAsset("svg entry/1");
    await importSvgSampleAssets(10);
    await listSvgCatalogAssets({ limit: 25, offset: 0, reviewState: "PENDING_REVIEW", source: "ORGANIZATION" });
    expect(backendRequestMock.mock.calls).toEqual([
      ["/api/svg-catalog/v1/platform/assets?limit=25&offset=25&q=hoa+sen"],
      ["/api/svg-catalog/v1/platform/assets?limit=25&offset=0"],
      ["/api/svg-catalog/v1/platform/assets/svg%20entry%2F1"],
      [
        "/api/svg-catalog/v1/platform/sample-assets/import",
        { method: "POST", body: JSON.stringify({ contract: "SvgSampleImportRequestV1", limit: 10 }) },
        { timeoutMs: 600_000 },
      ],
      ["/api/svg-catalog/v1/platform/assets?limit=25&offset=0&review_state=PENDING_REVIEW&source=ORGANIZATION"],
    ]);
  });

  it("reads every pending item across list pages with the source filter", async () => {
    const pendingItem = (index: number) => ({ catalog_entry_id: `svg-${index}`, review_state: "PENDING_REVIEW" });
    backendRequestMock
      .mockResolvedValueOnce({ contract: "SvgPlatformCatalogPageV1", total: 150, items: Array.from({ length: 100 }, (_, index) => pendingItem(index)) })
      .mockResolvedValueOnce({ contract: "SvgPlatformCatalogPageV1", total: 150, items: [...Array.from({ length: 49 }, (_, index) => pendingItem(100 + index)), { catalog_entry_id: "svg-done", review_state: "APPROVED" }] });
    const items = await listPendingSvgCatalogAssets({ source: "PLATFORM" });
    expect(items).toHaveLength(149);
    expect(backendRequestMock.mock.calls).toEqual([
      ["/api/svg-catalog/v1/platform/assets?limit=100&offset=0&review_state=PENDING_REVIEW&source=PLATFORM"],
      ["/api/svg-catalog/v1/platform/assets?limit=100&offset=100&review_state=PENDING_REVIEW&source=PLATFORM"],
    ]);
  });

  it("stops reading pending pages when a page comes back empty", async () => {
    backendRequestMock.mockResolvedValue({ contract: "SvgPlatformCatalogPageV1", total: 500, items: [] });
    expect(await listPendingSvgCatalogAssets()).toEqual([]);
    expect(backendRequestMock).toHaveBeenCalledTimes(1);
    expect(backendRequestMock).toHaveBeenCalledWith("/api/svg-catalog/v1/platform/assets?limit=100&offset=0&review_state=PENDING_REVIEW");
  });

  it("maps both API error shapes to safe Vietnamese messages", async () => {
    backendRequestMock.mockRejectedValueOnce({ detail: { code: "SVG_GUIDE_SOURCE_MISMATCH", message: "private detail" } });
    await expect(createSvgGuideRevision("svg-1", guideBody)).rejects.toThrow("Hướng dẫn phải dùng đúng phiên bản và mã nguồn của SVG đã chọn.");
    backendRequestMock.mockRejectedValueOnce({ code: "INDEPENDENT_REVIEW_REQUIRED", message: "private detail" });
    await expect(decideSvgCatalogAsset("svg-1", {
      contract: "SvgReviewDecisionRequestV1",
      source_sha256: digest,
      guide_sha256: null,
      decision: "APPROVE",
    })).rejects.toThrow("Người tạo hoặc người gửi không thể tự duyệt mục của mình.");
  });

  it("explains the accepted SVG paint formats when the server returns SVG_COLOR_INVALID", async () => {
    backendRequestMock.mockRejectedValueOnce({ code: "SVG_COLOR_INVALID", status: 422 });
    await expect(createSvgCatalogAsset(assetBody)).rejects.toThrow(
      "Màu SVG không hợp lệ. Chỉ dùng none hoặc mã hex 6 chữ số dạng #RRGGBB, ví dụ #A1B2C3.",
    );
  });
});
