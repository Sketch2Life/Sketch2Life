import { useEffect, useMemo, useState } from "react";
import { AccessibleDialog } from "../components/ui";
import { Alert, Button, FormField } from "../ui";
import { guideApi, type NewSubject, type SubjectScope, type Topic } from "./guideApi";

interface Props {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  role: "teacher" | "admin";
  topics: Topic[];
  onCreated: (subject: NewSubject) => void;
}

const errorText = (cause: unknown) => (cause instanceof Error ? cause.message : "Có lỗi xảy ra. Hãy thử lại.");

/** The first thing "Tạo mới" asks: name, topic, picture and who it is for. The picture is cut into drawing steps on the server. */
export function NewSubjectDialog({ open, onOpenChange, role, topics, onCreated }: Props) {
  const [name, setName] = useState("");
  const [topic, setTopic] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [scope, setScope] = useState<SubjectScope>("SCHOOL");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const preview = useMemo(() => (file ? URL.createObjectURL(file) : ""), [file]);
  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview); }, [preview]);
  useEffect(() => { if (open) { setName(""); setFile(null); setError(""); setTopic(""); } }, [open]);
  const typed = topic.trim();
  const match = topics.find((item) => item.name_vi.toLowerCase() === typed.toLowerCase());
  const submit = async () => {
    if (!file) return;
    setBusy(true); setError("");
    try {
      const made = await guideApi.createNewSubject({ file, name_vi: name.trim(), ...(match ? { topic_id: match.topic_id } : { topic_name: typed }), scope: role === "admin" ? "PLATFORM" : scope });
      onCreated(made); onOpenChange(false);
    } catch (cause) { setError(errorText(cause)); } finally { setBusy(false); }
  };
  const ready = name.trim().length > 0 && typed.length > 0 && !!file;

  return (
    <AccessibleDialog open={open} onOpenChange={(next) => { if (!busy) onOpenChange(next); }} title="Chủ thể mới" showTitle
      description="Tải một ảnh nét vẽ. Hệ thống làm sạch ảnh và tự cắt thành các bước vẽ để bạn chỉnh lại." showDescription className="gs-dialog">
      <div className="gs-new-form">
        {error && <Alert tone="danger">{error}</Alert>}
        <FormField label="Tên chủ thể">
          <input className="cozy-input" value={name} maxLength={60} placeholder="Ví dụ: con rùa" onChange={(event) => setName(event.target.value)} />
        </FormField>
        <FormField label="Chủ đề" help={typed && !match ? "Chủ đề mới chỉ được tạo khi bài này được duyệt." : "Chọn chủ đề có sẵn hoặc gõ tên chủ đề mới."}>
          <input className="cozy-input" aria-label="Chủ đề" list="gs-topic-options" value={topic} maxLength={60} placeholder="Ví dụ: Động vật" onChange={(event) => setTopic(event.target.value)} />
          <datalist id="gs-topic-options">{topics.map((item) => <option key={item.topic_id} value={item.name_vi} />)}</datalist>
        </FormField>
        <FormField label="Ảnh nét vẽ" help="PNG hoặc JPEG, tối đa 2 MB. Nét đậm trên nền sáng sẽ cắt tốt nhất.">
          <label className="gs-upload">
            {file ? "Đổi ảnh khác" : "Chọn ảnh"}
            <input type="file" aria-label="Chọn ảnh nét vẽ" accept="image/png,image/jpeg" onChange={(event) => { setFile(event.target.files?.[0] ?? null); event.target.value = ""; }} />
          </label>
          {preview && <img className="gs-new-preview" src={preview} alt="Ảnh vừa chọn" />}
        </FormField>
        {role === "teacher" && (
          <fieldset className="gs-scope">
            <legend>Dùng cho</legend>
            <label><input type="radio" name="scope" checked={scope === "SCHOOL"} onChange={() => setScope("SCHOOL")} /> Trường của tôi <small>quản lý trường duyệt</small></label>
            <label><input type="radio" name="scope" checked={scope === "PLATFORM"} onChange={() => setScope("PLATFORM")} /> Cả nền tảng <small>admin duyệt</small></label>
          </fieldset>
        )}
        <div className="gs-new-actions">
          <Button variant="ghost" disabled={busy} onClick={() => onOpenChange(false)}>Hủy</Button>
          <Button variant="primary" disabled={busy || !ready} onClick={submit}>{busy ? "Đang cắt nét…" : "Tạo và cắt nét"}</Button>
        </div>
      </div>
    </AccessibleDialog>
  );
}
