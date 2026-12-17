import { webSessionHeaders } from "../auth/webSessionStore";
import { BackendApiError, apiBaseUrl, createIdempotencyKey } from "./backendApi";
import { parseApiError } from "./errorEnvelope";

export interface FieldIssue { field: string; code: string }
/** A backend error that keeps the safe `field_errors` of a 400 (field path and code only, never a raw body). */
export class OccurrenceApiError extends BackendApiError {
  readonly fieldErrors: FieldIssue[];
  readonly retryable?: boolean;
  readonly retryAfterSeconds?: number;
  readonly currentVersion?: number;
  constructor(message: string, code: string, status: number, requestId: string | undefined, fieldErrors: FieldIssue[], retryable?: boolean, retryAfterSeconds?: number, currentVersion?: number) {
    super(message, code, status, requestId);
    this.name = "BackendApiError";
    this.fieldErrors = fieldErrors;
    this.retryable = retryable;
    this.retryAfterSeconds = retryAfterSeconds;
    this.currentVersion = currentVersion;
  }
}
export const SAFE_FIELD = /^[A-Za-z0-9_.[\]-]{1,80}$/;
export const SAFE_CODE = /^[A-Z][A-Z0-9_]{0,63}$/;
export const safeFieldErrors = (items: FieldIssue[]) => items.filter((item) => SAFE_FIELD.test(item.field) && SAFE_CODE.test(item.code)).slice(0, 20);

export interface ConditionalResult<T> { data: T | null; etag: string | null; notModified: boolean }
export const visibleAscii = /^[\x21-\x7E]{1,128}$/;

// Vietnamese copy for codes the shared table does not cover. Everything else uses the shared envelope message.
const CODE_MESSAGES: Record<string, string> = {

  GUIDE_CUSTOM_INVALID: "Hướng dẫn có chỗ chưa đúng quy tắc. Hãy xem các lỗi được liệt kê.",
  GUIDE_CUSTOM_REVIEW_BLOCKED: "Hướng dẫn còn lỗi phải sửa trước khi gửi duyệt hoặc chia sẻ.",
  GUIDE_CUSTOM_LOCKED: "Hướng dẫn đang chờ duyệt nên chưa sửa hoặc xóa được.",
  GUIDE_CUSTOM_NOT_IN_REVIEW: "Hướng dẫn này không còn ở trạng thái chờ duyệt.",
  GUIDE_CUSTOM_REASON_REQUIRED: "Hãy ghi lý do từ chối để giáo viên biết chỗ cần sửa.",
  GUIDE_CUSTOM_SELF_APPROVAL: "Người soạn không tự duyệt bài của mình. Hãy nhờ một admin khác.",
  GUIDE_CUSTOM_NO_SCHOOL: "Bạn chưa thuộc trường nào nên chưa chia sẻ cho trường được.",
  GUIDE_CUSTOM_VISIBILITY_INVALID: "Mức chia sẻ này không dùng được. Chia sẻ công khai cần gửi duyệt.",
  GUIDE_LINE_ART_UNREADABLE: "Tệp này không đọc được như một ảnh. Hãy chọn PNG hoặc JPEG.",
  GUIDE_LINE_ART_NO_LINES: "Chưa thấy nét vẽ rõ trong ảnh. Hãy chọn ảnh nét đậm trên nền sáng.",
  GUIDE_LINE_ART_UNAVAILABLE: "Máy chủ chưa bật tính năng cắt nét từ ảnh.",
  GUIDE_SUBJECT_NAME_INVALID: "Tên chủ thể cần 1 đến 60 ký tự.",
  GUIDE_SUBJECT_NOT_FOUND: "Không tìm thấy chủ thể này.",
  GUIDE_SUBJECT_SCOPE_INVALID: "Phạm vi dùng không hợp lệ.",
  GUIDE_SUBJECT_TEXTS_COUNT: "Mỗi bước cần đúng một đoạn chữ.",
  GUIDE_SUBJECT_TEXTS_EMPTY: "Mỗi bước cần có tên phần và lời hướng dẫn.",
  GUIDE_SUBJECT_TEXTS_MISSING: "Hãy viết chữ cho từng bước và lưu trước khi gửi duyệt.",
  GUIDE_SUBJECT_REASON_MISSING: "Hãy ghi lý do từ chối.",
  GUIDE_CUSTOM_NOT_IN_REVIEW: "Chủ thể này không còn ở trạng thái chờ duyệt.",
  GUIDE_TOPIC_EXISTS: "Đã có chủ đề tên này.",
  GUIDE_TOPIC_NOT_FOUND: "Không tìm thấy chủ đề này (chủ đề có sẵn không sửa hoặc xóa được).",
  GUIDE_TOPIC_IN_USE: "Còn chủ thể thuộc chủ đề này nên chưa xóa được.",
  GUIDE_CUSTOM_NAME_INVALID: "Tên hướng dẫn cần 1 đến 60 ký tự.",
  GUIDE_CUSTOM_NOTHING_TO_PUBLISH: "Chưa có bản nháp nào để xuất bản.",
  GUIDE_CUSTOM_PHOTO_UNREADABLE: "Tệp này không đọc được như một ảnh. Hãy chọn JPEG hoặc PNG.",
  GUIDE_CUSTOM_PHOTO_FORMAT: "Chỉ nhận ảnh JPEG hoặc PNG.",
  GUIDE_CUSTOM_PHOTO_TOO_LARGE: "Ảnh lớn quá 2 MB. Hãy chọn ảnh nhỏ hơn.",
  GUIDE_CUSTOM_STORE_NOT_CONFIGURED: "Máy chủ chưa bật nơi lưu hướng dẫn tùy chỉnh.",
  SUPPORT_NEEDS_UNAVAILABLE: "Mục này chưa khả dụng.",
  TEACHER_ASSIGNMENT_REQUIRED: "Bạn cần được phân công vào lớp trước khi tạo buổi dạy.",
  INDEPENDENT_REVIEW_REQUIRED: "Người tạo nội dung không thể tự duyệt. Hãy nhờ một giáo viên khác.",
  SVG_GUIDE_SOURCE_MISMATCH: "Guide cần gắn với đúng phiên bản và mã nguồn của SVG.",
  SVG_SOURCE_INVALID: "SVG không hợp lệ hoặc chứa nội dung không được chấp nhận. Hãy kiểm tra lại tệp.",
  SVG_PROVENANCE_URL_INVALID: "Liên kết nguồn và giấy phép phải là URL HTTPS hợp lệ.",
  SVG_ALREADY_APPROVED: "Hình này đã được duyệt.",
  SVG_REVIEW_REJECTED: "Hình đã bị từ chối. Hãy lưu phiên bản hướng dẫn mới trước khi gửi lại.",
  SVG_SUBMISSION_NOT_ALLOWED: "Chỉ gửi duyệt được hình của trường.",
  SVG_ASSET_READ_ONLY: "Chỉ người tạo hình mới được thêm hướng dẫn hoặc gửi duyệt.",
  SVG_SUBMISSION_AUDIENCE_LOCKED: "Hình đã được gửi với phạm vi chia sẻ khác. Hãy tải lại để xem.",
  SVG_REVIEW_SOURCE_STALE: "Hình vẽ đã thay đổi. Hãy tải lại rồi gửi duyệt.",
  SVG_REVIEW_GUIDE_STALE: "Hướng dẫn đã thay đổi. Hãy tải lại rồi gửi duyệt.",
  SVG_CATALOG_ITEM_NOT_FOUND: "Không tìm thấy nội dung hoặc bạn không có quyền truy cập. Hãy làm mới danh sách.",
  OCR_NOT_SUPPORTED: "Tài liệu đã tải lên chưa được hỗ trợ trích xuất.",
  ENCRYPTED_DOCUMENT_UNSUPPORTED: "Tài liệu được bảo vệ và không thể trích xuất.",
  UPLOAD_CHECKSUM_MISMATCH: "Dữ liệu tải lên không khớp mã kiểm tra. Hãy thử tải lại.",
  UPLOAD_CONTENT_MISMATCH: "Nội dung tệp không khớp định dạng đã chọn. Hãy chọn tệp khác.",
  MALWARE_DETECTED: "Tệp không được chấp nhận. Hãy chọn tệp khác.",
  STORAGE_UNAVAILABLE: "Dịch vụ lưu trữ tạm thời chưa sẵn sàng. Hãy thử lại sau.",
};
export const NOT_FOUND_OR_NO_ACCESS = "Không tìm thấy nội dung hoặc bạn không có quyền truy cập. Hãy làm mới danh sách.";

export function messageFor(status: number, code: string, parsedMessage: string): string {
  // A wrong-scope 404 and a missing id look the same on purpose (SRS 9.8): never reveal which one it was.
  if (status === 404 || code === "RESOURCE_NOT_FOUND") return NOT_FOUND_OR_NO_ACCESS;
  return CODE_MESSAGES[code] ?? parsedMessage;
}

export const TEACHER_AI_TIMEOUT_MS = 300_000;
const DEFAULT_TIMEOUT_MS = 30_000;

// Binary reads bypass the JSON request helper. Keep cancellation active through body consumption.
export function mediaReadSignal(caller?: AbortSignal): AbortSignal {
  const timeout = AbortSignal.timeout(DEFAULT_TIMEOUT_MS);
  return caller ? AbortSignal.any([caller, timeout]) : timeout;
}

function requestTimeout(path: string, init: RequestInit): number {
  const route = path.split("?")[0];
  if (init.body instanceof Blob || route.includes("/upload-sessions")) return 120_000;
  if (route.includes("/ai/") || (init.method === "POST" && (
    /\/story-runs\/[^/]+\/(assets|idea|transcript-confirmation|context-confirmation|subject-confirmation|story-rewrites|video-generations)$/.test(route)
    || route.endsWith("/svg-drafts") || route.endsWith("/sketch-decks")
  ))) return TEACHER_AI_TIMEOUT_MS;
  return DEFAULT_TIMEOUT_MS;
}

export async function request<T>(path: string, init: RequestInit = {}, conditional = false): Promise<ConditionalResult<T>> {
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  const requestId = headers.get("X-Request-ID") ?? createIdempotencyKey();
  headers.set("X-Request-ID", requestId);
  const controller = new AbortController();
  const cancel = () => controller.abort();
  if (init.signal?.aborted) throw new DOMException("Cancelled", "AbortError");
  init.signal?.addEventListener("abort", cancel, { once: true });
  const timer = setTimeout(() => controller.abort(new BackendApiError(
    "Đã hết thời gian chờ. Hãy kiểm tra lại trạng thái.", "REQUEST_TIMEOUT", 0, requestId,
  )), requestTimeout(path, init));
  try {
    // Bound token acquisition and response body reads as well as the fetch itself.
    return await Promise.race([
      new Promise<never>((_, reject) => {
        controller.signal.addEventListener("abort", () => reject(controller.signal.reason), { once: true });
      }),
      send<T>(path, { ...init, signal: controller.signal }, conditional, headers, requestId),
    ]);
  } finally {
    clearTimeout(timer);
    init.signal?.removeEventListener("abort", cancel);
  }
}

async function send<T>(path: string, init: RequestInit, conditional: boolean, headers: Headers, requestId: string): Promise<ConditionalResult<T>> {
  const token = await window.sketch2lifeAuth?.getIdToken().catch(() => null);
  init.signal?.throwIfAborted();
  if (!token) throw new BackendApiError("Phiên đăng nhập chưa sẵn sàng.", "AUTHENTICATION_REQUIRED", 401, requestId);
  headers.set("Authorization", `Bearer ${token}`);
  Object.entries(webSessionHeaders()).forEach(([key, value]) => headers.set(key, value));
  if (init.body && !(init.body instanceof Blob) && !(init.body instanceof FormData) && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  let response: Response;
  try { response = await fetch(`${apiBaseUrl()}${path}`, { ...init, headers }); }
  catch (cause) {
    if (cause instanceof Error && cause.name === "AbortError") throw cause;
    throw new BackendApiError("Không kết nối được dịch vụ.", "NETWORK_ERROR", 0, requestId);
  }
  const etag = response.headers.get("ETag");
  if (conditional && response.status === 304) return { data: null, etag, notModified: true };
  const text = await response.text();
  let body: unknown = null;
  if (text) {
    try { body = JSON.parse(text) as unknown; }
    catch { throw new BackendApiError("Dịch vụ trả về dữ liệu không hợp lệ.", "INVALID_RESPONSE", response.status, response.headers.get("X-Request-ID") ?? requestId); }
  }
  if (!response.ok) {
    const parsed = parseApiError(body, response.status, response.headers.get("X-Request-ID") ?? requestId);
    throw new OccurrenceApiError(messageFor(response.status, parsed.code, parsed.message), parsed.code, response.status, parsed.requestId, safeFieldErrors(parsed.fieldErrors), parsed.retryable, parsed.retryAfterSeconds, parsed.currentVersion);
  }
  return { data: body as T, etag, notModified: false };
}

export const data = <T>(result: ConditionalResult<T>): T => result.data as T;
export const enc = encodeURIComponent;
export const ifNoneMatch = (etag?: string): HeadersInit => (etag ? { "If-None-Match": etag } : {});
export function keyed(key: string, extra: HeadersInit = {}): Record<string, string> {
  if (!visibleAscii.test(key)) throw new BackendApiError("Khóa yêu cầu không hợp lệ.", "INVALID_IDEMPOTENCY_KEY", 400);
  return { ...Object.fromEntries(new Headers(extra)), "Idempotency-Key": key };
}

/** A keyed write: the key is validated inside the promise, so a bad key rejects instead of throwing synchronously. */
export async function write<T>(path: string, method: "POST" | "DELETE", key: string, body?: unknown, extra: HeadersInit = {}): Promise<T> {
  const result = await request<T>(path, { method, headers: keyed(key, extra), body: body === undefined ? undefined : JSON.stringify(body) });
  return data(result);
}


export async function authorizedHeaders(): Promise<Headers> {
  const token = await window.sketch2lifeAuth?.getIdToken().catch(() => null);
  if (!token) throw new BackendApiError("Phiên đăng nhập chưa sẵn sàng.", "AUTHENTICATION_REQUIRED", 401);
  return new Headers({ Authorization: `Bearer ${token}`, ...webSessionHeaders() });
}
