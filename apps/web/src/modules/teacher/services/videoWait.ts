import type { VideoProgress } from "../../../shared/api/teacherRunApi";

const STAGES: Record<VideoProgress["stage"], string> = {
  PLANNING: "Lên kế hoạch từng cảnh",
  PREPARING_SCENES: "Chuẩn bị tranh và nền",
  RENDERING: "Dựng cảnh chuyển động",
  NARRATING: "Thu giọng kể",
  ASSEMBLING: "Ghép video và phụ đề",
  CHECKING: "Kiểm tra trước khi phát",
};

/** "Dựng cảnh chuyển động (2/5)": the server's own stage and scene numbers. */
export function videoStageText({ stage, scene_index, scene_count }: VideoProgress): string {
  const counted = (stage === "PREPARING_SCENES" || stage === "RENDERING") && scene_index !== null && scene_count > 0;
  return counted ? `${STAGES[stage]} (${Math.min(scene_index, scene_count)}/${scene_count})` : STAGES[stage];
}

/** Rounded up to the minute; an estimate, never a promise. */
export function videoEtaText(seconds: number): string {
  return seconds > 0 ? `Còn khoảng ${Math.max(1, Math.ceil(seconds / 60))} phút (ước tính)` : "Sắp xong";
}
