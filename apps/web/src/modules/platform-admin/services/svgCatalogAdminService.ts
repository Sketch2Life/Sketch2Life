import { backendRequest } from "../../../shared/api/backendApi";

const ASSETS_PATH = "/api/svg-catalog/v1/platform/assets";
const SAMPLE_IMPORT_PATH = "/api/svg-catalog/v1/platform/sample-assets/import";
const BULK_APPROVALS_PATH = "/api/svg-catalog/v1/platform/bulk-approvals";
const SAMPLE_IMPORT_TIMEOUT_MS = 600_000;
const HASH_PATTERN = /^[a-fA-F0-9]{64}$/;

export type SvgReadiness = "STROKE_READY" | "REQUIRES_MANUAL_AUTHORING" | "STATIC_ONLY";
export type SvgAssetReviewState =
  | "NOT_SUBMITTED"
  | "PENDING_REVIEW"
  | "APPROVED"
  | "REJECTED"
  | "ARCHIVED";
export type SvgReviewStateFilter = "PENDING_REVIEW" | "APPROVED" | "REJECTED";
export type SvgGuideReviewState = "PENDING" | "APPROVED" | "REJECTED";
export type SvgVisibilityScope = "PLATFORM" | "ORGANIZATION";

export interface SvgPathV1 {
  path_id: string;
  d: string;
  fill: string | null;
  stroke: string | null;
  stroke_width: number | null;
}

export interface SvgDocumentV1 {
  schema_version: string;
  view_box: string;
  paths: SvgPathV1[];
}

export interface SvgCatalogAssetCreateRequestV1 {
  contract: "SvgCatalogAssetCreateRequestV1";
  title_vi: string;
  topic_key: string;
  alt_text_vi: string;
  source_uri: string;
  license_id: string;
  license_uri: string;
  source_svg: string;
}

export interface SvgCatalogAssetResponseV1 {
  contract?: string;
  catalog_entry_id: string;
  source_asset_ref: string;
  source_asset_version: number;
  canonical_asset_ref: string;
  canonical_asset_version: number;
  source_sha256: string;
  canonical_sha256: string;
  topic_key: string;
  title_vi: string;
  alt_text_vi: string;
  source_uri: string;
  license_id: string;
  license_uri: string;
  visibility_scope: SvgVisibilityScope;
  organization_id: string | null;
  source_label: string;
  created_by: string;
  readiness: SvgReadiness;
  readiness_reasons: string[];
  structural_facts: Record<string, unknown>;
  review_state: SvgAssetReviewState;
  review_reason?: string | null;
  /** Requested by the school's submission; approval grants it. Null for platform drawings. */
  audience?: "ORGANIZATION" | "PUBLIC" | null;
  latest_guide_revision_id?: string | null;
  latest_guide_sha256?: string | null;
  latest_guide?: SvgGuideRevisionReceiptV1 | null;
  document: SvgDocumentV1 | null;
}

export interface SketchStrokeGuidePartV3 {
  part_id: string;
  label_vi: string;
  path_ids: string[];
  depends_on: string[];
}

export interface SketchStrokeGuideStageV3 {
  step_index: number;
  instruction_vi: string;
  part_ids: string[];
  new_path_ids: string[];
  animation_order: string[];
}

export interface SketchStrokeGuideV3 {
  schema_version: "SketchStrokeGuideV3";
  guide_id: string;
  title_vi: string;
  source_asset_ref: string;
  source_asset_version: number;
  source_sha256: string;
  parts: SketchStrokeGuidePartV3[];
  stages: SketchStrokeGuideStageV3[];
}

export interface CreateSvgGuideRevisionRequestV1 {
  contract: "CreateSvgGuideRevisionRequestV1";
  guide: SketchStrokeGuideV3;
}

export interface SvgGuideRevisionReceiptV1 {
  contract?: string;
  guide_revision_id: string;
  guide_ref: string;
  guide_revision: number;
  source_sha256: string;
  guide_sha256: string;
  guide: SketchStrokeGuideV3;
  authored_by: string;
  visibility_scope: SvgVisibilityScope;
  organization_id: string | null;
  review_state: SvgGuideReviewState;
}

export type SvgReviewDecision = "APPROVE" | "REJECT";
export interface SvgReviewDecisionRequestV1 {
  contract: "SvgReviewDecisionRequestV1";
  source_sha256: string;
  guide_sha256: string | null;
  decision: SvgReviewDecision;
  reason?: string;
}

export const SVG_BULK_APPROVAL_LIMIT = 25;
export interface SvgBulkApprovalItemV1 {
  catalog_entry_id: string;
  source_sha256: string;
  guide_sha256: string | null;
}
export interface SvgBulkApprovalResultV1 {
  catalog_entry_id: string;
  outcome: "APPROVED" | "FAILED";
  code: string | null;
}
export interface SvgBulkApprovalReceiptV1 {
  contract: "SvgBulkApprovalReceiptV1";
  approved: number;
  failed: number;
  results: SvgBulkApprovalResultV1[];
}

export interface SvgPlatformCatalogPageV1 {
  contract: "SvgPlatformCatalogPageV1";
  items: SvgCatalogAssetResponseV1[];
  total: number;
}

export interface SvgSampleImportFailureV1 {
  file_name: string;
  code: string;
}

export interface SvgSampleImportReceiptV1 {
  contract: "SvgSampleImportReceiptV1";
  total_recipes: number;
  imported: number;
  already_present: number;
  remaining: number;
  failures: SvgSampleImportFailureV1[];
}

const ERROR_MESSAGES: Record<string, string> = {
  FORBIDDEN: "Tài khoản hiện tại không có quyền quản trị nền tảng.",
  CONTENT_PERMISSION_REQUIRED: "Tài khoản hiện tại chưa có quyền duyệt nội dung.",
  INDEPENDENT_REVIEW_REQUIRED: "Người tạo hoặc người gửi không thể tự duyệt mục của mình.",
  SVG_ALREADY_APPROVED: "Mục này đã được duyệt.",
  SVG_NOT_PENDING_REVIEW: "Mục này không ở trạng thái chờ duyệt.",
  DEPENDENCY_UNAVAILABLE: "Dịch vụ lưu trữ chưa sẵn sàng. Vui lòng thử lại sau.",
  OBJECT_STORAGE_UNAVAILABLE: "Kho lưu trữ tệp chưa được cấu hình. Vui lòng liên hệ quản trị hệ thống.",
  SVG_PROVENANCE_URL_INVALID: "Đường dẫn nguồn phải là địa chỉ HTTPS hợp lệ.",
  SVG_COLOR_INVALID: "Màu SVG không hợp lệ. Chỉ dùng none hoặc mã hex 6 chữ số dạng #RRGGBB, ví dụ #A1B2C3.",
  SVG_SOURCE_INVALID: "Tệp SVG không hợp lệ hoặc không được hỗ trợ.",
  SVG_METADATA_INVALID: "Thông tin bản quyền hoặc mô tả SVG chưa hợp lệ.",
  SVG_GUIDE_SOURCE_MISMATCH: "Hướng dẫn phải dùng đúng phiên bản và mã nguồn của SVG đã chọn.",
  SVG_CATALOG_ITEM_NOT_FOUND: "Không tìm thấy mục SVG. Hãy kiểm tra mã mục đã nhập.",
  SVG_REVIEW_CONFLICT: "Chưa lưu được quyết định duyệt. Hãy tải lại rồi thử lại.",
  SVG_REVIEW_SOURCE_STALE: "Nguồn SVG đã thay đổi. Hãy tải lại mã băm mới trước khi duyệt.",
  SVG_REVIEW_GUIDE_STALE: "Hướng dẫn SVG đã thay đổi. Hãy dùng phiên bản mới nhất.",
  SVG_GUIDE_REVISION_CONFLICT: "Phiên bản hướng dẫn đã thay đổi. Hãy gửi lại nội dung mới nhất.",
  SVG_ASSET_UNAVAILABLE: "Mục SVG hiện không thể sử dụng.",
};

function fail(message: string): never {
  throw new Error(message);
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return !!value && typeof value === "object" && !Array.isArray(value);
}

function requiredText(value: unknown, label: string, min: number, max: number): asserts value is string {
  if (typeof value !== "string" || value.trim().length < min || value.length > max) {
    fail(`${label} phải có từ ${min} đến ${max} ký tự.`);
  }
}

function httpsUrl(value: unknown, label: string, max = Number.MAX_SAFE_INTEGER): asserts value is string {
  requiredText(value, label, 1, max);
  try {
    if (new URL(value).protocol !== "https:") fail(`${label} phải dùng HTTPS.`);
  } catch {
    fail(`${label} phải là địa chỉ HTTPS hợp lệ.`);
  }
}

function hash(value: unknown, label: string): asserts value is string {
  if (typeof value !== "string" || !HASH_PATTERN.test(value)) {
    fail(`${label} phải gồm đúng 64 ký tự thập lục phân.`);
  }
}

function stringArray(value: unknown, label: string, max?: number, min = 0): asserts value is string[] {
  if (!Array.isArray(value) || value.length < min || (max !== undefined && value.length > max) || value.some((item) => typeof item !== "string")) {
    fail(`${label} chưa đúng định dạng.`);
  }
}

export function validateSvgAssetRequest(body: SvgCatalogAssetCreateRequestV1): void {
  if (!isRecord(body) || body.contract !== "SvgCatalogAssetCreateRequestV1") fail("Loại yêu cầu SVG không hợp lệ.");
  requiredText(body.title_vi, "Tiêu đề", 1, 300);
  requiredText(body.topic_key, "Chủ đề", 1, 120);
  if (!/^[a-z0-9-]+$/.test(body.topic_key)) fail("Mã chủ đề chỉ gồm chữ thường, số và dấu gạch ngang.");
  requiredText(body.alt_text_vi, "Văn bản thay thế", 1, 500);
  httpsUrl(body.source_uri, "Đường dẫn nguồn", 2048);
  requiredText(body.license_id, "Mã giấy phép", 1, 120);
  httpsUrl(body.license_uri, "Đường dẫn giấy phép");
  requiredText(body.source_svg, "Nội dung SVG", 1, 1_000_000);
}

export function validateSvgGuideRequest(body: CreateSvgGuideRevisionRequestV1): void {
  if (!isRecord(body) || body.contract !== "CreateSvgGuideRevisionRequestV1") fail("Loại yêu cầu hướng dẫn không hợp lệ.");
  const guideValue = body.guide;
  if (!isRecord(guideValue) || guideValue.schema_version !== "SketchStrokeGuideV3") fail("Phiên bản hướng dẫn không hợp lệ.");
  const guide = guideValue as unknown as SketchStrokeGuideV3;
  requiredText(guide.guide_id, "Mã hướng dẫn", 1, Number.MAX_SAFE_INTEGER);
  requiredText(guide.title_vi, "Tiêu đề hướng dẫn", 1, 300);
  requiredText(guide.source_asset_ref, "Mã nguồn SVG", 1, Number.MAX_SAFE_INTEGER);
  if (!Number.isInteger(guide.source_asset_version) || guide.source_asset_version < 1) fail("Phiên bản SVG phải từ 1 trở lên.");
  hash(guide.source_sha256, "Mã băm nguồn");
  if (!Array.isArray(guide.parts) || guide.parts.length < 1 || guide.parts.length > 64) fail("Hướng dẫn cần từ 1 đến 64 phần.");
  for (const part of guide.parts) {
    if (!isRecord(part)) fail("Một phần của hướng dẫn chưa đúng định dạng.");
    requiredText(part.part_id, "Mã phần", 1, Number.MAX_SAFE_INTEGER);
    requiredText(part.label_vi, "Tên phần", 1, Number.MAX_SAFE_INTEGER);
    stringArray(part.path_ids, "Danh sách nét", 400, 1);
    stringArray(part.depends_on, "Danh sách phần phụ thuộc", 64);
  }
  if (!Array.isArray(guide.stages) || guide.stages.length < 4 || guide.stages.length > 8) fail("Hướng dẫn cần từ 4 đến 8 bước.");
  for (const stage of guide.stages) {
    if (!isRecord(stage)) fail("Một bước của hướng dẫn chưa đúng định dạng.");
    if (!Number.isInteger(stage.step_index) || stage.step_index < 1 || stage.step_index > 8) fail("Số thứ tự bước phải từ 1 đến 8.");
    requiredText(stage.instruction_vi, "Hướng dẫn từng bước", 1, 500);
    stringArray(stage.part_ids, "Danh sách phần của bước");
    stringArray(stage.new_path_ids, "Danh sách nét mới");
    stringArray(stage.animation_order, "Thứ tự nét vẽ");
  }
}

export function validateSvgReviewDecision(body: SvgReviewDecisionRequestV1): void {
  if (!isRecord(body) || body.contract !== "SvgReviewDecisionRequestV1") fail("Loại yêu cầu duyệt SVG không hợp lệ.");
  hash(body.source_sha256, "Mã băm nguồn");
  if (body.guide_sha256 !== null) hash(body.guide_sha256, "Mã băm hướng dẫn");
  if (body.decision !== "APPROVE" && body.decision !== "REJECT") fail("Quyết định duyệt không hợp lệ.");
  if (body.decision === "REJECT" && (typeof body.reason !== "string" || !body.reason.trim())) fail("Cần nêu lý do khi từ chối.");
  if (body.reason !== undefined && (typeof body.reason !== "string" || body.reason.length > 1000)) fail("Lý do không được vượt quá 1000 ký tự.");
}

function errorCode(error: unknown): string | undefined {
  if (!error || typeof error !== "object") return undefined;
  const value = error as { code?: unknown; detail?: { code?: unknown }; body?: { detail?: { code?: unknown } } };
  const code = value.code ?? value.detail?.code ?? value.body?.detail?.code;
  return typeof code === "string" ? code : undefined;
}

export function svgCatalogAdminErrorMessage(error: unknown): string {
  const code = errorCode(error);
  if (code && ERROR_MESSAGES[code]) return ERROR_MESSAGES[code];
  return "Không thể hoàn tất thao tác SVG. Vui lòng kiểm tra thông tin và thử lại.";
}

async function post<T>(path: string, body: unknown, timeoutMs?: number): Promise<T> {
  const init = { method: "POST", body: JSON.stringify(body) };
  try {
    return await (timeoutMs ? backendRequest<T>(path, init, { timeoutMs }) : backendRequest<T>(path, init));
  } catch (error) {
    throw new Error(svgCatalogAdminErrorMessage(error));
  }
}

export async function createSvgCatalogAsset(body: SvgCatalogAssetCreateRequestV1): Promise<SvgCatalogAssetResponseV1> {
  validateSvgAssetRequest(body);
  return post<SvgCatalogAssetResponseV1>(ASSETS_PATH, body);
}

export async function createSvgGuideRevision(
  catalogEntryId: string,
  body: CreateSvgGuideRevisionRequestV1,
): Promise<SvgGuideRevisionReceiptV1> {
  requiredText(catalogEntryId, "Mã mục SVG", 1, Number.MAX_SAFE_INTEGER);
  validateSvgGuideRequest(body);
  return post<SvgGuideRevisionReceiptV1>(`${ASSETS_PATH}/${encodeURIComponent(catalogEntryId)}/guide-revisions`, body);
}

export async function decideSvgCatalogAsset(
  catalogEntryId: string,
  body: SvgReviewDecisionRequestV1,
): Promise<SvgCatalogAssetResponseV1> {
  requiredText(catalogEntryId, "Mã mục SVG", 1, Number.MAX_SAFE_INTEGER);
  validateSvgReviewDecision(body);
  return post<SvgCatalogAssetResponseV1>(`${ASSETS_PATH}/${encodeURIComponent(catalogEntryId)}/decision`, body);
}

export async function bulkApproveSvgCatalogAssets(items: SvgBulkApprovalItemV1[]): Promise<SvgBulkApprovalReceiptV1> {
  if (items.length < 1 || items.length > SVG_BULK_APPROVAL_LIMIT) fail(`Chỉ duyệt được từ 1 đến ${SVG_BULK_APPROVAL_LIMIT} mục mỗi lần.`);
  return post<SvgBulkApprovalReceiptV1>(BULK_APPROVALS_PATH, { contract: "SvgBulkApprovalRequestV1", items });
}

export async function listSvgCatalogAssets(
  options: { limit: number; offset: number; query?: string; reviewState?: SvgReviewStateFilter | ""; source?: SvgVisibilityScope | "" },
): Promise<SvgPlatformCatalogPageV1> {
  const search = new URLSearchParams({ limit: String(options.limit), offset: String(options.offset) });
  const query = options.query?.trim();
  if (query) search.set("q", query);
  if (options.reviewState) search.set("review_state", options.reviewState);
  if (options.source) search.set("source", options.source);
  return backendRequest<SvgPlatformCatalogPageV1>(`${ASSETS_PATH}?${search.toString()}`);
}

/** The backend list endpoint accepts at most this many items per page. */
const PENDING_LIST_PAGE_SIZE = 100;
/** Safety bound so a misbehaving total can never loop forever (100 pages = 10,000 items). */
const PENDING_LIST_MAX_PAGES = 100;

/** Reads every item that waits for review, across all list pages, keeping the source filter. */
export async function listPendingSvgCatalogAssets(
  options: { source?: SvgVisibilityScope | "" } = {},
): Promise<SvgCatalogAssetResponseV1[]> {
  const found = new Map<string, SvgCatalogAssetResponseV1>();
  let offset = 0;
  for (let pageIndex = 0; pageIndex < PENDING_LIST_MAX_PAGES; pageIndex += 1) {
    const page = await listSvgCatalogAssets({
      limit: PENDING_LIST_PAGE_SIZE,
      offset,
      reviewState: "PENDING_REVIEW",
      source: options.source ?? "",
    });
    page.items
      .filter((item) => item.review_state === "PENDING_REVIEW")
      .forEach((item) => found.set(item.catalog_entry_id, item));
    offset += page.items.length;
    if (page.items.length === 0 || offset >= page.total) break;
  }
  return [...found.values()];
}

export async function getSvgCatalogAsset(catalogEntryId: string): Promise<SvgCatalogAssetResponseV1> {
  requiredText(catalogEntryId, "Mã mục SVG", 1, Number.MAX_SAFE_INTEGER);
  return backendRequest<SvgCatalogAssetResponseV1>(`${ASSETS_PATH}/${encodeURIComponent(catalogEntryId)}`);
}

export async function importSvgSampleAssets(limit: number): Promise<SvgSampleImportReceiptV1> {
  return post<SvgSampleImportReceiptV1>(
    SAMPLE_IMPORT_PATH,
    { contract: "SvgSampleImportRequestV1", limit },
    SAMPLE_IMPORT_TIMEOUT_MS,
  );
}
