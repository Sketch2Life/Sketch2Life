import { useRef, useState } from "react";
import { ImagePicker } from "../ImagePicker";
import { elementItem, type LibraryItem } from "./panelItems";
import { UploadProgress } from "../UploadProgress";
import { EmptyState } from "../EmptyState";
import { VideoAdder } from "./VideoAdder";
import type { ImageIntake } from "../useImageIntake";

const ACCEPT = "image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp";
const altOf = (file: File) => file.name.replace(/\.[^.]+$/, "").replace(/[-_]+/g, " ").trim().slice(0, 300) || "Ảnh tải lên";

/** Uploads: pictures from this computer (click or drop, no description needed) and videos from a link. */
export function UploadsTab({ occurrenceId, onAdd, query = "", intake }: {
  occurrenceId: string; query?: string; onAdd(item: LibraryItem): void; intake?: ImageIntake;
}) {
  const input = useRef<HTMLInputElement>(null);
  const videoInput = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const take = (list: FileList | File[] | null) => {
    const files = Array.from(list ?? []);
    if (!intake || !files.length) return;
    intake.ingest(files, null, "picker", altOf(files[0]));
  };
  return <>
    <section className="ed-uploads" aria-label="Ảnh và video từ máy tính">
      {intake ? <div className="ed-upload-drop" data-over={over || undefined}
        onDragOver={(event) => { if (event.dataTransfer.types.includes("Files")) { event.preventDefault(); setOver(true); } }}
        onDragLeave={() => setOver(false)}
        onDrop={(event) => { event.preventDefault(); event.stopPropagation(); setOver(false); take(event.dataTransfer.files); }}>
        <button type="button" className="ed-upload-drop__btn" onClick={() => input.current?.click()}>Tải ảnh lên</button>
        <button type="button" className="ed-upload-drop__btn" onClick={() => videoInput.current?.click()}>Tải video lên</button>
        <span>Kéo ảnh hoặc video vào đây hoặc thẳng vào slide. JPG, PNG, WebP, MP4, tối đa 20 MB.</span>
        <input ref={input} type="file" multiple accept={ACCEPT} hidden aria-label="Chọn ảnh từ máy tính"
          onChange={(event) => { take(event.target.files); event.target.value = ""; }} />
        <input ref={videoInput} type="file" multiple accept="video/mp4,.mp4" hidden aria-label="Chọn video từ máy tính"
          onChange={(event) => { take(event.target.files); event.target.value = ""; }} />
      </div> : <ImagePicker occurrenceId={occurrenceId} inline query={query} onItem={onAdd} onPick={(element) => {
        if (element.type !== "IMAGE") return false;
        onAdd(elementItem(element.id, "IMAGE", element.alt_text, () => element));
        return true;
      }} />}
      {!intake?.items.length && <EmptyState icon="image" title="Chưa có ảnh hoặc video." body="Kéo tệp vào slide hoặc bấm Tải ảnh / video lên." />}
      {intake && <UploadProgress items={intake.items} onRetry={intake.retry} onDismiss={intake.dismiss} />}
    </section>
    <VideoAdder disabled={false} onAdd={onAdd} />
  </>;
}
