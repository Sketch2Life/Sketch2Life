import { useState } from "react";
import { parseVideoUrl } from "../../../../shared/slides/videoUrl";
import { newVideo } from "../canvasModel";
import { elementItem, type LibraryItem } from "./panelItems";
import { LibraryItemButton } from "./LibraryItemButton";

/** Paste a YouTube or Vimeo link: a preview card appears, to drag onto the slide or click to add. */
export function VideoAdder({ disabled, onAdd }: { disabled: boolean; onAdd(item: LibraryItem): void }) {
  const [url, setUrl] = useState("");
  const [error, setError] = useState(false);
  const parsed = parseVideoUrl(url.trim());
  const videoItem = elementItem(`video-${url.trim()}`, "VIDEO", "Video", () => newVideo(url.trim()),
    { src: parsed?.provider === "YOUTUBE" ? `https://i.ytimg.com/vi/${parsed.video_id}/mqdefault.jpg` : undefined, text: parsed?.provider === "VIMEO" ? "Vimeo" : undefined });
  return <form className="ed-tool-picker ed-video-adder" onSubmit={(event) => {
      event.preventDefault();
      if (!parsed) { setError(true); return; }
      onAdd(videoItem);
      setUrl("");
    }}>
      <h3>Video từ liên kết</h3>
      <label>Liên kết YouTube hoặc Vimeo
        <input type="url" disabled={disabled} maxLength={2048} placeholder="Dán liên kết video vào đây" value={url} onChange={(event) => {
          setUrl(event.target.value);
          setError(false);
        }} />
      </label>
      {parsed && <LibraryItemButton variant="card" item={videoItem} disabled={disabled} onAdd={(item) => { onAdd(item); setUrl(""); }}
        caption={`${parsed.provider === "YOUTUBE" ? "YouTube" : "Vimeo"} · kéo vào slide hoặc bấm để thêm`} />}
      <button type="submit" disabled={disabled}>Thêm video</button>
      {error && <p role="alert">Chỉ nhận liên kết YouTube hoặc Vimeo.</p>}
      <p className="ed-video-note">Video từ máy tính chưa dùng được: hãy tải video lên YouTube hoặc Vimeo rồi dán liên kết.</p>
    </form>;
}
