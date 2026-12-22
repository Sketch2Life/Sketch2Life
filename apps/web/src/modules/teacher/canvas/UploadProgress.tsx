import type { ImageIntake, IntakeItem } from "./useImageIntake";

export function UploadProgress({ items, onRetry, onDismiss, overlay = false }: {
  items: IntakeItem[];
  onRetry?: ImageIntake["retry"];
  onDismiss?: ImageIntake["dismiss"];
  overlay?: boolean;
}) {
  const rows = overlay ? items.filter(({ state }) => state === "queued" || state === "uploading") : items;
  if (!rows.length) return null;
  return <ul className={overlay ? "ed-upload-progress ed-upload-progress--overlay" : "ed-upload-progress"} aria-label="Tiến độ tải ảnh">
    {rows.map((item) => <li key={item.id}>
      {item.thumbnail && item.state !== "error" ? <img src={item.thumbnail} alt="" /> : <span aria-hidden="true" />}
      <span>{item.name}</span>
      {(item.state === "queued" || item.state === "uploading") &&
        <progress value={item.progress} max={100} aria-label={`Tiến độ tải ${item.name}`} />}
      {item.state === "done" && <span>Đã thêm</span>}
      {item.state === "error" && <p role="status">{item.message}</p>}
      {item.retryable && onRetry && <button type="button" onClick={() => onRetry(item.id)}>Thử lại</button>}
      {(item.state === "error" || item.state === "done") && onDismiss &&
        <button type="button" onClick={() => onDismiss(item.id)} aria-label={`Đóng trạng thái ${item.name}`}>Đóng</button>}
    </li>)}
  </ul>;
}
