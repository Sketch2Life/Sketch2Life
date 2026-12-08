import { useId, useRef, useState } from "react";
import { BackendApiError, createIdempotencyKey } from "../../../shared/api/backendApi";
import { teacherProfileApi } from "../../../shared/api/teacherProfileApi";
import { Alert, Button, FormField } from "../../../shared/ui";
import { ageMonthsInBand, teacherAgeBandLabel, teacherAgeBandRange } from "../services/ageBands";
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
 * Compares the class age of one child with the age band the Parent shares (FEAT-114 revision 6).
 * The Parent shares only the band, never the exact months, so the Teacher types the months.
 */
export function TeacherClassAgeCheck({ organizationId, classId, childId, childName, ageMonths, parentBandRef, canEdit, onSaved }: {
  organizationId: string;
  classId: string;
  childId: string;
  childName: string;
  ageMonths: number;
  /** Band of the active Parent share; null when the share has no band value. */
  parentBandRef: string | null;
  canEdit: boolean;
  onSaved: () => void;
}) {
  const inputId = useId();
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const pending = useRef<{ signature: string; key: string } | null>(null);

  if (!parentBandRef) return null;
  const range = teacherAgeBandRange(parentBandRef);
  const matches = ageMonthsInBand(ageMonths, parentBandRef);
  const label = teacherAgeBandLabel(parentBandRef);
  if (matches !== false || !range) return null;

  const value = Number(text);
  const valid = /^\d{1,3}$/.test(text.trim()) && value >= range.min && value <= range.max;

  const save = async () => {
    if (!valid || saving || !canEdit) return;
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

  return (
    <div className="teacher-class-age-check">
      <Alert tone="warning" role="status">
        Tuổi ghi trong lớp của {childName} là {ageMonths} tháng, nằm ngoài nhóm tuổi phụ huynh chia sẻ ({label}).
        {" "}Phụ huynh chỉ chia sẻ nhóm tuổi, không chia sẻ số tháng chính xác.
        {!canEdit && " Chỉ giáo viên của lớp đang hoạt động mới sửa được tuổi này."}
      </Alert>
      {canEdit && !open && (
        <Button type="button" variant="secondary" size="sm" onClick={() => { setText(String(ageMonths < range.min ? range.min : range.max)); setError(null); setOpen(true); }}>
          Sửa tuổi trong lớp
        </Button>
      )}
      {canEdit && open && (
        <form className="teacher-class-age-form" aria-label={`Sửa tuổi trong lớp của ${childName}`} onSubmit={(event) => { event.preventDefault(); void save(); }}>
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
