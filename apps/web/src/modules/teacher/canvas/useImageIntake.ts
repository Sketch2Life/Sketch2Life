import { useCallback, useEffect, useRef, useState } from "react";
import { createIdempotencyKey } from "../../../shared/api/backendApi";
import { teacherPresentationApi } from "../../../shared/api/teacherPresentationApi";
import { checkImageFile, readAspect, uploadErrorMessage } from "./ImagePicker";
import { newId, newImage } from "./canvasModel";
import { CANVAS_FULL_NOTICE, STAGE_H, STAGE_W, type CanvasImage } from "./canvasTypes";
import type { StagePoint } from "./panel/panelItems";

export const MAX_DROPPED_IMAGES = 5;
const MAX_IMAGE_BYTES = 20 * 1024 * 1024;
const EXTENSIONS: Record<string, string> = { "image/jpeg": "jpg", "image/png": "png", "image/webp": "webp" };
type Source = "drop" | "paste" | "picker";
export interface IntakeItem {
  id: string;
  name: string;
  state: "queued" | "uploading" | "done" | "error";
  progress: number;
  message?: string;
  retryable?: boolean;
  /** Object URL of the file, for the row thumbnail; revoked on dismiss and on unmount. */
  thumbnail?: string;
  /** Where the picture will land on the stage, for the placeholder frame. */
  at?: StagePoint | null;
}
const objectUrl = (file: File): string | undefined => {
  try { return typeof URL.createObjectURL === "function" ? URL.createObjectURL(file) : undefined; } catch { return undefined; }
};
const revoke = (url?: string) => { if (url && typeof URL.revokeObjectURL === "function") URL.revokeObjectURL(url); };
export interface ImageIntakeOptions {
  occurrenceId: string;
  slideId: string;
  freeSlots: number;
  disabled?: boolean;
  beginImageImport?(): (() => void) | null;
  onImportImages(images: CanvasImage[]): number;
  onNotice?(message: string | null): void;
  toStage(): StagePoint | null;
}
interface Upload {
  id: string;
  file: File;
  name: string;
  alt: string;
  keys: { create: string; complete: string };
  at: StagePoint | null;
}

export function useImageIntake(options: ImageIntakeOptions) {
  const [items, setItems] = useState<IntakeItem[]>([]);
  const live = useRef(options);
  live.current = options;
  const mounted = useRef(false);
  const busy = useRef(false);
  const retries = useRef(new Map<string, Upload>());
  const urls = useRef(new Set<string>());
  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; urls.current.forEach(revoke); urls.current.clear(); };
  }, []);

  const patch = useCallback((id: string, change: Partial<IntakeItem>) => {
    if (mounted.current) setItems((rows) => rows.map((row) => row.id === id ? { ...row, ...change } : row));
  }, []);
  const run = useCallback(async (jobs: Upload[], target: ImageIntakeOptions, refusals: string[]) => {
    const finish = target.beginImageImport?.();
    if (finish === null) {
      for (const job of jobs) patch(job.id, { state: "error", message: "Đang tải một nhóm ảnh khác.", retryable: true });
      target.onNotice?.("Đang tải một nhóm ảnh khác.");
      return;
    }
    busy.current = true;
    target.onNotice?.("Đang tải ảnh…");
    try {
      const results = await Promise.all(jobs.map(async (job) => {
        patch(job.id, { state: "uploading", progress: 0, message: undefined, retryable: false });
        try {
          let dimensions: { w: number; h: number } | undefined;
          const aspect = await readAspect(job.file, (size) => { dimensions = size; });
          if (!aspect) throw new Error("DECODE_IMAGE");
          const asset = await teacherPresentationApi.uploadImage(job.file, target.occurrenceId, job.keys, (done, total) => {
            patch(job.id, { progress: total > 0 ? Math.round(done * 100 / total) : 0 });
          });
          const image = newImage({ asset_ref: asset }, job.alt, aspect);
          if (dimensions) {
            const factor = Math.min(1, STAGE_W * .6 / dimensions.w, STAGE_H * .6 / dimensions.h);
            image.w = Math.max(8, dimensions.w * factor);
            image.h = Math.max(8, dimensions.h * factor);
          }
          return { job, image };
        } catch (error) {
          const message = error instanceof Error && error.message === "DECODE_IMAGE"
            ? `${job.name}: không mở được ảnh`
            : `${job.name}: tải lên không thành công, thử lại. ${uploadErrorMessage(error)}`;
          patch(job.id, { state: "error", message, retryable: true });
          return { job, message };
        }
      }));
      const successes = results.flatMap((result) => "image" in result && result.image ? [result] : []);
      const ready = successes.map(({ image, job }, index) => {
        const at = job.at ?? { x: STAGE_W / 2, y: STAGE_H / 2 };
        return { ...image!, x: Math.max(0, Math.min(STAGE_W - image!.w, at.x - image!.w / 2 + index * 24)),
          y: Math.max(0, Math.min(STAGE_H - image!.h, at.y - image!.h / 2 + index * 24)) };
      });
      const accepted = ready.length ? target.onImportImages(ready) : 0;
      for (const [index, { job }] of successes.entries()) {
        if (index < accepted) {
          retries.current.delete(job.id);
          patch(job.id, { state: "done", progress: 100 });
        } else {
          const message = `${job.name}: ${CANVAS_FULL_NOTICE}`;
          refusals.push(message);
          patch(job.id, { state: "error", message, retryable: true });
        }
      }
      const messages = [...refusals, ...results.flatMap((result) => result.message ? [result.message] : [])];
      // Always say what happened (the notice area is a polite live region): the count first, then every refusal.
      if (accepted) messages.unshift(`Đã thêm ${accepted} ảnh.`);
      if (mounted.current) target.onNotice?.(messages.join(" ") || null);
    } finally {
      busy.current = false;
      finish?.();
    }
  }, [patch]);

  const ingest = useCallback((files: File[], at: StagePoint | null, source: Source, altText?: string) => {
    const target = live.current;
    if (target.disabled || !files.length) return;
    if (busy.current) { target.onNotice?.("Đang thêm ảnh. Hãy đợi tải xong."); return; }
    const rows: IntakeItem[] = [];
    const jobs: Upload[] = [];
    const refusals: string[] = [];
    const point = at ?? target.toStage();
    for (const file of files) {
      const extension = EXTENSIONS[file.type.toLowerCase()];
      const incoming = source === "paste" && extension ? new File([file], `anh-da-dan.${extension}`, { type: file.type }) : file;
      const id = newId();
      const name = incoming.name;
      const issue = checkImageFile(incoming);
      const reason = issue ? (incoming.size > MAX_IMAGE_BYTES ? "lớn hơn 20 MB" : incoming.type.toLowerCase().startsWith("video/") ? "video từ máy chưa được hỗ trợ, hãy dán liên kết YouTube hoặc Vimeo ở tab Phần tử" : "định dạng không hỗ trợ")
        : jobs.length >= MAX_DROPPED_IMAGES ? "chỉ thêm tối đa 5 ảnh mỗi lần"
        : jobs.length >= target.freeSlots ? CANVAS_FULL_NOTICE : null;
      if (reason) {
        const message = `${name}: ${reason}`;
        refusals.push(message);
        rows.push({ id, name, state: "error", progress: 0, message });
        continue;
      }
      const alt = altText?.trim() || (source === "paste" ? "Ảnh đã dán" : name.replace(/\.[^.]+$/, "") || "Ảnh đã tải");
      const job = { id, file: incoming, name, alt: alt.slice(0, 300), at: point,
        keys: { create: createIdempotencyKey(), complete: createIdempotencyKey() } };
      jobs.push(job);
      retries.current.set(id, job);
      const thumbnail = objectUrl(incoming);
      if (thumbnail) urls.current.add(thumbnail);
      rows.push({ id, name, state: "queued", progress: 0, thumbnail, at: point });
    }
    setItems((current) => [...current, ...rows]);
    if (jobs.length) void run(jobs, target, refusals);
    else target.onNotice?.(refusals.join(" "));
  }, [run]);

  const retry = useCallback((id: string) => {
    const job = retries.current.get(id);
    const target = live.current;
    if (!job || target.disabled || busy.current || !target.freeSlots) return;
    void run([job], target, []);
  }, [run]);
  const dismiss = useCallback((id: string) => {
    retries.current.delete(id);
    setItems((rows) => {
      for (const row of rows) if (row.id === id && row.thumbnail) { revoke(row.thumbnail); urls.current.delete(row.thumbnail); }
      return rows.filter((item) => item.id !== id);
    });
  }, []);
  return { items, ingest, retry, dismiss };
}

export type ImageIntake = ReturnType<typeof useImageIntake>;
