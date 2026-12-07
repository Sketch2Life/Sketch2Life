import { Alert, Button, FormField } from "../../../shared/ui";
import { useState, type FormEvent } from "react";
import { teacherWorkspaceApi, type TeacherAccountProfile } from "../../../shared/api/teacherWorkspaceApi";

export function TeacherNameForm({ initialName = "", onSaved, onCancel, cancelLabel = "Huỷ" }: {
  initialName?: string; onSaved: (profile: TeacherAccountProfile) => void; onCancel: () => void; cancelLabel?: string;
}) {
  const [name, setName] = useState(initialName);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  async function submit(event: FormEvent) {
    event.preventDefault();
    const normalized = name.trim().replace(/\s+/gu, " ");
    if (/[\p{Cc}\p{Cf}@]/u.test(name) || [...normalized].length < 2 || [...normalized].length > 80) {
      setError("Họ tên phải có từ 2 đến 80 ký tự, không chứa @ hoặc ký tự điều khiển.");
      return;
    }
    setSaving(true);
    setError("");
    try { onSaved(await teacherWorkspaceApi.updateProfile(normalized)); }
    catch { setError("Không thể lưu họ tên. Vui lòng thử lại sau."); }
    finally { setSaving(false); }
  }
  return <form onSubmit={submit} className="cozy-form-stack">
    <FormField label="Họ tên" htmlFor="teacher-display-name">
      <input id="teacher-display-name" className="cozy-input" autoFocus value={name} onChange={(event) => setName(event.target.value)} disabled={saving} />
    </FormField>
    {error && <Alert tone="danger">{error}</Alert>}
    <div className="cozy-form-actions">
      <Button type="submit" variant="primary" disabled={saving}>Lưu</Button>
      <Button type="button" disabled={saving} onClick={onCancel}>{cancelLabel}</Button>
    </div>
  </form>;
}
