import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { quotaCardCopy } from '../../../src/parent/application/parentQuotaCard';
import type { ParentVideoQuota } from '../../../src/parent/domain/types';

const quota = (available: number, granted: number, used: number): ParentVideoQuota => ({
  owner_kind: 'PARENT_ACCOUNT', available_units: available, granted_units: granted, used_units: used,
  grants: [], allocation: null,
});
const source = (path: string) => readFileSync(`src/parent/presentation/${path}`, 'utf8');

describe('FEAT-105 the quota card on the settings screen', () => {
  it('shows the units left and how many were used', () => {
    expect(quotaCardCopy(quota(2, 2, 0), 'ready')).toEqual({
      left: '2', used: 'Đã dùng 0 / 2 lượt', usedPercent: 0, note: null,
      spoken: 'Lượt tạo video: còn 2 lượt. Đã dùng 0 / 2 lượt. Xem chi tiết',
    });
    expect(quotaCardCopy(quota(0, 4, 4), 'ready')).toMatchObject({ left: '0', usedPercent: 100 });
    expect(quotaCardCopy(quota(0, 0, 0), 'ready').usedPercent).toBe(0);
  });

  it('keeps the last number while it refreshes, and says when it could not be updated', () => {
    expect(quotaCardCopy(quota(1, 2, 1), 'loading')).toMatchObject({ left: '1', note: null });
    expect(quotaCardCopy(quota(1, 2, 1), 'failed')).toMatchObject({ left: '1', note: 'Chưa cập nhật được số lượt.' });
  });

  it('never shows a number the server has not given', () => {
    expect(quotaCardCopy(null, 'loading')).toMatchObject({ left: null, note: 'Đang tải số lượt…' });
    expect(quotaCardCopy(null, 'failed')).toMatchObject({ left: null, note: 'Chưa tải được số lượt.' });
    expect(quotaCardCopy(null, 'unavailable')).toMatchObject({ left: null, note: 'Lượt sử dụng chưa khả dụng.' });
    expect(quotaCardCopy(quota(2, 2, 0), 'unavailable').left).toBeNull();
  });

  it('is the first thing on the settings screen and is loaded on arrival', () => {
    const screen = source('screens/ProfileScreen.tsx');
    // FEAT-115: the units left are one row with its value, as platform settings show a current value.
    expect(screen).toContain('<ListRow icon="videocam-outline" label="Lượt tạo video" value={quotaValue}');
    expect(screen).not.toContain('<QuotaSummaryCard');
    const app = source('ParentExpoApp.tsx');
    // FEAT-115: the home screen shows the units left too.
    expect(app).toContain("if (parent.step !== 'profile' && parent.step !== 'home') return undefined;");
    expect(app).toContain('quotaState={settingsQuota}');
  });
});

describe('FEAT-105 home and tabs', () => {
  it('drops the drawing practice tile and leads to the lesson library', () => {
    const home = source('screens/HomeScreen.tsx');
    expect(home).not.toContain('Tập vẽ');
    expect(home).not.toContain('onOpenDrawingGuide');
    expect(home).not.toContain('label="Kho giáo án"');
    expect(home).toContain('onMore={onOpenLessons}');
    expect(source('ParentExpoApp.tsx')).not.toContain('drawingGuideEntryRequested');
  });

  it('names the tabs after what they open', () => {
    const bar = source('screens/ParentBottomBar.tsx');
    expect(bar).toContain("{ id: 'lessons', label: 'Giáo án', icon: 'library-outline' }");
    expect(bar).toContain("{ id: 'profiles', label: 'Cài đặt', icon: 'settings-outline' }");
  });
});
