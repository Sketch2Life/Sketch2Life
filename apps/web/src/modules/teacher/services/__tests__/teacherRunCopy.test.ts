import { describe, expect, it } from "vitest";
import { BackendApiError } from "../../../../shared/api/backendApi";
import { copy, deleteErrorCopy, errorCopy } from "../teacherRunCopy";
import { drawingRefusal, storyRefusal } from "../teacherRunLogic";
const codes = ["PROFILE_AGE_OUT_OF_SCOPE","ACTION_NOT_ALLOWED","TEACHER_ACTIVE_RUN_CONFLICT","ACTIVE_RUN_EXISTS","SAMPLE_VIDEO_ALREADY_EXISTS","LESSON_PLAN_NOT_APPROVED","INVALID_STATE_TRANSITION","STALE_REVISION","INVALID_REQUEST","INVALID_IDEMPOTENCY_KEY","MULTI_CHILD_NOT_SUPPORTED","TRANSCRIPT_NOT_CONFIRMED","SUBJECT_NOT_CONFIRMED","PROFILE_CONTEXT_NOT_CONFIRMED","STORY_REWRITE_LIMIT_REACHED","VIDEO_QUOTA_EXCEEDED","VIDEO_REGENERATION_LIMIT_REACHED","SUBSCRIPTION_RESTRICTED","PARENT_STORE_UNAVAILABLE","PARENT_STORY_RUN_STORE_UNAVAILABLE","DEPENDENCY_UNAVAILABLE","AUDIO_TOO_LARGE","IMAGE_DIMENSIONS_EXCEEDED","MEDIA_TOO_LARGE","UNSUPPORTED_MEDIA_TYPE","UPLOAD_INCOMPLETE","UPLOAD_CHECKSUM_MISMATCH","UPLOAD_CONTENT_MISMATCH","INVALID_TOKEN","TOKEN_EXPIRED","RANGE_NOT_SATISFIABLE","NETWORK_ERROR"];
describe("teacher error copy",()=>{
 it("uses the short sample video page title",()=>{expect(copy.title).toBe("Video mẫu");});
 it.each(codes)("provides safe Vietnamese copy for %s",code=>{const message=errorCopy(new BackendApiError("raw",code,400)); expect(message).not.toBe(copy.generic); expect(message).not.toMatch(/\b[A-Z][A-Z0-9]+(?:_[A-Z0-9]+)+\b|http|upl_/i); expect(message).toMatch(/[À-ỹĐđ]/);});
 it.each([
  ["QUOTA_ALLOCATION_NOT_FOUND", "chưa phân bổ"],
  ["TEACHER_QUOTA_INSUFFICIENT", "đã dùng hết"],
  ["SCHOOL_QUOTA_INSUFFICIENT", "Nhà trường đã hết"],
 ])("explains the BR-38 quota refusal %s", (code, phrase) => {
  expect(errorCopy(new BackendApiError("raw", code, 409))).toContain(phrase);
 });
 it("falls back for an unknown code and status",()=>{expect(errorCopy(new BackendApiError("raw","NEW_CODE",418))).toBe(copy.generic);expect(errorCopy(new Error("raw"))).toBe(copy.generic);});
 it("maps store and dependency failures by code and keeps plan-fence copy local",()=>{for(const code of ["PARENT_STORE_UNAVAILABLE","PARENT_STORY_RUN_STORE_UNAVAILABLE","DEPENDENCY_UNAVAILABLE"]) expect(errorCopy(new BackendApiError("server secret",code,503))).toBe(copy.dependencyUnavailable);expect(errorCopy(new BackendApiError("server secret","VIDEO_REGENERATION_LIMIT_REACHED",409))).toContain("hủy lượt");expect(errorCopy(new BackendApiError("server secret","INVALID_STATE_TRANSITION",409))).not.toContain("server secret");expect(errorCopy(new BackendApiError("server secret","STALE_REVISION",409))).not.toContain("server secret");});
 it("maps settled-run delete conflict and not-found safely",()=>{expect(deleteErrorCopy(new BackendApiError("raw","INVALID_STATE_TRANSITION",409))).toBe(copy.deleteConflict);expect(deleteErrorCopy(new BackendApiError("raw","RESOURCE_NOT_FOUND",404))).toContain("Không tìm thấy");expect(copy.deleteConfirm).toContain("không thể hoàn tác");});
});

describe("drawing input refusal (safety gate G1)", () => {
  const retry = " Nếu không tải được ảnh khác, hãy hủy lượt này và tạo lượt mới.";
  const failed = (error_code: string, job_state = "FAILED") =>
    drawingRefusal({ run_state: "INPUT_REVIEW", job_state, error_code } as never);

  it("explains written personal data and what to do when no retake is left", () => {
    expect(failed("DRAWING_PERSONAL_DATA")).toBe(
      "Ảnh có thông tin cá nhân được viết trong tranh. Vui lòng chụp một ảnh khác không có thông tin này." + retry,
    );
  });

  it("explains a picture that is not a drawing", () => {
    expect(failed("DRAWING_NOT_A_DRAWING")).toBe(
      "Ảnh chưa phải là tranh vẽ. Vui lòng chụp lại bức tranh, không chụp người thật." + retry,
    );
  });

  it("explains an unknown drawing check and recovery", () => {
    expect(failed("DRAWING_CHECK_UNKNOWN")).toBe(
      "Chưa thể kiểm tra bức tranh. Vui lòng tải lại ảnh nếu còn lượt thay tranh." + retry,
    );
  });

  it("says nothing for another failure or once a new drawing is in progress", () => {
    expect(failed("DRAWING_ANALYSIS_FAILED")).toBeNull();
    expect(failed("DRAWING_PERSONAL_DATA", "RUNNING")).toBeNull();
  });
});

describe("story text input refusal", () => {
  it.each([
    ["STORY_INPUT_UNSAFE", "không phù hợp với trẻ"],
    ["STORY_INPUT_PRIVATE_DATA", "thông tin cá nhân"],
    ["STORY_INPUT_NAME_INVALID", "Tên nhân vật"],
  ])("explains %s without repeating the refused text", (code, phrase) => {
    const message = errorCopy(new BackendApiError("refused words", code, 422));
    expect(message).toContain(phrase);
    expect(message).toContain("Hãy ");
    expect(message).not.toMatch(/refused words|STORY_/);
  });
});

describe("story safety refusal", () => {
  const failed = (error_code: string, extra: object = {}) =>
    storyRefusal({
      run_state: "SCRIPT_REVIEW", job_state: "FAILED", error_code,
      story: { title: "t" }, story_status: "DRAFT", story_revision_no: 1, video: null, ...extra,
    } as never);

  it.each([
    ["STORY_SAFETY_UNSAFE", "không đạt kiểm tra an toàn"],
    ["STORY_SAFETY_UNKNOWN", "Chưa kiểm tra được độ an toàn"],
  ])("explains %s and offers a rewrite when one is possible", (code, phrase) => {
    expect(failed(code)).toContain(phrase);
    expect(failed(code)).toContain("Viết lại");
  });

  it("asks for a new run when no rewrite is possible", () => {
    for (const extra of [{ story: null, story_revision_no: null }, { story_revision_no: 4 }]) {
      expect(failed("STORY_SAFETY_UNSAFE", extra)).toContain("hủy lượt này và tạo lượt mới");
      expect(failed("STORY_SAFETY_UNSAFE", extra)).not.toContain("Viết lại");
    }
  });

  it("says nothing for another failure or while a new script is being written", () => {
    expect(failed("STORY_OUTPUT_INVALID")).toBeNull();
    expect(failed("STORY_SAFETY_UNSAFE", { job_state: "RUNNING" })).toBeNull();
  });
});
