import type { TextKey } from "./guideApi";

/** What each spoken part of a step is for: shown beside it so a teacher knows why it is there. */
export const SECTIONS: { key: TextKey; slot: "core" | "more" | "challenge" | "answer"; label: string; purpose: string }[] = [
  { key: "core_vi", slot: "core", label: "Đọc chính", purpose: "Bé nghe đầu tiên: bộ phận này là gì, nằm ở đâu." },
  { key: "more_vi", slot: "more", label: "Đọc thêm", purpose: "Điều thú vị về bộ phận này, đọc sau khi bé đã xem xong hình." },
  { key: "challenge_vi", slot: "challenge", label: "Thử thách", purpose: "Câu hỏi để bé tự nghĩ hoặc đi quan sát; không cần trả lời đúng ngay." },
  { key: "answer_vi", slot: "answer", label: "Đáp án", purpose: "Lời giải cho thử thách, để bé biết mình nghĩ đúng chưa." },
];
