import { readFileSync } from 'node:fs';

import { describe, expect, it, vi } from 'vitest';

vi.mock('../../../src/parent/infrastructure/config', () => ({ parentConfig: { apiBaseUrl: 'https://api.test' } }));

import {
  readShareDeliveryPage,
  readShareGrant,
  readShareGrantPage,
  SHARE_FIELDS,
  shareFieldLabel,
  shareStateLabel,
} from '../../../src/parent/application/parentShares';

const grant = {
  share_grant_id: 'g1', profile_id: 'p1', state: 'ACTIVE', granted_fields: ['DISPLAY_NAME', 'AGE_BAND'],
  created_at: '2026-12-01T00:00:00Z', invitation_expires_at: '2026-12-08T00:00:00Z', accepted_at: '2026-12-02T00:00:00Z',
  expires_at: '2027-03-01T00:00:00Z', revoked_at: null, revision: 2,
};

describe('parent share readers', () => {
  it('reads a grant, with and without the one-time code', () => {
    expect(readShareGrant(grant)?.invitation_code).toBeNull();
    expect(readShareGrant({ ...grant, invitation_code: 'abcdefghijklmnop' })?.invitation_code).toBe('abcdefghijklmnop');
  });

  it('refuses a grant with an unknown field, state or a missing revision', () => {
    expect(readShareGrant({ ...grant, granted_fields: ['EMAIL'] })).toBeNull();
    expect(readShareGrant({ ...grant, state: 'DECLINED' })).toBeNull();
    expect(readShareGrant({ ...grant, revision: undefined })).toBeNull();
  });

  it('refuses a page holding one bad grant', () => {
    expect(readShareGrantPage({ items: [grant], next_cursor: null })?.items).toHaveLength(1);
    expect(readShareGrantPage({ items: [grant, { nope: true }], next_cursor: null })).toBeNull();
  });

  it('reads deliveries and keeps an unnamed lesson', () => {
    const page = readShareDeliveryPage({
      share_grant_id: 'g1', content_access: 'ENDED', next_cursor: null,
      items: [{ delivered_at: '2026-12-03T00:00:00Z', title: null }],
    });
    expect(page?.content_access).toBe('ENDED');
    expect(page?.items[0].title).toBeNull();
    expect(readShareDeliveryPage({ share_grant_id: 'g1', content_access: 'OPEN', items: [], next_cursor: null })).toBeNull();
  });

  it('labels every state', () => {
    expect(['INVITED', 'ACTIVE', 'REVOKED', 'EXPIRED'].map((s) => shareStateLabel(s as never))).toHaveLength(4);
  });

  it('offers the exact age as its own opt-in field and reads a grant that carries it (FEAT-116)', () => {
    expect(SHARE_FIELDS).toEqual(['DISPLAY_NAME', 'AGE_BAND', 'AGE_MONTHS', 'INTERESTS_SUMMARY']);
    expect(shareFieldLabel.AGE_MONTHS).toBe('Tuổi chính xác (tháng)');
    expect(shareFieldLabel.AGE_BAND).toBe('Độ tuổi');
    expect(readShareGrant({ ...grant, granted_fields: ['DISPLAY_NAME', 'AGE_MONTHS'] })?.granted_fields).toEqual(['DISPLAY_NAME', 'AGE_MONTHS']);
  });

  it('keeps the exact age off until the Parent picks it (FEAT-116)', () => {
    const hook = readFileSync(new URL('../../../src/parent/presentation/navigation/useProfileShares.ts', import.meta.url), 'utf8');
    expect(hook.match(/setFields\(\['DISPLAY_NAME'\]\)|useState<ShareField\[\]>\(\['DISPLAY_NAME'\]\)/g)).toHaveLength(2);
    expect(hook).not.toContain("'AGE_MONTHS'");
  });
});
