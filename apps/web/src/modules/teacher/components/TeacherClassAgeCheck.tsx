import { useId, useRef, useState } from "react";
import { BackendApiError, createIdempotencyKey } from "../../../shared/api/backendApi";
import { teacherProfileApi } from "../../../shared/api/teacherProfileApi";
import { Alert, Button, FormField } from "../../../shared/ui";
import { PROFILE_AGE_MONTHS } from "../../../shared/api/teacherRosterApi";
import { ageMonthsInBand, sharedBandLabel, teacherAgeBandRange } from "../services/ageBands";
import { FormActionBar } from "./FormActionBar";

function failureMessage(cause: unknown): string {
  if (cause instanceof BackendApiError) {
    if (cause.code === "STALE_REVISION") return "Hồ sơ vừa được thay đổi. Hãy thử lại.";
    if (cause.code === "INVALID_STATE_TRANSITION") return "Lớp không ở trạng thái hoạt động nên chưa sửa được tuổi.";
    if (cause.code === "CONSENT_NOT_EFFECTIVE") return "Hồ sơ hiện chưa đủ điều kiện để chỉnh sửa.";
    if (cause.status === 403) return "Chỉ giáo viên được phân công cho lớp này mới sửa được tuổi của hồ sơ.";
    if (cause.status === 404) return "Không tìm thấy hồ sơ hoặc bạn không có quyền truy cập.";
  }
  return "Chưa lưu được tuổi. Hãy thử lại sau.";
}

/**
 * Compares the class age of one child with what the Parent shares. With the exact age (FEAT-116,
 * an opt-in share field) the Teacher takes that age in one click; with only the age band
 * (FEAT-114 revision 6) the Teacher types the months.
 */
export function TeacherClassAgeCheck({ organizationId, classId, childId, childName, ageMonths, parentBandRef, parentAgeMonths = null, canEdit, onSaved }: {
  organizationId: string;
  classId: string;
  childId: string;
  childName: string;
  ageMonths: number;
  /** Band of the active Parent share; null when the share has no band value. */
  parentBandRef: string | null;
  /** Exact age of the active Parent share; null when the Parent did not share it. */
  parentAgeMonths?: number | null;
  canEdit: boolean;
  onSaved: () => void;
}) {
  const inputId = useId();
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const pending = useRef<{ signature: string; key: string } | null>(null);

  const exact = typeof parentAgeMonths === "number";
  if (exact && parentAgeMonths === ageMonths) return null;
  if (!exact && !parentBandRef) return null;
  const shared = !exact && parentBandRef ? teacherAgeBandRange(parentBandRef) : null;
  const range = shared && {
    min: Math.max(shared.min, PROFILE_AGE_MONTHS.min),
    max: Math.min(shared.max, PROFILE_AGE_MONTHS.max),
  };
  const canCopy = exact
    ? parentAgeMonths >= PROFILE_AGE_MONTHS.min && parentAgeMonths <= PROFILE_AGE_MONTHS.max
    : range && range.min <= range.max;
  if (!exact && (!parentBandRef || !range || ageMonthsInBand(ageMonths, parentBandRef) !== false)) return null;
  const label = parentBandRef ? sharedBandLabel(parentBandRef) : "";

  const typed = Number(text);
  const valid = range !== null && /^\d{1,3}$/.test(text.trim()) && typed >= range.min && typed <= range.max;

  const save = async (value: number) => {
    if (saving || !canEdit || !canCopy) return;
    setSaving(true);
    setError(null);
    try {
      const page = await teacherProfileApi.listProfileRevisions(organizationId, classId, childId);
      const head = page.items[0];
      if (!head) throw new BackendApiError("Không tìm thấy hồ sơ.", "RESOURCE_NOT_FOUND", 404);
      const signature = JSON.stringify([organizationId, classId, childId, head.revision_no, value]);
      const key = pending.current?.signature === signature ? pending.current.key : createIdempotencyKey();
      pending.current = { signature, key };
      await teacherProfileApi.editProfile(organizationId, classId, childId, { expected_revision: head.revision_no, age_months: value }, key);
      pending.current = null;
      setOpen(false);
      onSaved();
    } catch (cause) {
      if (cause instanceof BackendApiError && cause.status > 0 && cause.status < 500) pending.current = null;
      setError(failureMessage(cause));
    } finally {
      setSaving(false);
    }
  };

  if (exact) {
    return (
      <div className="teacher-class-age-check">
        <Alert tone="warning" role="status">
          Tuổi ghi trong lớp của {childName} là {ageMonths} tháng, khác tuổi phụ huynh chia sẻ ({parentAgeMonths} tháng).
          {!canEdit && " Chỉ giáo viên của lớp đang hoạt động mới sửa được tuổi này."}
        </Alert>
        {error && <Alert role="alert" tone="danger">{error}</Alert>}
        {canEdit && canCopy && (
          <Button type="button" variant="secondary" size="sm" loading={saving} disabled={saving} onClick={() => void save(parentAgeMonths)}>
            {saving ? "Đang lưu…" : `Dùng tuổi phụ huynh chia sẻ (${parentAgeMonths} tháng)`}
          </Button>
        )}
      </div>
    );
  }
  if (!range) return null;

  return (
    <div className="teacher-class-age-check">
      <Alert tone="warning" role="status">
        Tuổi ghi trong lớp của {childName} là {ageMonths} tháng, nằm ngoài nhóm tuổi phụ huynh chia sẻ ({label}).
        {" "}Phụ huynh chỉ chia sẻ nhóm tuổi, không chia sẻ số tháng chính xác.
        {!canEdit && " Chỉ giáo viên của lớp đang hoạt động mới sửa được tuổi này."}
      </Alert>
      {canEdit && canCopy && !open && (
        <Button type="button" variant="secondary" size="sm" onClick={() => { setText(String(ageMonths < range.min ? range.min : range.max)); setError(null); setOpen(true); }}>
          Sửa tuổi trong lớp
        </Button>
      )}
      {canEdit && canCopy && open && (
        <form className="teacher-class-age-form" aria-label={`Sửa tuổi trong lớp của ${childName}`} onSubmit={(event) => { event.preventDefault(); if (valid) void save(typed); }}>
          <FormField label="Tuổi trong lớp (tháng)" htmlFor={inputId} required
            help={`Nhập số tháng trong khoảng ${range.min}–${range.max} theo nhóm tuổi phụ huynh chia sẻ. Hãy hỏi phụ huynh nếu chưa rõ số tháng.`}
            error={text.trim() && !valid ? `Tuổi phải là số nguyên từ ${range.min} đến ${range.max} tháng.` : undefined}>
            <input id={inputId} className="cozy-input" type="number" inputMode="numeric" min={range.min} max={range.max} step={1} required disabled={saving} value={text} onChange={(event) => { setText(event.target.value); setError(null); }} />
          </FormField>
          {error && <Alert role="alert" tone="danger">{error}</Alert>}
          <FormActionBar>
            <Button type="button" variant="secondary" disabled={saving} onClick={() => setOpen(false)}>Hủy</Button>
            <Button type="submit" variant="primary" loading={saving} disabled={saving || !valid}>{saving ? "Đang lưu…" : "Lưu tuổi"}</Button>
          </FormActionBar>
        </form>
      )}
    </div>
  );
}
