import { BackendApiError, apiBaseUrl, createIdempotencyKey } from "./backendApi";
import { parseApiError } from "./errorEnvelope";
import { authorizedHeaders, enc, mediaReadSignal } from "./teacherHttp";
import { uploadPresentationImage, type PresentationUploadKeys } from "./teacherPresentationApi";

const NO_IMAGE = "Tranh minh họa chưa thể hiển thị. Hãy tải lại giáo án.";
const ASSET_REF = /^upl_[A-Za-z0-9._:-]{1,60}$/;

/** Upload target of the picture of one lesson (the backend resolves `lesson:<lesson_id>`). */
export const lessonIllustrationTarget = (lessonId: string) => `lesson:${lessonId}`;

/**
 * The picture a Teacher uploads to a lesson (FEAT-114 revision 6). It is a plain upload: JPEG, PNG
 * or WebP up to 20 MiB, the same rule as a slide picture. No AI is involved.
 */
export const teacherLessonIllustrationApi = {
  upload(file: File, lessonId: string, keys?: PresentationUploadKeys, onProgress?: (done: number, total: number) => void): Promise<string> {
    return uploadPresentationImage(file, lessonIllustrationTarget(lessonId), keys, onProgress);
  },

  async image(organizationId: string, lessonId: string, assetRef: string, signal?: AbortSignal): Promise<Blob> {
    if (!ASSET_REF.test(assetRef)) throw new BackendApiError(NO_IMAGE, "INVALID_REQUEST", 400);
    const headers = await authorizedHeaders();
    const requestId = createIdempotencyKey();
    headers.set("Accept", "image/jpeg, image/png, image/webp");
    headers.set("X-Request-ID", requestId);
    const path = `/api/lesson-library/v1/organizations/${enc(organizationId)}/lessons/${enc(lessonId)}/illustration-images/${enc(assetRef)}`;
    let response: Response;
    try { response = await fetch(`${apiBaseUrl()}${path}`, { method: "GET", headers, signal: mediaReadSignal(signal) }); }
    catch (cause) {
      if (cause instanceof Error && cause.name === "AbortError") throw cause;
      throw new BackendApiError(NO_IMAGE, "NETWORK_ERROR", 0, requestId);
    }
    if (!response.ok) {
      let body: unknown = null;
      try { body = await response.json() as unknown; } catch { /* hide non-envelope content */ }
      const parsed = parseApiError(body, response.status, response.headers.get("X-Request-ID") ?? requestId);
      throw new BackendApiError(NO_IMAGE, parsed.code, response.status, parsed.requestId);
    }
    const contentType = response.headers.get("Content-Type")?.split(";")[0].trim().toLowerCase();
    if (contentType !== "image/jpeg" && contentType !== "image/png" && contentType !== "image/webp") {
      throw new BackendApiError(NO_IMAGE, "INVALID_RESPONSE", 502, requestId);
    }
    return response.blob();
  },
};
