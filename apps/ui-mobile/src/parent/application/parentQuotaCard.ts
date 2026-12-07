// FEAT-105: the words of the video-quota card at the top of the settings screen.
import type { ParentVideoQuota } from '../domain/types';

export type QuotaCardState = 'loading' | 'ready' | 'failed' | 'unavailable';

export type QuotaCardCopy = {
  /** Units left, or null when the server has given no number to show. */
  left: string | null;
  used: string | null;
  usedPercent: number;
  note: string | null;
  spoken: string;
};

const notes: Record<QuotaCardState, string> = {
  loading: 'Đang tải số lượt…',
  failed: 'Chưa tải được số lượt.',
  unavailable: 'Lượt sử dụng chưa khả dụng.',
  ready: 'Chưa có số liệu để hiển thị.',
};

export function quotaCardCopy(quota: ParentVideoQuota | null, state: QuotaCardState): QuotaCardCopy {
  if (!quota || state === 'unavailable') {
    return { left: null, used: null, usedPercent: 0, note: notes[state], spoken: `Lượt tạo video. ${notes[state]} Xem chi tiết` };
  }
  const count = (value: number): string => value.toLocaleString('vi-VN');
  const left = count(quota.available_units);
  const used = `Đã dùng ${count(quota.used_units)} / ${count(quota.granted_units)} lượt`;
  const usedPercent = quota.granted_units > 0
    ? Math.max(0, Math.min(100, Math.round((quota.used_units / quota.granted_units) * 100)))
    : 0;
  return {
    left,
    used,
    usedPercent,
    note: state === 'failed' ? 'Chưa cập nhật được số lượt.' : null,
    spoken: `Lượt tạo video: còn ${left} lượt. ${used}. Xem chi tiết`,
  };
}
