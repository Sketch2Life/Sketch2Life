import "./editor-chrome.css";
import { LibraryItemButton } from "./panel/LibraryItemButton";
import { elementItem, type LibraryItem } from "./panel/panelItems";
import { matchesPanelSearch } from "./panel/usePanelSearch";
import { useEffect, useRef, useState } from "react";
import { BackendApiError, createIdempotencyKey } from "../../../shared/api/backendApi";
import { teacherPresentationApi, type GuideSlideSubject } from "../../../shared/api/teacherPresentationApi";
import { guideApi, type LearningStep } from "../../../shared/guides/guideApi";
import { usePhotoUrls } from "../../../shared/guides/usePhotoUrls";
import { rememberCanvasUpload } from "./canvasUploadCache";
import { newImage } from "./canvasModel";
import type { CanvasElement } from "./canvasTypes";

const MAX_IMAGE_BYTES = 20 * 1024 * 1024;
const DEFAULT_ASPECT = 16 / 9;
const EXTENSIONS = new Set(["jpg", "jpeg", "png", "webp"]);
const TYPES = new Set(["image/jpeg", "image/png", "image/webp"]);

export const FILE_ERROR = "Chọn ảnh JPEG, PNG hoặc WebP có kích thước tối đa 20 MiB.";

/** Same limits as the server: JPEG/PNG/WebP, 1 byte to 20 MiB. Returns a Vietnamese message, or null when the file is fine. */
export function checkImageFile(file: File): string | null {
  const extension = file.name.split(".").pop()?.toLowerCase() ?? "";
  if (!EXTENSIONS.has(extension) || (file.type && !TYPES.has(file.type.toLowerCase())) || file.size < 1 || file.size > MAX_IMAGE_BYTES) return FILE_ERROR;
  return null;
}

export function uploadErrorMessage(cause: unknown): string {
  if (cause instanceof BackendApiError) {
    if (cause.status === 413) return "Ảnh vượt quá giới hạn 20 MiB.";
    if (cause.status === 415) return "Định dạng ảnh chưa được hỗ trợ. Chọn JPEG, PNG hoặc WebP.";
    if (cause.status === 422) return "Ảnh tải lên chưa qua kiểm tra. Hãy chọn ảnh khác.";
    if (cause.status === 403 || cause.status === 404) return "Không còn quyền tải ảnh cho buổi dạy này.";
    if (cause.status === 0) return "Mất kết nối. Hãy kiểm tra mạng rồi thử lại.";
    if (cause.code === "INVALID_REQUEST" && cause.status === 400) return FILE_ERROR;
    if (cause.status >= 500) return "Dịch vụ tạm thời chưa sẵn sàng. Hãy thử lại sau.";
  } else if (cause instanceof TypeError) return "Mất kết nối. Hãy kiểm tra mạng rồi thử lại.";
  return "Chưa tải được ảnh. Hãy thử lại.";
}

/** Reads a picture's shape through an object URL that is always released. Resolves null when the browser cannot decode it. */
export function readAspect(file: File, onSize?: (size: { w: number; h: number }) => void): Promise<number | null> {
  return new Promise((resolve) => {
    const url = URL.createObjectURL(file);
    const image = new Image();
    let done = false;
    const finish = (value: number | null) => { if (done) return; done = true; clearTimeout(timer); URL.revokeObjectURL(url); resolve(value); };
    const timer = setTimeout(() => finish(null), 5000);
    image.onload = () => {
      if (image.naturalWidth > 0 && image.naturalHeight > 0) {
        onSize?.({ w: image.naturalWidth, h: image.naturalHeight });
        finish(image.naturalWidth / image.naturalHeight);
      } else finish(null);
    };
    image.onerror = () => finish(null);
    image.src = url;
  });
}

export interface ImagePickerProps {
  occurrenceId: string;
  inline?: boolean;
  query?: string;
  onItem?: (item: LibraryItem) => void;
  onIntake?: (file: File, alt: string) => void;
  /** Returns true when the element was added; false when the slide refused it (full). */
  onPick: (element: CanvasElement) => boolean;
}

type Tab = "upload" | "library";
/** `label` describes the picture (its alt text); `name` is what the list calls it, with the step so no two read alike. */
interface LibraryPhoto { photoId: string; label: string; name: string; aspect: number }

export function ImagePicker({ occurrenceId, onPick, inline = false, onItem, onIntake, query = "" }: ImagePickerProps) {
  const [tab, setTab] = useState<Tab>("upload");
  const [file, setFile] = useState<File | null>(null);
  const [alt, setAlt] = useState("");
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const keys = useRef<{ signature: string; create: string; complete: string } | null>(null);

  const [subjects, setSubjects] = useState<GuideSlideSubject[] | null>(null);
  const [photos, setPhotos] = useState<LibraryPhoto[] | null>(null);
  const [subjectId, setSubjectId] = useState<string | null>(null);
  const urls = usePhotoUrls();
  const mounted = useRef(true);
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);

  useEffect(() => {
    if (inline || tab !== "library" || subjects) return undefined;
    let active = true;
    Promise.resolve().then(() => teacherPresentationApi.guideSlideSubjects(occurrenceId))
      .then((items) => { if (active) setSubjects(items); })
      .catch(() => { if (active) { setSubjects([]); setError("Chưa tải được thư viện ảnh. Hãy thử lại sau."); } });
    return () => { active = false; };
  }, [tab, subjects, occurrenceId, inline]);

  const openSubject = (id: string) => {
    setSubjectId(id); setPhotos(null); setError(null);
    Promise.resolve().then(() => guideApi.system(id)).then((workspace) => {
      if (!mounted.current) return;
      const seen = new Set<string>();
      const list: LibraryPhoto[] = [];
      for (const step of workspace.builtin.steps as LearningStep[]) {
        let ofStep = 0;
        for (const picture of [step.closeup, step.photo]) {
          if (!picture || seen.has(picture.photo_id)) continue;
          seen.add(picture.photo_id);
          ofStep += 1;
          const label = step.term_vi || "Ảnh minh họa";
          const name = `Bước ${step.step_index}: ${label}${ofStep > 1 ? ` (ảnh ${ofStep})` : ""}`;
          list.push({ photoId: picture.photo_id, label, name, aspect: picture.aspect && picture.aspect > 0 ? picture.aspect : 1 });
          urls.want(picture.photo_id);
        }
      }
      setPhotos(list);
    }).catch(() => { setPhotos([]); setError("Chưa tải được ảnh của chủ đề này."); });
  };

  const choose = (selected: File | null) => {
    setError(null);
    if (!selected) { setFile(null); return; }
    const problem = checkImageFile(selected);
    if (problem) { setFile(null); setError(problem); return; }
    setFile(selected); keys.current = null;
  };

  const upload = async () => {
    if (!file || !alt.trim() || busy) return;
    if (onIntake) {
      onIntake(file, alt.trim());
      setFile(null);
      setAlt("");
      return;
    }
    const signature = JSON.stringify([occurrenceId, file.name, file.size, file.lastModified]);
    if (!keys.current || keys.current.signature !== signature) keys.current = { signature, create: createIdempotencyKey(), complete: createIdempotencyKey() };
    setBusy(true); setError(null); setProgress(0);
    try {
      const aspect = (await readAspect(file)) ?? DEFAULT_ASPECT;
      const ref = await teacherPresentationApi.uploadImage(file, occurrenceId, keys.current, (done, total) => setProgress(Math.floor((done / total) * 100)));
      if (!mounted.current) return;
      rememberCanvasUpload(occurrenceId, ref, file);
      keys.current = null;
      // The form is kept when the slide refuses the picture (full), so nothing the teacher typed is lost.
      if (onPick(newImage({ asset_ref: ref }, alt.trim(), aspect))) { setFile(null); setAlt(""); }
    } catch (cause) {
      if (mounted.current) setError(uploadErrorMessage(cause));
    } finally { if (mounted.current) { setBusy(false); setProgress(null); } }
  };

  const pickLibrary = (photo: LibraryPhoto) => {
    onPick(newImage({ photo_id: photo.photoId }, photo.label, photo.aspect));
  };

  return (
    <div className="ed-tool-picker" aria-label="Thêm ảnh">
      {!inline && <div role="tablist" aria-label="Nguồn ảnh">
        <button type="button" role="tab" aria-selected={tab === "upload"} onClick={() => { setTab("upload"); setError(null); }}>Tải ảnh lên</button>
        <button type="button" role="tab" aria-selected={tab === "library"} onClick={() => { setTab("library"); setError(null); }}>Ảnh trong thư viện hướng dẫn</button>
      </div>}
      {(inline || tab === "upload") && (
        <div role={inline ? undefined : "tabpanel"}>
          <label className="ed-file">
            <input type="file" aria-label="Chọn ảnh" accept="image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp" disabled={busy} onChange={(event) => choose(event.target.files?.[0] ?? null)} />
            <span className="ed-file__button">Chọn ảnh</span>
            <span className="ed-file__name">{file?.name ?? "Chưa chọn tệp"}</span>
          </label>
          <label>Mô tả ảnh
            <input type="text" required maxLength={300} value={alt} disabled={busy} onChange={(event) => setAlt(event.target.value)} />
          </label>
          <button type="button" disabled={!file || !alt.trim() || busy} onClick={() => void upload()}>
            {busy ? `Đang tải ${progress ?? 0}%…` : "Thêm ảnh"}
          </button>
          {!busy && (!file || !alt.trim()) && <p>Chọn ảnh và nhập mô tả để thêm.</p>}
        </div>
      )}
      {!inline && tab === "library" && (
        <div role="tabpanel">
          {!subjects && <p>Đang tải…</p>}
          {subjects && subjects.length === 0 && !error && <p>Chưa có chủ đề nào.</p>}
          {subjects && !subjectId && subjects.map((subject) => (
            <button key={subject.subject_id} type="button" onClick={() => openSubject(subject.subject_id)}>{subject.name_vi}</button>
          ))}
          {subjectId && !photos && <p>Đang tải…</p>}
          {photos && photos.length === 0 && !error && <p>Chủ đề này chưa có ảnh.</p>}
          {photos?.filter((photo) => matchesPanelSearch(photo.name, query)).map((photo) => onItem ? (
            <LibraryItemButton key={photo.photoId} onAdd={onItem} item={elementItem(`photo-${photo.photoId}`, "IMAGE", photo.name, () => newImage({ photo_id: photo.photoId }, photo.label, photo.aspect), { src: urls.urlOf(photo.photoId) ?? undefined })} />
          ) : (
            <button key={photo.photoId} type="button" aria-label={`Thêm ảnh: ${photo.name}`} onClick={() => pickLibrary(photo)}>
              {urls.urlOf(photo.photoId) ? <img src={urls.urlOf(photo.photoId)} alt="" width={96} /> : null}
              <span>{photo.name}</span>
            </button>
          ))}
          {subjectId && <button type="button" onClick={() => { setSubjectId(null); setPhotos(null); }}>Chọn chủ đề khác</button>}
        </div>
      )}
      {error && <p role="alert">{error}</p>}
    </div>
  );
}
